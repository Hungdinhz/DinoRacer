"""Stage 2 Unit Tests: Single-Lane Multi-Actor World, Pass-Through, Opacity, Nameplates & Legacy Removal."""
from __future__ import annotations

import ast
from pathlib import Path

from src.core.paths import get_project_root
from src.gameplay.versus_mode import LOCAL_ALPHA, REMOTE_ALPHA, SingleLaneVersusSession
from src.sim import SIM_DT, TILE_SIZE, SimInput, SimTileMap, TileId, WorldSim
from src.ui.overlays import draw_nameplate, format_nameplate_text
from tests._helpers import HeadlessGameTestCase


class TestStage2SingleLane(HeadlessGameTestCase):
    def test_players_pass_through_each_other_no_solid_collision(self) -> None:
        tm = SimTileMap(cols=20, rows=12, tile_size=TILE_SIZE)
        for c in range(tm.cols):
            tm.set_tile(c, 10, TileId.SOLID)
        sim = WorldSim(tm, seed=1, mode="pve", spawn_pos=(200.0, 10 * TILE_SIZE))
        p1 = sim.add_player("p1", name="LocalHero", spawn_offset_x=0.0)
        p2 = sim.add_player("p2", name="RemoteFriend", spawn_offset_x=60.0)
        bot = sim.add_player("bot_1", name="RexBot", is_bot=True, spawn_offset_x=110.0)

        for _ in range(90):
            sim.step({"p1": SimInput(move_x=1), "p2": SimInput(move_x=-1), "bot_1": SimInput(move_x=-1)}, dt=SIM_DT)
        # p1 walked cleanly right through p2 and bot!
        self.assertGreater(p1.hb_cx, p2.hb_cx)
        self.assertGreater(p1.hb_cx, bot.hb_cx)

    def test_opacity_constants_and_nameplate_truncation_and_scaling(self) -> None:
        self.assertEqual(LOCAL_ALPHA, 255)
        # 0.55 - 0.65 opacity range -> 140..166
        self.assertTrue(140 <= REMOTE_ALPHA <= 166, f"REMOTE_ALPHA={REMOTE_ALPHA} outside 0.55-0.65")

        self.assertEqual(format_nameplate_text("Short"), "Short")
        self.assertEqual(format_nameplate_text("A" * 14), "A" * 14)
        trunc = format_nameplate_text("SuperLongPlayerName123")
        self.assertEqual(len(trunc), 15)
        self.assertTrue(trunc.endswith("…"))

        r_small = draw_nameplate(self.screen, 400, 300, "PlayerLongNameXYZ", is_local=True, is_bot=False)
        r_big = draw_nameplate(self.screen, 400, 240, "BotRunner", is_local=False, is_bot=True)
        self.assertLess(r_big.bottom, r_small.bottom)
        self.assertAlmostEqual(r_small.centerx, 400, delta=2)
        self.assertAlmostEqual(r_big.centerx, 400, delta=2)

    def test_pve_and_pvp_single_lane_sessions_and_pvp_combat(self) -> None:
        # PvE 1-lane with 3 bots
        pve = SingleLaneVersusSession(self.screen, mode="pve", map_id="valley", bot_count=3, seed=55)
        pve.countdown = 0.0
        self.assertEqual(len(pve.sim.players), 4)
        for _ in range(30):
            pve.step({"p1": SimInput(move_x=1)}, dt=SIM_DT)
            pve.draw(mouse_pos=(640, 360))

        # PvP 1-lane same-lane combat: sword slash steals coins + reduces HP + grants 1.4s invuln
        pvp = SingleLaneVersusSession(self.screen, mode="pvp", map_id="valley", seed=55)
        pvp.countdown = 0.0
        p1 = pvp.sim.players["p1"]
        p2 = pvp.sim.players["p2"]
        p2.hb_cx = p1.hb_cx + 36.0
        p2.hb_bottom = p1.hb_bottom
        p2.coins = 8
        p1.sword_charges = 1
        p1.facing = 1
        evs = pvp.step({"p1": SimInput(sword_pressed=True)}, dt=SIM_DT)
        self.assertTrue(any(e.kind == "pvp_hit" for e in evs))
        self.assertEqual(p2.coins, 3)
        self.assertEqual(p1.coins, 5)
        self.assertEqual(p2.hp, 2)
        self.assertGreater(p2.invuln_timer, 1.0)

        # Camera tracks local player once past screen lookahead zone
        for _ in range(110):
            pvp.step({"p1": SimInput(move_x=1)}, dt=SIM_DT)
            pvp.draw(mouse_pos=(640, 360))
        self.assertGreater(pvp.camera.x, 0.0)

    def test_zero_legacy_2lane_or_runner_imports(self) -> None:
        root = get_project_root()
        forbidden = (
            "src.gameplay.lane",
            "src.gameplay.track",
            "src.gameplay.solo_session",
            "src.entities.obstacle",
            "src.ai.data_collector",
            "src.ai.supervised_trainer",
            "src.ai.neat_trainer",
            "src.ai.inference",
        )
        for sub in ("config", "src", "tools", "tests"):
            sub_dir = root / sub
            if not sub_dir.exists():
                continue
            for path in sub_dir.rglob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                for node in ast.walk(tree):
                    mod = None
                    if isinstance(node, ast.ImportFrom) and node.module:
                        mod = node.module
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            self.assertFalse(alias.name.startswith(forbidden), f"Legacy import {alias.name} in {path}")
                    if mod:
                        self.assertFalse(mod.startswith(forbidden), f"Legacy import {mod} in {path}")
