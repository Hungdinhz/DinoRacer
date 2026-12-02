"""Tests for src/gameplay: collision, shield, sword slash, SharedTrack sync, maps, and v2 items."""
from __future__ import annotations

from tests._helpers import HeadlessGameTestCase


class TestGameplayModes(HeadlessGameTestCase):
    def test_solo_collision_shield_and_record(self) -> None:
        from src.core.storage import get_profile
        from src.entities.obstacle import Cactus
        from src.gameplay.solo_session import SoloGameSession

        gm = SoloGameSession(self.screen, is_ai_mode=False, mode="classic")
        gm.show_tutorial = False
        gm.score = 125
        gm.obstacles_dodged = 55
        gm.coins_earned = 7

        gm.dino.has_shield = True
        gm.shield_timer = 10.0
        gm.obstacles = [Cactus(gm.dino.x + 10, 8.0)]
        self.assertFalse(gm.check_collision())
        self.assertFalse(gm.game_over)
        self.assertFalse(gm.dino.has_shield)
        self.assertGreater(gm.dino.invuln_timer, 0.5)

        gm.dino.invuln_timer = 0.0
        gm.obstacles = [Cactus(gm.dino.x + 10, 8.0)]
        gm.update(dt=1 / 60)
        self.assertTrue(gm.game_over)
        self.assertEqual(get_profile().get_highscore("classic"), 125)
        self.assertEqual(get_profile().coins, 7)

    def test_no_coin_obstacle_overlap_and_high_speed_spacing(self) -> None:
        import config.settings as gs
        from src.entities.obstacle import compute_safe_obstacle_gap
        from src.gameplay.lane import LaneGame
        from src.gameplay.solo_session import SoloGameSession

        for spd in (7.5, 11.0, 15.0, 19.0):
            min_gap, max_gap = compute_safe_obstacle_gap(spd, prev_was_bird=False)
            jump_air_dist = (2.0 * abs(gs.JUMP_VELOCITY) / gs.GRAVITY) * spd
            self.assertGreater(min_gap, jump_air_dist + 80.0)
            self.assertGreater(max_gap, min_gap)
            bird_gap, _ = compute_safe_obstacle_gap(spd, prev_was_bird=True)
            self.assertGreater(bird_gap, min_gap)

        for runner in (SoloGameSession(self.screen, mode="endless"), LaneGame(0, "human")):
            if hasattr(runner, "show_tutorial"):
                runner.show_tutorial = False
            runner.score = 400
            for _ in range(1500):
                runner.dino.invuln_timer = 1.0
                runner.update(dt=1 / 60)
                for it in runner.items:
                    # Skip coins currently being actively pulled horizontally by Coin Magnet
                    if getattr(runner, "magnet_timer", 0.0) > 0.0 and type(it).__name__ == "Coin":
                        continue
                    ir = it.get_rect()
                    for obs in runner.obstacles:
                        overlap_x = (ir.right + 30 > obs.x) and (ir.left - 30 < obs.x + obs.width)
                        self.assertFalse(
                            overlap_x,
                            f"Item {type(it).__name__} overlapped with {type(obs).__name__}",
                        )

    def test_active_sword_slash_and_shared_track_sync(self) -> None:
        from src.entities.obstacle import Cactus
        from src.gameplay.lane import LaneGame
        from src.gameplay.solo_session import SoloGameSession
        from src.gameplay.track import SharedTrack

        gm = SoloGameSession(self.screen, mode="classic")
        gm.show_tutorial = False
        gm.dino.sword_charges = 1
        c = Cactus(gm.dino.x + 240, 7.5)
        gm.obstacles = [c]
        gm.try_sword_slash()
        self.assertTrue(gm.dino.slash_effect_active)
        self.assertIn(c, gm.obstacles)
        for _ in range(10):
            gm.update(dt=1 / 60)
        self.assertFalse(gm.game_over)
        self.assertNotIn(c, gm.obstacles)

        shared = SharedTrack(seed=424242, difficulty_mult=1.0)
        lane_a = LaneGame(0, "human", track=shared)
        lane_b = LaneGame(1, "human", track=shared)
        lane_a.speed_timer = 4.0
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
        self.assertEqual(seen_a[:n_common], seen_b[:n_common])

    def test_all_maps_duck_clearance_and_biome_cycle(self) -> None:
        from config.maps import MAP_ORDER, get_map_config
        from src.entities.obstacle import Bird, HoverWispObstacle
        from src.gameplay.solo_session import SoloGameSession

        for mid in MAP_ORDER:
            cfg = get_map_config(mid)
            gm = SoloGameSession(self.screen, mode="classic", map_id=mid)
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

        # Volcano Lava Wisp clearance at lowest sine point
        gm_v = SoloGameSession(self.screen, mode="classic", map_id="volcano")
        gm_v.show_tutorial = False
        gm_v.dino.duck(True)
        gm_v.dino.update(dt=1 / 60)
        wisp = HoverWispObstacle(gm_v.dino.x, 8.0, ground_y=gm_v.dino.ground_y, silent=True, map_id="volcano")
        wisp._base_y = float(gm_v.dino.ground_y - 110)
        wisp.y = wisp._base_y + 4.0
        gm_v.obstacles = [wisp]
        self.assertFalse(gm_v.check_collision())

        # Endless Auto-Cycle visits all 5 biomes every 300 pts
        gm_cyc = SoloGameSession(self.screen, mode="endless", map_id="cycle")
        self.assertEqual(gm_cyc.map_id, "valley")
        for expected in ("desert", "volcano", "glacier", "cyber"):
            gm_cyc._add_score(300)
            self.assertEqual(gm_cyc.map_id, expected)
        self.assertEqual(len(gm_cyc.maps_visited), 5)

    def test_new_items_mechanics_and_shared_track_across_biomes(self) -> None:
        import config.settings as gs
        from src.entities.items import Coin, DoubleJumpItem, MagnetItem, MysteryChestItem, SlowMoItem
        from src.gameplay.lane import LaneGame
        from src.gameplay.solo_session import SoloGameSession
        from src.gameplay.track import SharedTrack

        gm = SoloGameSession(self.screen, mode="classic", map_id="valley")
        gm.show_tutorial = False

        # 1. Magnet pulls nearby coins
        gm.items = [MagnetItem(gm.dino.x + 10, 8.0, ground_y=gm.dino.ground_y)]
        gm.check_items()
        self.assertGreater(gm.magnet_timer, 7.0)
        far_coin = Coin(gm.dino.x + 210, 8.0, ground_y=gm.dino.ground_y, y_offset=60.0)
        gm.items = [far_coin]
        start_x = far_coin.x
        gm.update(dt=1 / 60)
        self.assertLess(far_coin.x, start_x - 10.0)

        # 2. SlowMo slows game speed to 0.75x
        gm.reset()
        gm.show_tutorial = False
        gm.update(dt=1 / 60)
        normal_spd = gm.game_speed
        gm.items = [SlowMoItem(gm.dino.x + 10, 8.0, ground_y=gm.dino.ground_y)]
        gm.check_items()
        gm.update(dt=1 / 60)
        self.assertAlmostEqual(gm.game_speed / normal_spd, gs.SLOWMO_SPEED_MULTIPLIER, delta=0.03)

        # 3. DoubleJump allows mid-air 2nd jump (blocks 3rd)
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
        self.assertTrue(gm.dino.just_double_jumped)
        self.assertAlmostEqual(gm.dino.vel_y, gs.DOUBLE_JUMP_VELOCITY, delta=0.01)
        gm.dino.just_double_jumped = False
        gm.dino.vel_y = 2.0
        gm.dino.jump_press()
        self.assertFalse(gm.dino.just_double_jumped)

        # 4. MysteryChest grants reward & increments counter
        gm.reset()
        gm.show_tutorial = False
        gm.items = [MysteryChestItem(gm.dino.x + 10, 8.0, ground_y=gm.dino.ground_y)]
        gm.check_items()
        self.assertEqual(gm.chests_opened, 1)
        self.assertGreater(gm.score, 0)

        # 5. SharedTrack stays 100% synced on all 4 expansion maps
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
            self.assertGreaterEqual(n, 3)
            self.assertEqual(seen1[:n], seen2[:n])
