"""Tests for src/entities: Delta-Time physics, duck clearance, coin chains, and 8 unique skins."""
from __future__ import annotations

import pygame

from tests._helpers import HeadlessGameTestCase


class TestEntitiesAndPhysics(HeadlessGameTestCase):
    def test_delta_time_physics_jump_buffer_and_fast_fall(self) -> None:
        from src.entities.dino import Dino

        def simulate_jump(fps: int) -> tuple[float, float]:
            d = Dino(silent=True)
            d.jump_press()
            dt = 1.0 / fps
            min_y = d.y
            elapsed = 0.0
            for _ in range(fps * 2):
                d.update(jump_held=False, dt=dt)
                elapsed += dt
                min_y = min(min_y, d.y)
                if d.is_on_ground:
                    break
            return min_y, elapsed

        apex_30, _ = simulate_jump(30)
        apex_60, dur_60 = simulate_jump(60)
        apex_120, dur_120 = simulate_jump(120)

        self.assertAlmostEqual(apex_60, apex_120, delta=4.0)
        self.assertAlmostEqual(apex_30, apex_60, delta=8.0)
        self.assertAlmostEqual(dur_60, dur_120, delta=0.05)

        # Jump buffer triggers re-jump upon landing
        d = Dino(silent=True)
        d.jump_press()
        d.jump_release()
        ground_level = d.ground_y - d.height
        while d.vel_y <= 0:
            d.update(jump_held=False, dt=1 / 60)
        while (ground_level - d.y) > 55 and d.is_jumping:
            d.update(jump_held=False, dt=1 / 60)
        d.jump_press()
        rejumped = False
        for _ in range(15):
            d.update(jump_held=False, dt=1 / 60)
            if d.is_jumping and d.vel_y < -10.0:
                rejumped = True
                break
        self.assertTrue(rejumped, "Jump buffer must trigger re-jump upon landing")

        # Fast-fall transitions cleanly to ducking upon landing
        d2 = Dino(silent=True)
        d2.jump_press()
        d2.update(jump_held=False, dt=1 / 60)
        d2.duck(True)
        for _ in range(40):
            d2.update(jump_held=False, dt=1 / 60)
            if d2.is_on_ground:
                break
        self.assertTrue(d2.is_ducking)

    def test_low_bird_ducking_clearance_and_coin_chains(self) -> None:
        from src.entities.items import Coin
        from src.entities.obstacle import Bird
        from src.gameplay.solo_session import SoloGameSession

        gm = SoloGameSession(self.screen, mode="classic")
        gm.show_tutorial = False

        gm.dino.duck(True)
        gm.dino.update(dt=1 / 60)
        bird = Bird(gm.dino.x, 8.0, ground_y=gm.dino.ground_y, silent=True)
        bird.y = float(gm.dino.ground_y - 106)
        for frame_idx in range(7):
            bird.anim_frame = frame_idx
            for bx in range(gm.dino.x - 40, gm.dino.x + 80, 12):
                bird.x = float(bx)
                gm.obstacles = [bird]
                gm.game_over = False
                self.assertFalse(
                    gm.check_collision(),
                    f"Ducking Dino must NEVER hit low bird at frame={frame_idx}, x={bx}",
                )

        gm.dino.duck(False)
        gm.dino.update(dt=1 / 60)
        bird.x = float(gm.dino.x - 10)
        gm.obstacles = [bird]
        gm.game_over = False
        self.assertTrue(gm.check_collision(), "Standing Dino should collide with low bird")

        # Coin chains (3-5 coins) & SpeedItem multiplier (1.22x)
        gm.reset()
        gm.show_tutorial = False
        gm.last_coin_x = -9999.0
        gm.obstacles = []
        gm._spawn_item()
        coins = [it for it in gm.items if isinstance(it, Coin)]
        self.assertGreaterEqual(len(coins), 3)
        self.assertLessEqual(len(coins), 5)

        gm.speed_timer = 0.0
        gm.update(dt=1 / 60)
        normal_spd = gm.game_speed
        gm.speed_timer = 3.0
        gm.update(dt=1 / 60)
        self.assertAlmostEqual(gm.game_speed / normal_spd, 1.22, delta=0.03)

    def test_unique_skins_passives_and_persistence(self) -> None:
        import config.settings as gs
        from config.skins import SKIN_CATALOG
        from src.core.resources import get_character_sheet
        from src.core.storage import get_profile, get_settings, reset_stores
        from src.entities.items import Shield, SpeedItem
        from src.gameplay.solo_session import SoloGameSession

        self.assertEqual(len(SKIN_CATALOG), 10)
        base_move = get_character_sheet("dino", "move", 6, 80, 80)[0]
        base_mask = pygame.mask.from_surface(base_move)

        for entry in SKIN_CATALOG:
            sid = entry["id"]
            self.assertEqual(len(get_character_sheet(sid, "idle", 3, 80, 80)), 3, f"{sid}/idle.png invalid")
            self.assertEqual(len(get_character_sheet(sid, "move", 6, 80, 80)), 6, f"{sid}/move.png invalid")
            self.assertEqual(len(get_character_sheet(sid, "jump", 4, 80, 80)), 4, f"{sid}/jump.png invalid")
            self.assertEqual(len(get_character_sheet(sid, "bow", 6, 86, 58)), 6, f"{sid}/bow.png invalid")
            self.assertEqual(
                len(get_character_sheet(sid, "slash_sword", 7, 180, 120)),
                7,
                f"{sid}/slash_sword.png invalid",
            )

            if sid not in ("dino", "dino2", "dino3"):
                cur_move = get_character_sheet(sid, "move", 6, 80, 80)[0]
                cur_mask = pygame.mask.from_surface(cur_move)
                xor_mask = base_mask.copy()
                xor_mask.erase(cur_mask, (0, 0))
                rev_mask = cur_mask.copy()
                rev_mask.erase(base_mask, (0, 0))
                diff_pixels = xor_mask.count() + rev_mask.count()
                self.assertGreater(diff_pixels, 600, f"Unique skin '{sid}' must have distinct silhouette")

        p = get_profile()
        p.add_coins(500)
        self.assertTrue(p.unlock_skin("ghost_knight", 250))
        self.assertTrue(p.unlock_skin("cyber_bot", 150))
        s = get_settings()
        s.skin_dino = "ghost_knight"
        s.selected_map = "cyber"
        s.save()

        reset_stores()
        self.assertEqual(get_settings().skin_dino, "ghost_knight")
        self.assertEqual(get_settings().selected_map, "cyber")

        gm_gk = SoloGameSession(self.screen, mode="classic", map_id="valley")
        self.assertEqual(gm_gk.dino.sword_charges, 1)
        gm_gk.dino.has_shield = True
        gm_gk.dino.trigger_shield_break()
        self.assertAlmostEqual(gm_gk.dino.invuln_timer, gs.SHIELD_INVULN_DURATION + 0.4, delta=0.01)

        s = get_settings()
        s.skin_dino = "dino2"
        s.save()
        gm_d2 = SoloGameSession(self.screen, mode="classic", map_id="valley")
        gm_d2.show_tutorial = False
        gm_d2.items = [SpeedItem(gm_d2.dino.x + 10, 8.0, ground_y=gm_d2.dino.ground_y)]
        gm_d2.check_items()
        self.assertAlmostEqual(gm_d2.speed_timer, gs.SPEED_BUFF_DURATION + 2.0, delta=0.05)

        s.skin_dino = "dino3"
        s.save()
        gm_d3 = SoloGameSession(self.screen, mode="classic", map_id="valley")
        gm_d3.show_tutorial = False
        gm_d3.items = [Shield(gm_d3.dino.x + 10, 8.0, ground_y=gm_d3.dino.ground_y)]
        gm_d3.check_items()
        self.assertAlmostEqual(gm_d3.shield_timer, gs.SHIELD_BUFF_DURATION + 3.0, delta=0.05)
