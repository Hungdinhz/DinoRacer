"""Stage 3 Unit Tests: Name Validation (VN diacritics), SQLite Atomic Rename, Gem Deduction, Rate Limit & Profile UI."""
from __future__ import annotations

from pathlib import Path
import tempfile

from server.db import ProfileDB
from src.core.name_validator import normalize_and_validate_name
from src.ui.screens.menu_router import MenuRouter
from src.ui.screens.profile_screen import open_rename_modal
from src.ui.widgets import draw_top_bar
from tests._helpers import HeadlessGameTestCase


class TestStage3ProfileAndRename(HeadlessGameTestCase):
    def test_name_validator_vietnamese_lengths_chars_profanity(self) -> None:
        ok, norm, err = normalize_and_validate_name("  Khủng   Long_99  ")
        self.assertTrue(ok, f"Expected valid VN name, got err={err}")
        self.assertEqual(norm, "Khủng Long_99")

        # Boundaries: 2 fail, 3 ok, 16 ok, 17 fail
        self.assertEqual(normalize_and_validate_name("ab")[2], "too_short")
        self.assertTrue(normalize_and_validate_name("abc")[0])
        self.assertTrue(normalize_and_validate_name("A" * 16)[0])
        self.assertEqual(normalize_and_validate_name("A" * 17)[2], "too_long")

        # Forbidden chars
        for bad in ("Hero@99", "Rex!", "<script>", "a-b", "hi.me"):
            ok, _, code = normalize_and_validate_name(bad)
            self.assertFalse(ok, f"Expected invalid for {bad}")
            self.assertEqual(code, "invalid_chars")

        # Profanity filter (accented & unaccented ASCII fold)
        for profane in ("địt mẹ", "dit me", "fuck you", "admin"):
            ok, _, code = normalize_and_validate_name(profane)
            self.assertFalse(ok, f"Expected banned_word for {profane}")
            self.assertEqual(code, "banned_word")

    def test_atomic_rename_free_first_then_50_gems_duplicate_and_rate_limit(self) -> None:
        now = [1000.0]
        with tempfile.TemporaryDirectory() as td:
            db = ProfileDB(Path(td) / "test.sqlite3", clock=lambda: now[0], rename_gem_cost=50)
            try:
                db.ensure_player("p1", default_name="StarterOne", initial_gems=15, avatar_id="slime_king")
                db.ensure_player("p2", default_name="SlimeKing", initial_gems=100, avatar_id="dino")

                # Case-insensitive duplicate blocked (no cost, count stays 0)
                r_dup = db.rename_player_atomic("p1", "slimeking")
                self.assertFalse(r_dup["ok"])
                self.assertEqual(r_dup["error"], "duplicate_name")
                self.assertEqual(db.get_player("p1")["name_change_count"], 0)
                self.assertEqual(db.get_player("p1")["gems"], 15)

                # 1st valid rename is FREE (name_change_count 0 -> 1, gems still 15)
                r1 = db.rename_player_atomic("p1", "Rồng Việt")
                self.assertTrue(r1["ok"])
                self.assertEqual(r1["cost"], 0)
                self.assertEqual(r1["gems"], 15)
                self.assertEqual(r1["name_change_count"], 1)
                self.assertEqual(db.get_player("p1")["name"], "Rồng Việt")

                # 2nd rename with only 15 gems (< 50) rejected & preserves state!
                r_poor = db.rename_player_atomic("p1", "DinoPro")
                self.assertFalse(r_poor["ok"])
                self.assertEqual(r_poor["error"], "insufficient_gems")
                self.assertEqual(db.get_player("p1")["gems"], 15)
                self.assertEqual(db.get_player("p1")["name"], "Rồng Việt")
                self.assertEqual(db.get_player("p1")["name_change_count"], 1)

                # Grant 60 gems -> 2nd rename deducts exact 50 gems (60 -> 10), count 1 -> 2
                db.set_gems("p1", 60)
                r2 = db.rename_player_atomic("p1", "DinoPro")
                self.assertTrue(r2["ok"])
                self.assertEqual(r2["cost"], 50)
                self.assertEqual(r2["gems"], 10)
                self.assertEqual(r2["name_change_count"], 2)

                # Rate limit: 4 attempts already recorded on p1 (dup, r1, r_poor, r2)
                # 5th attempt allowed:
                r5 = db.rename_player_atomic("p1", "TooShort!" )
                self.assertEqual(r5["error"], "invalid_chars")
                # 6th attempt within 60s MUST be rate_limited!
                r6 = db.rename_player_atomic("p1", "ValidLater")
                self.assertFalse(r6["ok"])
                self.assertEqual(r6["error"], "rate_limited")

                # Advance clock by 61 seconds -> allowed again!
                now[0] += 61.0
                r7 = db.rename_player_atomic("p1", "ValidLater")
                self.assertEqual(r7["error"], "insufficient_gems")
            finally:
                db.close()

    def test_profile_avatar_topbar_and_rename_modal_smoke(self) -> None:
        menu = MenuRouter(self.screen)
        self.assertIsNotNone(menu.avatar_btn)
        menu._set_state(MenuRouter.STATE_PROFILE)
        menu._render_active_screen((640, 360))
        draw_top_bar(
            self.screen,
            is_main_state=False,
            mouse_pos=(640, 360),
            back_btn=menu.back_btn,
            info_btn=menu.info_btn,
            gear_btn=menu.gear_btn,
            info_icon=menu.info_icon,
            gear_icon=menu.gear_icon,
            font_small=menu.font_small,
            font_btn=menu.font_btn,
            avatar_btn=menu.avatar_btn,
        )
        open_rename_modal(menu)
        menu.profile_name_input = "Chiến Binh 01"
        menu._render_active_screen((640, 360))
        self.assertTrue(menu.profile_rename_open)
