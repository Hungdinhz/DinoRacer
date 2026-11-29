"""
Automated Test Suite cho DinoRacer Ultimate v1.0.
Chạy hoàn toàn headless (SDL_VIDEODRIVER=dummy, SDL_AUDIODRIVER=dummy) để xác minh:
1. Offline-first storage, HMAC integrity, settings persistence, skin shop, 17 achievements.
2. Pure-Python JSON AI inference (NEAT & Supervised MLP) không cần sklearn/pickle.
3. Delta-Time physics consistency (30 vs 60 vs 120 FPS), Jump Buffer, Fast-Fall, Shield i-frames.
4. P0 collision fix trong GameManager (check_collision trả về True, lưu highscore/achievements/coins).
5. TouchControlsOverlay đa chạm & DisplayManager virtual coordinate mapping khi resize.
6. Smoke simulation cả 5 chế độ chơi & 9 màn hình Menu không crash, không thiếu asset.
"""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame


class DinoRacerVerificationSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        cls.raw_surface = pygame.display.set_mode((1280, 720))

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DINORACER_DATA_DIR"] = self._tmp_dir.name

        from src.achievements import reset_achievements_cache
        from src.storage import reset_stores
        from src.display_manager import get_display_manager

        reset_stores()
        reset_achievements_cache()
        dm = get_display_manager()
        self.screen = dm.attach_surface(self.raw_surface)

    def tearDown(self) -> None:
        os.environ.pop("DINORACER_DATA_DIR", None)
        self._tmp_dir.cleanup()

    def test_01_storage_settings_shop_and_achievements(self) -> None:
        from src.achievements import get_achievements
        from src.storage import get_profile, get_settings, reset_stores

        s = get_settings()
        s.music_volume = 0.7
        s.sfx_volume = 0.6
        s.difficulty = "hard"
        s.language = "en"
        s.save()

        # Reload from disk
        reset_stores()
        s2 = get_settings()
        self.assertAlmostEqual(s2.music_volume, 0.7)
        self.assertAlmostEqual(s2.sfx_volume, 0.6)
        self.assertEqual(s2.difficulty, "hard")
        self.assertEqual(s2.language, "en")

        # Profile, coins, skin unlock & achievements
        p = get_profile()
        self.assertFalse(p.unlock_skin("dino2", 50))  # 0 coins -> fail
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

        # Verify tampering with profile.json falls back cleanly via HMAC check
        profile_path = Path(self._tmp_dir.name) / "profile.json"
        profile_path.write_text('{"data":{"coins":999999},"sig":"0000000000000000"}', encoding="utf-8")
        reset_stores()
        self.assertEqual(get_profile().coins, 0)

    def test_02_pure_python_ai_inference_models(self) -> None:
        from src.ai_inference import AIOpponent, load_neat_json_network, load_supervised_json_models
        from src.dino import Dino
        from src.obstacle import Cactus

        neat_net = load_neat_json_network()
        self.assertIsNotNone(neat_net, "assets/models/neat_best.json must exist and load")
        out = neat_net.activate([0.2, 0.0, 0.9, 0.2, 0.0, 0.0, 0.0, 0.5])
        self.assertEqual(len(out), 2)

        jm, dm = load_supervised_json_models()
        self.assertIsNotNone(jm, "assets/models/supervised_mlp.json jump model must load")
        self.assertIsNotNone(dm, "assets/models/supervised_mlp.json duck model must load")
        jp = jm.predict_proba_positive([0.2, 0.0, 0.9, 0.2, 0.0, 0.0, 0.0, 0.5])
        dp = dm.predict_proba_positive([0.2, 0.8, 0.9, 0.2, 0.0, 0.0, 0.0, 0.5])
        self.assertTrue(0.0 <= jp <= 1.0)
        self.assertTrue(0.0 <= dp <= 1.0)

        dino = Dino(silent=True)
        obs = [Cactus(260, 8.0)]
        for ai_type in ("neat", "supervised", "hybrid"):
            for diff in ("easy", "medium", "hard"):
                opp = AIOpponent(ai_type=ai_type, difficulty=diff)
                act = opp.predict(dino, obs, 8.0, dt=0.1)
                self.assertIn(act[0], (0, 1))
                self.assertIn(act[1], (0, 1))
                self.assertFalse(act[0] == 1 and act[1] == 1)

    def test_03_delta_time_physics_jump_buffer_and_fast_fall(self) -> None:
        from src.dino import Dino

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

        apex_30, dur_30 = simulate_jump(30)
        apex_60, dur_60 = simulate_jump(60)
        apex_120, dur_120 = simulate_jump(120)

        # Quỹ đạo nhảy ở 30/60/120 FPS phải gần như giống hệt nhau
        self.assertAlmostEqual(apex_60, apex_120, delta=4.0)
        self.assertAlmostEqual(apex_30, apex_60, delta=8.0)
        self.assertAlmostEqual(dur_60, dur_120, delta=0.05)

        # Jump buffer: bấm nhảy khi rơi gần chạm đất (<140ms) phải tự nhảy lại ngay khi tiếp đất
        d = Dino(silent=True)
        d.jump_press()
        d.jump_release()
        ground_level = d.ground_y - d.height
        while d.vel_y <= 0:
            d.update(jump_held=False, dt=1 / 60)
        # Chờ rơi tới gần mặt đất (~4-5 frames trước khi tiếp đất) rồi bấm jump_press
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

        # Fast-fall + pending duck
        d2 = Dino(silent=True)
        d2.jump_press()
        d2.update(jump_held=False, dt=1 / 60)
        d2.duck(True)
        for _ in range(40):
            d2.update(jump_held=False, dt=1 / 60)
            if d2.is_on_ground:
                break
        self.assertTrue(d2.is_ducking, "Holding duck mid-air must transition to ducking upon landing")

    def test_04_gamemanager_collision_shield_and_win(self) -> None:
        from src.game_manager import GameManager
        from src.obstacle import Cactus
        from src.storage import get_profile

        gm = GameManager(self.screen, is_ai_mode=False, mode="classic")
        gm.show_tutorial = False
        gm.score = 125
        gm.obstacles_dodged = 55
        gm.coins_earned = 7

        # Đặt chướng ngại vật ngay trên vị trí Dino với Khiên -> vỡ khiên + bất tử, không chết
        gm.dino.has_shield = True
        gm.shield_timer = 10.0
        c1 = Cactus(gm.dino.x + 10, 8.0)
        gm.obstacles = [c1]
        self.assertFalse(gm.check_collision())
        self.assertFalse(gm.game_over)
        self.assertFalse(gm.dino.has_shield)
        self.assertGreater(gm.dino.invuln_timer, 0.5)

        # Hết bất tử -> va chạm phải trả về True và lưu highscore + coins
        gm.dino.invuln_timer = 0.0
        c2 = Cactus(gm.dino.x + 10, 8.0)
        gm.obstacles = [c2]
        gm.update(dt=1 / 60)
        self.assertTrue(gm.game_over)
        self.assertEqual(get_profile().get_highscore("classic"), 125)
        self.assertEqual(get_profile().coins, 7)

    def test_05_touch_controls_and_display_scaling(self) -> None:
        from src.display_manager import DisplayManager
        from src.touch_handler import TouchControlsOverlay

        dm = DisplayManager(1280, 720)
        dm.attach_surface(pygame.Surface((1600, 900)))
        vx, vy = dm.window_to_virtual((800, 450))
        self.assertAlmostEqual(vx, 640, delta=2)
        self.assertAlmostEqual(vy, 360, delta=2)

        touch = TouchControlsOverlay(show_sword=True)
        # Bấm đồng thời 2 ngón tay không crash (sửa lỗi tuple unpacking cũ)
        ev_down_duck = pygame.event.Event(pygame.FINGERDOWN, finger_id=1, x=0.06, y=0.90)
        ev_down_jump = pygame.event.Event(pygame.FINGERDOWN, finger_id=2, x=0.92, y=0.90)
        ev_up_duck = pygame.event.Event(pygame.FINGERUP, finger_id=1, x=0.06, y=0.90)
        touch.handle_event(ev_down_duck, sword_charges=1)
        touch.handle_event(ev_down_jump, sword_charges=1)
        self.assertTrue(touch.is_ducking)
        self.assertTrue(touch.is_jumping_held)
        touch.handle_event(ev_up_duck, sword_charges=1)
        self.assertFalse(touch.is_ducking)
        self.assertTrue(touch.is_jumping_held)  # Nhả ngón trái không được hủy ngón phải!

    def test_06_all_modes_and_menu_smoke(self) -> None:
        from src.endless import EndlessGame
        from src.game_manager import GameManager
        from src.lane_game import LaneGame
        from src.menu import Menu
        from src.time_attack import TimeAttackGame

        # Smoke test 3 solo modes (60 frames each)
        for cls in (
            lambda: GameManager(self.screen, mode="classic"),
            lambda: EndlessGame(self.screen),
            lambda: TimeAttackGame(self.screen, difficulty="normal"),
        ):
            g = cls()
            g.show_tutorial = False
            g.countdown_timer = 0.0
            for _ in range(60):
                g.update(dt=1 / 60)
                g.draw(mouse_pos=(640, 360))

        # Smoke test LaneGame (PVE / PVP)
        lane = LaneGame(0, "human", collect_data=True)
        for _ in range(60):
            lane.update(dt=1 / 60)
            lane.draw(self.screen, 0)
        lane.flush_collected_data()

        # Smoke test all 9 Menu screens render cleanly
        menu = Menu(self.screen)
        for st in (
            Menu.STATE_MAIN,
            Menu.STATE_SOLO,
            Menu.STATE_AI_SELECT,
            Menu.STATE_SHOP,
            Menu.STATE_ACHIEVEMENTS,
            Menu.STATE_STATS,
            Menu.STATE_SETTINGS,
            Menu.STATE_INFO,
            Menu.STATE_AI_LAB,
        ):
            menu._set_state(st)
            menu._draw_background(1 / 60)
            if st == Menu.STATE_MAIN:
                menu._draw_main((640, 360))
            elif st == Menu.STATE_SOLO:
                menu._draw_solo()
            elif st == Menu.STATE_AI_SELECT:
                menu._draw_ai_select()
            elif st == Menu.STATE_SHOP:
                menu._draw_shop((640, 360))
            elif st == Menu.STATE_ACHIEVEMENTS:
                menu._draw_achievements((640, 360))
            elif st == Menu.STATE_STATS:
                menu._draw_stats()
            elif st == Menu.STATE_SETTINGS:
                menu._draw_settings()
            elif st == Menu.STATE_INFO:
                menu._draw_info()
            elif st == Menu.STATE_AI_LAB:
                menu._draw_ai_lab()
            menu._draw_top_bar((640, 360))


if __name__ == "__main__":
    unittest.main()
