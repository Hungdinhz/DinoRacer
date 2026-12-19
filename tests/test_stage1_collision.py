"""Stage 1 Unit Tests: Collision Root-Fixes, Scale-Aware Hitboxes, Block/Coin Rules, Determinism & 60-Stage Reachability."""
from __future__ import annotations

import unittest

from config.campaign import STAGES
from src.entities.dino import Dino, PlatformerInput
from src.entities.items import Coin
from src.entities.level_tiles import TileMap, TileType
from src.gameplay.level_builder import build_campaign_level, validate_level_reachability
from src.gameplay.platformer_session import PlatformerSession
from src.sim import (
    AABB,
    COIN_MAGNET_PASSIVE_RADIUS,
    SIM_DT,
    TILE_SIZE,
    SimInput,
    SimTileMap,
    TileId,
    WorldSim,
    compute_hitbox_size,
)
from tests._helpers import HeadlessGameTestCase


def _make_tunnel_sim(gap_px: int, tile_size: int = TILE_SIZE) -> tuple[WorldSim, int]:
    """Create a floor at y=500 with a solid ceiling wall creating an exact `gap_px` vertical tunnel."""
    tm = SimTileMap(cols=30, rows=16, tile_size=tile_size)
    floor_row = 12
    floor_y = floor_row * tile_size
    for c in range(tm.cols):
        tm.set_tile(c, floor_row, TileId.SOLID)
        tm.set_tile(c, floor_row + 1, TileId.SOLID)
    # Build solid ceiling pillar columns 6..10 whose bottom is at floor_y - gap_px
    # Use a custom SimTileMap subclass or exact ceiling tile override?
    # SimTileMap uses grid cells, so we expose a custom solid box via exact tile_size OR custom query!
    class _ExactGapTileMap(SimTileMap):
        def query_solid_tiles(self, rect: AABB):
            out = super().query_solid_tiles(rect)
            ceil_bottom = floor_y - gap_px
            wall = AABB(6 * tile_size, 0.0, 5 * tile_size, float(ceil_bottom))
            if rect.colliderect(wall):
                out.append((6, 0, int(TileId.SOLID), wall))
            return out

    etm = _ExactGapTileMap(cols=30, rows=16, tile_size=tile_size)
    for c in range(etm.cols):
        etm.set_tile(c, floor_row, TileId.SOLID)
        etm.set_tile(c, floor_row + 1, TileId.SOLID)
    sim = WorldSim(etm, seed=123, mode="solo", spawn_pos=(120.0, float(floor_y)))
    sim.add_player("p1")
    return sim, floor_y


class TestStage1CollisionAndSim(HeadlessGameTestCase):
    def test_hitbox_size_matrix(self) -> None:
        self.assertEqual(compute_hitbox_size(False, False), (36, 58))
        self.assertEqual(compute_hitbox_size(False, True), (36, 34))
        self.assertEqual(compute_hitbox_size(True, False), (72, 116))
        self.assertEqual(compute_hitbox_size(True, True), (72, 68))

    def test_tunnel_boundary_matrix_exact_and_minus_1px(self) -> None:
        """For every (is_big x is_ducking): gap == h passes through, gap == h - 1 is HARD BLOCKED!"""
        cases = [
            (False, False, 58),
            (False, True, 34),
            (True, False, 116),
            (True, True, 68),
        ]
        for is_big, is_duck, h in cases:
            # gap == h (exact fit -> MUST pass)
            sim_pass, _ = _make_tunnel_sim(h)
            if is_big:
                sim_pass.set_player_big("p1", True)
            p = sim_pass.players["p1"]
            start_x = p.hb_cx
            for _ in range(90):
                sim_pass.step({"p1": SimInput(move_x=1, move_y=(1 if is_duck else 0))})
            self.assertGreater(
                p.hb_cx,
                6 * TILE_SIZE + 20,
                f"Expected big={is_big}, duck={is_duck} (h={h}) to PASS exact gap={h}px (got x={p.hb_cx}, start={start_x})",
            )

            # gap == h - 1 (1px too short -> MUST be blocked!)
            sim_blk, _ = _make_tunnel_sim(h - 1)
            if is_big:
                sim_blk.set_player_big("p1", True)
            pb = sim_blk.players["p1"]
            for _ in range(90):
                sim_blk.step({"p1": SimInput(move_x=1, move_y=(1 if is_duck else 0))})
            self.assertLessEqual(
                pb.get_aabb().right,
                6 * TILE_SIZE + 0.5,
                f"Expected big={is_big}, duck={is_duck} (h={h}) to be BLOCKED by gap={h-1}px (right={pb.get_aabb().right})",
            )

    def test_big_crouch_strictly_blocked_by_48px_tunnel(self) -> None:
        """Screenshot 2 regression: giant crouching Dino (72x68) MUST NOT pass 48px tunnel; small crouch (36x34) DOES."""
        sim_small, _ = _make_tunnel_sim(48)
        ps = sim_small.players["p1"]
        for _ in range(180):
            sim_small.step({"p1": SimInput(move_x=1, move_y=1)})
        self.assertGreater(ps.hb_cx, 7 * TILE_SIZE)

        sim_big, _ = _make_tunnel_sim(48)
        sim_big.set_player_big("p1", True)
        pb = sim_big.players["p1"]
        for _ in range(180):
            sim_big.step({"p1": SimInput(move_x=1, move_y=1)})
        self.assertLessEqual(pb.get_aabb().right, 6 * TILE_SIZE + 0.5)

    def test_crouch_under_low_ceiling_stays_crouched_until_clear(self) -> None:
        sim, _ = _make_tunnel_sim(48)
        p = sim.players["p1"]
        # Crouch well into the tunnel (160 ticks @ 129.5px/s ≈ 345px -> x ≈ 420 inside cols 6..11)
        for _ in range(160):
            sim.step({"p1": SimInput(move_x=1, move_y=1)})
        self.assertGreater(p.hb_cx, 6 * TILE_SIZE + 20)
        self.assertLess(p.hb_cx, 11 * TILE_SIZE - 20)
        # Release down while still under the 48px ceiling -> MUST remain crouched!
        for _ in range(15):
            sim.step({"p1": SimInput(move_x=0, move_y=0)})
        self.assertTrue(p.is_ducking)
        self.assertEqual(p.hitbox_size()[1], 34)
        # Walk out past column 11 and release -> MUST stand up cleanly!
        for _ in range(160):
            sim.step({"p1": SimInput(move_x=1, move_y=0)})
        self.assertFalse(p.is_ducking)
        self.assertEqual(p.hitbox_size()[1], 58)

    def test_safe_grow_and_shrink_never_stuck_in_solids(self) -> None:
        sim, _ = _make_tunnel_sim(48)
        p = sim.players["p1"]
        # Enter 48px tunnel while small & crouching
        for _ in range(160):
            sim.step({"p1": SimInput(move_x=1, move_y=1)})
        self.assertGreater(p.hb_cx, 6 * TILE_SIZE + 20)
        self.assertLess(p.hb_cx, 11 * TILE_SIZE - 20)
        # Try to grow while cramped inside 48px tunnel -> must NOT overlap solids!
        grew = sim.set_player_big("p1", True, duration=5.0)
        self.assertEqual(len(sim.tilemap.query_solid_tiles(p.get_aabb())), 0)
        if not grew:
            self.assertTrue(p.pending_big)
        # Move out of tunnel -> pending_big activates cleanly with zero overlap!
        for _ in range(160):
            sim.step({"p1": SimInput(move_x=1, move_y=0)})
        self.assertTrue(p.is_big)
        self.assertEqual(len(sim.tilemap.query_solid_tiles(p.get_aabb())), 0)
        # Shrink back to small -> unstuck & zero overlap!
        sim.set_player_big("p1", False)
        self.assertFalse(p.is_big)
        self.assertEqual(len(sim.tilemap.query_solid_tiles(p.get_aabb())), 0)

    def test_brick_bump_small_bounces_big_and_fever_shatter_and_question_gray(self) -> None:
        def _setup_block_sim(tile_id: TileId, block_row: int = 9):
            tm = SimTileMap(cols=12, rows=14, tile_size=TILE_SIZE)
            for c in range(tm.cols):
                tm.set_tile(c, 12, TileId.SOLID)
            # Small uses row 9 (96px clear); Big (116px tall) uses row 8 (144px clear)
            tm.set_tile(4, block_row, tile_id, reward="coin")
            sim = WorldSim(tm, seed=7, mode="solo", spawn_pos=(4 * TILE_SIZE + 24.0, 12 * TILE_SIZE))
            sim.add_player("p1")
            return sim

        # 1. Small non-FEVER bumping BRICK -> bounces, shakes, does NOT break!
        sim_s = _setup_block_sim(TileId.BRICK, block_row=9)
        evs = []
        for tick in range(25):
            evs.extend(sim_s.step({"p1": SimInput(jump_pressed=(tick == 0), jump_held=True)}))
        self.assertEqual(sim_s.tilemap.get_tile(4, 9), int(TileId.BRICK))
        self.assertTrue(any(e.kind == "brick_bump" for e in evs))
        self.assertFalse(any(e.kind == "brick_break" for e in evs))

        # 2. Big (colossal) bumping BRICK -> shatters!
        sim_b = _setup_block_sim(TileId.BRICK, block_row=8)
        self.assertTrue(sim_b.set_player_big("p1", True))
        evb = []
        for tick in range(25):
            evb.extend(sim_b.step({"p1": SimInput(jump_pressed=(tick == 0), jump_held=True)}))
        self.assertEqual(sim_b.tilemap.get_tile(4, 8), int(TileId.EMPTY))
        self.assertTrue(any(e.kind == "brick_break" for e in evb))

        # 3. Small WITH FEVER bumping BRICK -> shatters!
        sim_f = _setup_block_sim(TileId.BRICK, block_row=9)
        sim_f.players["p1"].is_fever = True
        sim_f.players["p1"].fever_timer = 5.0
        evf = []
        for tick in range(25):
            evf.extend(sim_f.step({"p1": SimInput(jump_pressed=(tick == 0), jump_held=True)}))
        self.assertEqual(sim_f.tilemap.get_tile(4, 9), int(TileId.EMPTY))
        self.assertTrue(any(e.kind == "brick_break" for e in evf))

        # 4. QUESTION block -> spawns coin/reward & turns gray USED_BLOCK!
        sim_q = _setup_block_sim(TileId.QUESTION, block_row=9)
        evq = []
        for tick in range(25):
            evq.extend(sim_q.step({"p1": SimInput(jump_pressed=(tick == 0), jump_held=True)}))
        self.assertEqual(sim_q.tilemap.get_tile(4, 9), int(TileId.USED_BLOCK))
        self.assertGreaterEqual(sim_q.players["p1"].coins, 1)
        self.assertTrue(any(e.kind == "question_bump" for e in evq))

    def test_coin_pickup_micro_magnet_and_shield_not_hitbox(self) -> None:
        tm = SimTileMap(cols=16, rows=12, tile_size=TILE_SIZE)
        for c in range(tm.cols):
            tm.set_tile(c, 10, TileId.SOLID)
        sim = WorldSim(tm, seed=9, mode="solo", spawn_pos=(160.0, 10 * TILE_SIZE))
        p = sim.add_player("p1")
        # Place coin center inside passive micro-magnet radius (add_coin takes top-left of 36x36)
        coin_center_x = p.hb_cx + COIN_MAGNET_PASSIVE_RADIUS - 8.0
        sim.add_coin(coin_center_x - 18.0, p.hb_bottom - 44.0)
        for _ in range(30):
            sim.step({"p1": SimInput()})
        self.assertEqual(p.coins, 1)

        # Verify shield ring does NOT expand Dino hitbox
        dino = Dino(x=100, ground_y=600, silent=True, platformer_mode=True)
        r_plain = dino.get_rect().copy()
        dino.has_shield = True
        self.assertEqual(dino.get_rect(), r_plain)
        # Verify colossal mode DOES update cached get_rect immediately
        dino.set_colossal_mode(True)
        r_big = dino.get_rect()
        self.assertEqual((r_big.w, r_big.h), (72, 116))
        dino.is_ducking = True
        r_big_duck = dino.get_rect()
        self.assertEqual((r_big_duck.w, r_big_duck.h), (72, 68))

    def test_pygame_tile_bump_small_vs_big_and_debug_f3(self) -> None:
        tm = TileMap(cols=10, rows=10, map_id="valley")
        tm.set_tile(3, 5, TileType.BRICK)
        reward, shattered = tm.bump_block(3, 5, strong=False)
        self.assertFalse(shattered)
        self.assertEqual(tm.get_tile(3, 5), int(TileType.BRICK))
        reward2, shattered2 = tm.bump_block(3, 5, strong=True)
        self.assertTrue(shattered2)
        self.assertEqual(tm.get_tile(3, 5), int(TileType.EMPTY))

        sess = PlatformerSession(self.screen, mode="classic", map_id="valley")
        sess.show_tutorial = False
        sess.countdown_timer = 0.0
        sess.debug_hitboxes = True
        sess.update(PlatformerInput(move_x=1), dt=SIM_DT)
        sess.draw(mouse_pos=(640, 360))

    def test_world_sim_60hz_determinism(self) -> None:
        def _run_once() -> str:
            tm = SimTileMap(cols=40, rows=14, tile_size=TILE_SIZE)
            for c in range(tm.cols):
                tm.set_tile(c, 12, TileId.SOLID)
            tm.set_tile(10, 9, TileId.QUESTION, reward="coin")
            tm.set_tile(12, 9, TileId.BRICK)
            sim = WorldSim(tm, seed=2026, mode="solo", spawn_pos=(100.0, 12 * TILE_SIZE))
            sim.add_player("p1")
            sim.add_enemy("walker", 420.0, 12 * TILE_SIZE - 40.0)
            for c in range(6, 18, 2):
                sim.add_coin(c * TILE_SIZE, 11 * TILE_SIZE)
            for tick in range(300):
                inp = SimInput(
                    move_x=1 if tick < 240 else -1,
                    jump_pressed=(tick in (20, 75, 130)),
                    jump_held=(20 <= tick <= 45 or 75 <= tick <= 100),
                )
                sim.step({"p1": inp}, dt=SIM_DT)
            return sim.state_hash()

        self.assertEqual(_run_once(), _run_once())

    def test_all_60_campaign_stages_reachability(self) -> None:
        stages = STAGES
        self.assertEqual(len(stages), 60)
        for st in stages:
            lvl = build_campaign_level(st)
            ok, reason = validate_level_reachability(lvl)
            self.assertTrue(ok, f"Stage {st.id} ({st.map_id}/{st.archetype}) failed reachability: {reason}")


if __name__ == "__main__":
    unittest.main()
