"""Tests for src/entities: Delta-Time physics, jump buffer, fast-fall, and 10 unique skins."""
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

    def test_unique_skins_passives_and_persistence(self) -> None:
        import config.settings as gs
        from config.skins import SKIN_CATALOG
        from src.core.resources import get_character_sheet
        from src.core.storage import get_profile, get_settings, reset_stores
        from src.entities.items import Shield, SpeedItem
        from src.gameplay.platformer_session import SoloPlatformerSession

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

        gm_gk = SoloPlatformerSession(self.screen, mode="classic", map_id="valley")
        self.assertEqual(gm_gk.dino.sword_charges, 1)
        gm_gk.dino.has_shield = True
        gm_gk.dino.trigger_shield_break()
        self.assertAlmostEqual(gm_gk.dino.invuln_timer, gs.SHIELD_INVULN_DURATION + 0.4, delta=0.01)

        s = get_settings()
        s.skin_dino = "dino2"
        s.save()
        gm_d2 = SoloPlatformerSession(self.screen, mode="classic", map_id="valley")
        gm_d2.show_tutorial = False
        sp = SpeedItem(gm_d2.dino.x + 10, 0.0, ground_y=int(gm_d2.dino.y + gm_d2.dino.height))
        sp.world_static = True
        sp.base_y = gm_d2.dino.y + 10
        sp.y = sp.base_y
        gm_d2.room.items = [sp]
        gm_d2.check_items()
        self.assertAlmostEqual(gm_d2.speed_timer, gs.SPEED_BUFF_DURATION + 2.0, delta=0.05)

        s.skin_dino = "dino3"
        s.save()
        gm_d3 = SoloPlatformerSession(self.screen, mode="classic", map_id="valley")
        gm_d3.show_tutorial = False
        sh = Shield(gm_d3.dino.x + 10, 0.0, ground_y=int(gm_d3.dino.y + gm_d3.dino.height))
        sh.world_static = True
        sh.base_y = gm_d3.dino.y + 10
        sh.y = sh.base_y
        gm_d3.room.items = [sh]
        gm_d3.check_items()
        self.assertAlmostEqual(gm_d3.shield_timer, gs.SHIELD_BUFF_DURATION + 3.0, delta=0.05)
