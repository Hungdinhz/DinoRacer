"""Tests for src/core: storage, HMAC tamper protection, achievements, display scaling, and touch."""
from __future__ import annotations

from pathlib import Path

import pygame

from tests._helpers import HeadlessGameTestCase


class TestCoreStorageAndInput(HeadlessGameTestCase):
    def test_storage_settings_shop_and_achievements(self) -> None:
        from src.core.storage import get_profile, get_settings, reset_stores
        from src.gameplay.achievements import get_achievements

        s = get_settings()
        s.music_volume = 0.7
        s.sfx_volume = 0.6
        s.difficulty = "hard"
        s.language = "en"
        s.save()

        reset_stores()
        s2 = get_settings()
        self.assertAlmostEqual(s2.music_volume, 0.7)
        self.assertAlmostEqual(s2.sfx_volume, 0.6)
        self.assertEqual(s2.difficulty, "hard")
        self.assertEqual(s2.language, "en")

        p = get_profile()
        self.assertFalse(p.unlock_skin("dino2", 50))
        p.add_coins(60)
        self.assertTrue(p.unlock_skin("dino2", 50))
        self.assertEqual(p.coins, 10)
        self.assertIn("dino2", p.unlocked_skins())

        is_new, unlocked = p.record_game_result(
            mode="time_attack",
            score=120,
            obstacles_dodged=55,
            coins_earned=5,
            won_pve=True,
            training_samples_added=120,
        )
        self.assertTrue(is_new)
        ids = {a["id"] for a in unlocked}
        self.assertIn("score_100", ids)
        self.assertIn("obstacles_50", ids)
        self.assertIn("time_attack_20", ids)
        self.assertIn("time_attack_50", ids)
        self.assertIn("data_100", ids)
        self.assertGreaterEqual(get_achievements().get_unlocked_count(), 5)

        # HMAC tamper check falls back cleanly
        profile_path = Path(self._tmp_dir.name) / "profile.json"
        profile_path.write_text('{"data":{"coins":999999},"sig":"0000000000000000"}', encoding="utf-8")
        reset_stores()
        self.assertEqual(get_profile().coins, 0)

    def test_touch_controls_and_display_scaling(self) -> None:
        from src.core.display import DisplayManager
        from src.ui.touch import TouchControlsOverlay

        dm = DisplayManager(1280, 720)
        dm.attach_surface(pygame.Surface((1600, 900)))
        vx, vy = dm.window_to_virtual((800, 450))
        self.assertAlmostEqual(vx, 640, delta=2)
        self.assertAlmostEqual(vy, 360, delta=2)

        touch = TouchControlsOverlay(show_sword=True)
        ev_down_duck = pygame.event.Event(pygame.FINGERDOWN, finger_id=1, x=0.06, y=0.90)
        ev_down_jump = pygame.event.Event(pygame.FINGERDOWN, finger_id=2, x=0.92, y=0.90)
        ev_up_duck = pygame.event.Event(pygame.FINGERUP, finger_id=1, x=0.06, y=0.90)
        touch.handle_event(ev_down_duck, sword_charges=1)
        touch.handle_event(ev_down_jump, sword_charges=1)
        self.assertTrue(touch.is_ducking)
        self.assertTrue(touch.is_jumping_held)
        touch.handle_event(ev_up_duck, sword_charges=1)
        self.assertFalse(touch.is_ducking)
        self.assertTrue(touch.is_jumping_held)
