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

        # Smoke test all 10 Menu screens render cleanly
        menu = Menu(self.screen)
        for st in (
            Menu.STATE_MAIN,
            Menu.STATE_SOLO,
            Menu.STATE_AI_SELECT,
            Menu.STATE_PVP_SETUP,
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
                menu._draw_solo((640, 360))
            elif st == Menu.STATE_AI_SELECT:
                menu._draw_ai_select((640, 360))
            elif st == Menu.STATE_PVP_SETUP:
                menu._draw_pvp_setup((640, 360))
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

    def test_07_low_bird_ducking_clearance_and_coin_chains(self) -> None:
        from src.game_manager import GameManager
        from src.items import Coin
        from src.obstacle import Bird

        gm = GameManager(self.screen, mode="classic")
        gm.show_tutorial = False

        # 1. Chim mức thấp nhất (ground_y - 106): cúi PHẢI né 100% ở mọi frame cánh chim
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

        # Đứng thẳng thì PHẢI chạm chim thấp (kiểm tra tính công bằng gameplay)
        gm.dino.duck(False)
        gm.dino.update(dt=1 / 60)
        bird.x = float(gm.dino.x - 10)
        gm.obstacles = [bird]
        gm.game_over = False
        self.assertTrue(gm.check_collision(), "Standing Dino should collide with low bird")

        # 2. Kiểm tra sinh chuỗi 3-5 xu liên tiếp và tốc độ SpeedItem = 1.22x
        gm.reset()
        gm.show_tutorial = False
        gm.last_coin_x = -9999.0
        gm.obstacles = []
        gm._spawn_item()
        coins = [it for it in gm.items if isinstance(it, Coin)]
        self.assertGreaterEqual(len(coins), 3, "Must spawn a coin chain of 3-5 coins")
        self.assertLessEqual(len(coins), 5)

        gm.speed_timer = 0.0
        gm.update(dt=1 / 60)
        normal_spd = gm.game_speed
        gm.speed_timer = 3.0
        gm.update(dt=1 / 60)
        self.assertAlmostEqual(gm.game_speed / normal_spd, 1.22, delta=0.03)

    def test_08_pve_ai_actually_plays_and_shake_stops_after_death(self) -> None:
        from src.ai_inference import AIOpponent
        from src.lane_game import LaneGame

        # Cả 3 loại AI (neat, supervised, hybrid) trên mức hard phải nhảy/cúi vượt nhiều vật cản
        for ai_type in ("neat", "supervised", "hybrid"):
            lane = LaneGame(1, "ai", dino_folder="ai_dino")
            opp = AIOpponent(ai_type=ai_type, difficulty="hard")
            for _ in range(900):  # 15 giây chạy thực tế
                if lane.game_over:
                    break
                act = opp.predict(lane.dino, lane.obstacles, lane.game_speed, ground_y=lane.dino.ground_y, dt=1 / 60)
                lane.update(action=act, jump_held=False, dt=1 / 60)
            self.assertGreaterEqual(
                lane.obstacles_dodged,
                5,
                f"AI '{ai_type}' must actively jump/duck and clear obstacles (got {lane.obstacles_dodged})",
            )

        # Kiểm tra sau khi Bot chết, shake_timer PHẢI giảm về 0.0 sạch sẽ (không rung liên tục)
        lane = LaneGame(1, "ai", dino_folder="ai_dino")
        lane.game_over = True
        lane.shake_timer = 0.25
        for _ in range(25):
            lane.update(dt=1 / 60)
        self.assertEqual(lane.shake_timer, 0.0)

    def test_09_no_coin_obstacle_overlap_and_high_speed_spacing(self) -> None:
        import config.settings as gs
        from src.game_manager import GameManager
        from src.lane_game import LaneGame
        from src.obstacle import compute_safe_obstacle_gap

        # 1. Khoảng cách tối thiểu giữa vật cản ở mọi tốc độ phải luôn lớn hơn quãng đường 1 cú nhảy (~37.4 * v) + chiều rộng vật cản
        for spd in (7.5, 11.0, 15.0, 19.0):
            min_gap, max_gap = compute_safe_obstacle_gap(spd, prev_was_bird=False)
            jump_air_dist = (2.0 * abs(gs.JUMP_VELOCITY) / gs.GRAVITY) * spd
            self.assertGreater(
                min_gap,
                jump_air_dist + 80.0,
                f"At speed={spd}, min_gap={min_gap:.1f} must exceed jump distance ({jump_air_dist:.1f}) + margin",
            )
            self.assertGreater(max_gap, min_gap)
            bird_gap, _ = compute_safe_obstacle_gap(spd, prev_was_bird=True)
            self.assertGreater(bird_gap, min_gap)

        # 2. Chạy mô phỏng 1500 frame (cả Classic và LaneGame ở tốc độ cao) với bất tử -> 0 xu/item nào dính cây/chim!
        for runner in (GameManager(self.screen, mode="endless"), LaneGame(0, "human")):
            if hasattr(runner, "show_tutorial"):
                runner.show_tutorial = False
            runner.score = 400  # Ép chạy tốc độ cao
            for _ in range(1500):
                runner.dino.invuln_timer = 1.0  # Không chết để kiểm tra spawn liên tục
                runner.update(dt=1 / 60)
                for it in runner.items:
                    ir = it.get_rect()
                    for obs in runner.obstacles:
                        # Không được chồng chéo ngang với bất kỳ cây/đá/chim nào (cách ít nhất 30px)
                        overlap_x = (ir.right + 30 > obs.x) and (ir.left - 30 < obs.x + obs.width)
                        self.assertFalse(
                            overlap_x,
                            f"Item {type(it).__name__} at x={ir.x}..{ir.right} collided with {type(obs).__name__} at x={obs.x:.1f}..{obs.x + obs.width:.1f}",
                        )

    def test_10_active_sword_slash_lane_sync_and_pause_quick_settings(self) -> None:
        from src.game_manager import GameManager
        from src.lane_game import LaneGame
        from src.menu import Menu
        from src.obstacle import Cactus
        from src.storage import get_settings
        from src.ui import UILayer

        # 1. Kiếm phải chém vỡ vật cản tiến vào trong SUỐT thời gian hoạt ảnh chém đang chạy (không chết oan!)
        gm = GameManager(self.screen, mode="classic")
        gm.show_tutorial = False
        gm.dino.sword_charges = 1
        # Đặt cây ngay ngoài tầm lúc vừa bấm T (x=340 > slash_right≈304), rồi lao vào vệt kiếm sau vài frame
        c = Cactus(gm.dino.x + 240, 7.5)
        gm.obstacles = [c]
        gm.try_sword_slash()
        self.assertTrue(gm.dino.slash_effect_active)
        self.assertIn(c, gm.obstacles)  # Chưa chạm ở frame 0
        for _ in range(10):
            gm.update(dt=1 / 60)
        self.assertFalse(gm.game_over, "Dino must NOT die while active sword slash is slicing the obstacle!")
        self.assertNotIn(c, gm.obstacles, "Obstacle entering active sword slash must be destroyed")

        # 2. Đồng bộ 2 làn giống nhau bằng SharedTrack: kể cả khi làn A chạy nhanh hơn (ăn SpeedItem),
        #    chuỗi vật cản #0..#N ở cả 2 làn PHẢI giống hệt nhau 100% mãi mãi!
        from src.track_generator import SharedTrack

        shared = SharedTrack(seed=424242, difficulty_mult=1.0)
        lane_a = LaneGame(0, "human", track=shared)
        lane_b = LaneGame(1, "human", track=shared)
        lane_a.speed_timer = 4.0  # Ép làn A chạy nhanh hơn làn B
        seen_a, seen_b = [], []
        for _ in range(750):
            lane_a.dino.invuln_timer = 1.0
            lane_b.dino.invuln_timer = 1.0
            prev_a, prev_b = len(lane_a.obstacles), len(lane_b.obstacles)
            lane_a.update(dt=1 / 60)
            lane_b.update(dt=1 / 60)
            for o in lane_a.obstacles[prev_a:]:
                seen_a.append((type(o).__name__, round(o.y, 1), getattr(o, "image_path", "")))
            for o in lane_b.obstacles[prev_b:]:
                seen_b.append((type(o).__name__, round(o.y, 1), getattr(o, "image_path", "")))
        n_common = min(len(seen_a), len(seen_b))
        self.assertGreaterEqual(n_common, 5)
        self.assertEqual(seen_a[:n_common], seen_b[:n_common], "SharedTrack must stay 100% identical even with speed differences!")

        # 3. Kiểm tra AI cúi hết đuôi chim không đứng dậy sớm & mức Easy đạt >= 400 điểm
        from src.ai_inference import AIOpponent
        track_ai = SharedTrack(seed=999, difficulty_mult=1.0)
        ai_lane = LaneGame(1, "ai", dino_folder="ai_dino", track=track_ai)
        opp_easy = AIOpponent(ai_type="neat", difficulty="easy")
        for _ in range(9000):
            if ai_lane.game_over:
                break
            act = opp_easy.predict(ai_lane.dino, ai_lane.obstacles, ai_lane.game_speed, ground_y=ai_lane.dino.ground_y, dt=1 / 60)
            ai_lane.update(action=act, jump_held=False, dt=1 / 60)
        self.assertGreaterEqual(ai_lane.score, 400, f"Easy AI must reach at least 400+ score (got {ai_lane.score})")

        # 3. Pause Menu Quick Settings chỉnh âm lượng trực tiếp & Settings chung không còn độ khó
        ui = UILayer()
        s = get_settings()
        old_vol = s.music_volume
        ui.draw_pause_menu(self.screen, mouse_pos=(640, 360))
        res = ui.hit_test_pause(ui.pause_setting_rects["music_plus"].center)
        self.assertEqual(res, "setting_changed")
        self.assertAlmostEqual(s.music_volume, min(1.0, round(old_vol + 0.1, 1)))

        menu = Menu(self.screen)
        setting_keys = [k for k, _ in menu._settings_rows()]
        self.assertNotIn("difficulty", setting_keys)
        self.assertNotIn("ai_difficulty", setting_keys)

    def test_11_all_maps_assets_duck_clearance_and_biome_cycle(self) -> None:
        from src.assets_loader import load_image
        from src.game_manager import GameManager
        from src.maps import MAP_ORDER, get_map_config
        from src.obstacle import Bird, HoverWispObstacle

        for mid in MAP_ORDER:
            cfg = get_map_config(mid)
            self.assertIsNotNone(load_image(cfg.tile_path), f"Missing ground tile for map '{mid}'")
            if cfg.bg_far_path:
                self.assertIsNotNone(load_image(cfg.bg_far_path), f"Missing bg_far for map '{mid}'")
            if cfg.bg_mid_path:
                self.assertIsNotNone(load_image(cfg.bg_mid_path), f"Missing bg_mid for map '{mid}'")
            for sp in cfg.ground_sprites:
                self.assertIsNotNone(load_image(sp), f"Missing ground obstacle '{sp}' for map '{mid}'")
            for af in cfg.aerial_frames:
                self.assertIsNotNone(load_image(af), f"Missing aerial frame '{af}' for map '{mid}'")
            if cfg.special_sprite:
                self.assertIsNotNone(load_image(cfg.special_sprite), f"Missing special sprite for map '{mid}'")

            # Kiểm tra mọi sinh vật bay của từng map: cúi chui lọt 100%, đứng chạm chuẩn
            gm = GameManager(self.screen, mode="classic", map_id=mid)
            gm.show_tutorial = False
            gm.dino.duck(True)
            gm.dino.update(dt=1 / 60)
            aerial = Bird(gm.dino.x, 8.0, ground_y=gm.dino.ground_y, silent=True, map_id=mid)
            aerial.y = float(gm.dino.ground_y - 106)
            for f_idx in range(len(cfg.aerial_frames)):
                aerial.anim_frame = f_idx
                for bx in range(gm.dino.x - 36, gm.dino.x + 76, 14):
                    aerial.x = float(bx)
                    gm.obstacles = [aerial]
                    gm.game_over = False
                    self.assertFalse(
                        gm.check_collision(),
                        f"Map '{mid}' low aerial hit ducking Dino at frame={f_idx}, x={bx}",
                    )

            gm.dino.duck(False)
            gm.dino.update(dt=1 / 60)
            aerial.x = float(gm.dino.x - 6)
            gm.obstacles = [aerial]
            gm.game_over = False
            self.assertTrue(gm.check_collision(), f"Map '{mid}' standing Dino must hit low aerial")

        # Kiểm tra riêng HoverWispObstacle của Volcano khi cúi ở điểm thấp nhất sóng sin
        gm_v = GameManager(self.screen, mode="classic", map_id="volcano")
        gm_v.show_tutorial = False
        gm_v.dino.duck(True)
        gm_v.dino.update(dt=1 / 60)
        wisp = HoverWispObstacle(gm_v.dino.x, 8.0, ground_y=gm_v.dino.ground_y, silent=True, map_id="volcano")
        wisp._base_y = float(gm_v.dino.ground_y - 110)
        wisp.y = wisp._base_y + 4.0  # Đỉnh thấp nhất của dao động sin
        gm_v.obstacles = [wisp]
        self.assertFalse(gm_v.check_collision(), "Ducking Dino must clear Volcano Lava Wisp at lowest sine point")

        # Kiểm tra Endless Auto-Cycle tự động chuyển đủ 5 map theo mốc 300 điểm
        gm_cyc = GameManager(self.screen, mode="endless", map_id="cycle")
        self.assertEqual(gm_cyc.map_id, "valley")
        gm_cyc._add_score(300)
        self.assertEqual(gm_cyc.map_id, "desert")
        gm_cyc._add_score(300)
        self.assertEqual(gm_cyc.map_id, "volcano")
        gm_cyc._add_score(300)
        self.assertEqual(gm_cyc.map_id, "glacier")
        gm_cyc._add_score(300)
        self.assertEqual(gm_cyc.map_id, "cyber")
        self.assertEqual(len(gm_cyc.maps_visited), 5)

    def test_12_unique_skins_passives_and_persistence(self) -> None:
        import config.settings as gs
        from src.assets_loader import get_sheet
        from src.game_manager import GameManager
        from src.items import Shield, SpeedItem
        from src.storage import get_profile, get_settings, reset_stores

        self.assertEqual(len(gs.SKIN_CATALOG), 8)
        base_move = get_sheet("dino/move.png", 6, 80, 80)[0]
        base_mask = pygame.mask.from_surface(base_move)

        for entry in gs.SKIN_CATALOG:
            sid = entry["id"]
            self.assertEqual(len(get_sheet(f"{sid}/idle.png", 3, 80, 80)), 3, f"{sid}/idle.png invalid")
            self.assertEqual(len(get_sheet(f"{sid}/move.png", 6, 80, 80)), 6, f"{sid}/move.png invalid")
            self.assertEqual(len(get_sheet(f"{sid}/jump.png", 4, 80, 80)), 4, f"{sid}/jump.png invalid")
            self.assertEqual(len(get_sheet(f"{sid}/bow.png", 6, 86, 58)), 6, f"{sid}/bow.png invalid")
            self.assertEqual(len(get_sheet(f"{sid}/slash_sword.png", 7, 180, 120)), 7, f"{sid}/slash_sword.png invalid")

            if sid not in ("dino", "dino2", "dino3"):
                # Xác minh silhouette 5 skin mới thực sự khác biệt so với khủng long gốc
                cur_move = get_sheet(f"{sid}/move.png", 6, 80, 80)[0]
                cur_mask = pygame.mask.from_surface(cur_move)
                xor_mask = base_mask.copy()
                xor_mask.erase(cur_mask, (0, 0))
                rev_mask = cur_mask.copy()
                rev_mask.erase(base_mask, (0, 0))
                diff_pixels = xor_mask.count() + rev_mask.count()
                self.assertGreater(diff_pixels, 600, f"Unique skin '{sid}' must have a distinct silhouette from dino")

        # Kiểm tra mua skin mới, chọn map mới & lưu bền vững qua reset_stores()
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

        # Kiểm tra chỉ số thụ động hoạt động thực tế
        gm_gk = GameManager(self.screen, mode="classic", map_id="valley")
        self.assertEqual(gm_gk.dino.sword_charges, 1, "ghost_knight must start with +1 sword")
        gm_gk.dino.has_shield = True
        gm_gk.dino.trigger_shield_break()
        self.assertAlmostEqual(gm_gk.dino.invuln_timer, gs.SHIELD_INVULN_DURATION + 0.4, delta=0.01)

        s = get_settings()
        s.skin_dino = "dino2"
        s.save()
        gm_d2 = GameManager(self.screen, mode="classic", map_id="valley")
        gm_d2.show_tutorial = False
        gm_d2.items = [SpeedItem(gm_d2.dino.x + 10, 8.0, ground_y=gm_d2.dino.ground_y)]
        gm_d2.check_items()
        self.assertAlmostEqual(gm_d2.speed_timer, gs.SPEED_BUFF_DURATION + 2.0, delta=0.05)

        s.skin_dino = "dino3"
        s.save()
        gm_d3 = GameManager(self.screen, mode="classic", map_id="valley")
        gm_d3.show_tutorial = False
        gm_d3.items = [Shield(gm_d3.dino.x + 10, 8.0, ground_y=gm_d3.dino.ground_y)]
        gm_d3.check_items()
        self.assertAlmostEqual(gm_d3.shield_timer, gs.SHIELD_BUFF_DURATION + 3.0, delta=0.05)

    def test_13_new_items_mechanics_and_shared_track(self) -> None:
        import config.settings as gs
        from src.game_manager import GameManager
        from src.items import Coin, DoubleJumpItem, MagnetItem, MysteryChestItem, SlowMoItem
        from src.lane_game import LaneGame
        from src.track_generator import SharedTrack

        gm = GameManager(self.screen, mode="classic", map_id="valley")
        gm.show_tutorial = False

        # 1. MagnetItem kéo xu trong bán kính lại gần và thu thập được
        gm.items = [MagnetItem(gm.dino.x + 10, 8.0, ground_y=gm.dino.ground_y)]
        gm.check_items()
        self.assertGreater(gm.magnet_timer, 7.0)
        far_coin = Coin(gm.dino.x + 210, 8.0, ground_y=gm.dino.ground_y, y_offset=60.0)
        gm.items = [far_coin]
        start_x = far_coin.x
        gm.update(dt=1 / 60)
        self.assertLess(far_coin.x, start_x - 10.0, "Magnet must actively pull nearby coins toward Dino")

        # 2. SlowMoItem làm chậm tốc độ còn 0.75x
        gm.reset()
        gm.show_tutorial = False
        gm.update(dt=1 / 60)
        normal_spd = gm.game_speed
        gm.items = [SlowMoItem(gm.dino.x + 10, 8.0, ground_y=gm.dino.ground_y)]
        gm.check_items()
        gm.update(dt=1 / 60)
        self.assertAlmostEqual(gm.game_speed / normal_spd, gs.SLOWMO_SPEED_MULTIPLIER, delta=0.03)

        # 3. DoubleJumpItem cho phép nhảy lần 2 trên không (chặn lần 3) & reset khi tiếp đất
        gm.reset()
        gm.show_tutorial = False
        gm.items = [DoubleJumpItem(gm.dino.x + 10, 8.0, ground_y=gm.dino.ground_y)]
        gm.check_items()
        self.assertTrue(gm.dino.double_jump_enabled)
        gm.dino.jump_press()
        for _ in range(10):
            gm.dino.update(jump_held=False, dt=1 / 60)
        self.assertTrue(gm.dino.is_jumping)
        gm.dino.jump_press()
        self.assertTrue(gm.dino.just_double_jumped, "DoubleJump must trigger mid-air second jump")
        self.assertAlmostEqual(gm.dino.vel_y, gs.DOUBLE_JUMP_VELOCITY, delta=0.01)
        # Không thể nhảy lần 3 trên không
        gm.dino.just_double_jumped = False
        gm.dino.vel_y = 2.0
        gm.dino.jump_press()
        self.assertFalse(gm.dino.just_double_jumped, "Must NOT allow triple jump in one airtime")

        # 4. MysteryChestItem trao phần thưởng và tăng chests_opened
        gm.reset()
        gm.show_tutorial = False
        gm.items = [MysteryChestItem(gm.dino.x + 10, 8.0, ground_y=gm.dino.ground_y)]
        gm.check_items()
        self.assertEqual(gm.chests_opened, 1)
        self.assertGreater(gm.score, 0)

        # 5. SharedTrack đồng bộ 100% 2 làn trên mọi Map mới
        for mid in ("desert", "volcano", "glacier", "cyber"):
            shared = SharedTrack(seed=777123, difficulty_mult=1.0, map_id=mid)
            l1 = LaneGame(0, "human", track=shared)
            l2 = LaneGame(1, "human", track=shared)
            seen1, seen2 = [], []
            for _ in range(420):
                l1.dino.invuln_timer = 1.0
                l2.dino.invuln_timer = 1.0
                p1, p2 = len(l1.obstacles), len(l2.obstacles)
                l1.update(dt=1 / 60)
                l2.update(dt=1 / 60)
                for o in l1.obstacles[p1:]:
                    seen1.append((type(o).__name__, round(o.y, 1), o.map_id))
                for o in l2.obstacles[p2:]:
                    seen2.append((type(o).__name__, round(o.y, 1), o.map_id))
            n = min(len(seen1), len(seen2))
            self.assertGreaterEqual(n, 3, f"SharedTrack on '{mid}' must spawn obstacles")
            self.assertEqual(seen1[:n], seen2[:n], f"SharedTrack 2-lane sync failed on map '{mid}'")

    def test_14_ai_plays_all_new_maps_and_menu_v2_smoke(self) -> None:
        from src.ai_inference import AIOpponent
        from src.game_manager import GameManager
        from src.lane_game import LaneGame
        from src.menu import Menu
        from src.track_generator import SharedTrack

        # AI (hard) phải vượt vật cản tốt trên cả 4 map mới (kể cả Tumbleweed & Lava Wisp)
        for mid in ("desert", "volcano", "glacier", "cyber"):
            track = SharedTrack(seed=2026, difficulty_mult=1.0, map_id=mid)
            lane = LaneGame(1, "ai", dino_folder="ai_dino", track=track)
            opp = AIOpponent(ai_type="hybrid", difficulty="hard")
            for _ in range(900):
                if lane.game_over:
                    break
                act = opp.predict(lane.dino, lane.obstacles, lane.game_speed, ground_y=lane.dino.ground_y, dt=1 / 60)
                lane.update(action=act, jump_held=False, dt=1 / 60)
            self.assertGreaterEqual(
                lane.obstacles_dodged,
                5,
                f"AI must reliably play and dodge obstacles on map '{mid}' (got {lane.obstacles_dodged})",
            )

            # Render smoke test môi trường 2 lớp parallax + thời tiết
            gm = GameManager(self.screen, mode="endless", map_id=mid)
            gm.show_tutorial = False
            gm.magnet_timer = 5.0
            gm.slowmo_timer = 3.0
            gm.double_jump_timer = 6.0
            gm.shield_timer = 8.0
            gm.x2_timer = 4.0
            gm.dino.sword_charges = 2
            for _ in range(30):
                gm.update(dt=1 / 60)
                gm.draw(mouse_pos=(640, 360))

        # Smoke test Menu v2 (Shop trang 1 & trang 2, Info 2 cột 9 item, Solo/PVE/PVP Map Selector)
        menu = Menu(self.screen)
        for page in (0, 1):
            menu._set_state(Menu.STATE_SHOP)
            menu.shop_page = page
            menu._draw_shop((640, 360))
            self.assertEqual(len(menu._shop_rects), 4)
        menu._set_state(Menu.STATE_INFO)
        menu._draw_info()
        menu._set_state(Menu.STATE_SOLO)
        menu._draw_solo((640, 360))
        self.assertTrue(any(grp == "selected_map" for _, grp, _ in menu._option_pills))


if __name__ == "__main__":
    unittest.main()
