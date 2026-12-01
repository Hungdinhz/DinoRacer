"""Tests for src/ai: pure-Python JSON inference, AI tiers, and multi-biome PVE gameplay."""
from __future__ import annotations

from tests._helpers import HeadlessGameTestCase


class TestAIInferenceAndOpponents(HeadlessGameTestCase):
    def test_pure_python_ai_inference_models(self) -> None:
        from src.ai.inference import AIOpponent, load_neat_json_network, load_supervised_json_models
        from src.entities.dino import Dino
        from src.entities.obstacle import Cactus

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

    def test_pve_ai_actually_plays_and_shake_stops_after_death(self) -> None:
        from src.ai.inference import AIOpponent
        from src.gameplay.lane import LaneGame

        for ai_type in ("neat", "supervised", "hybrid"):
            lane = LaneGame(1, "ai", dino_folder="ai_dino")
            opp = AIOpponent(ai_type=ai_type, difficulty="hard")
            for _ in range(900):
                if lane.game_over:
                    break
                act = opp.predict(
                    lane.dino, lane.obstacles, lane.game_speed, ground_y=lane.dino.ground_y, dt=1 / 60
                )
                lane.update(action=act, jump_held=False, dt=1 / 60)
            self.assertGreaterEqual(
                lane.obstacles_dodged,
                5,
                f"AI '{ai_type}' must actively jump/duck and clear obstacles (got {lane.obstacles_dodged})",
            )

        lane = LaneGame(1, "ai", dino_folder="ai_dino")
        lane.game_over = True
        lane.shake_timer = 0.25
        for _ in range(25):
            lane.update(dt=1 / 60)
        self.assertEqual(lane.shake_timer, 0.0)

    def test_easy_ai_reaches_400_plus_score(self) -> None:
        from src.ai.inference import AIOpponent
        from src.gameplay.lane import LaneGame
        from src.gameplay.track import SharedTrack

        track_ai = SharedTrack(seed=999, difficulty_mult=1.0)
        ai_lane = LaneGame(1, "ai", dino_folder="ai_dino", track=track_ai)
        opp_easy = AIOpponent(ai_type="neat", difficulty="easy")
        for _ in range(9000):
            if ai_lane.game_over:
                break
            act = opp_easy.predict(
                ai_lane.dino,
                ai_lane.obstacles,
                ai_lane.game_speed,
                ground_y=ai_lane.dino.ground_y,
                dt=1 / 60,
            )
            ai_lane.update(action=act, jump_held=False, dt=1 / 60)
        self.assertGreaterEqual(
            ai_lane.score, 400, f"Easy AI must reach at least 400+ score (got {ai_lane.score})"
        )

    def test_ai_plays_all_themed_maps(self) -> None:
        from src.ai.inference import AIOpponent
        from src.gameplay.lane import LaneGame
        from src.gameplay.track import SharedTrack

        for mid in ("desert", "volcano", "glacier", "cyber"):
            track = SharedTrack(seed=2026, difficulty_mult=1.0, map_id=mid)
            lane = LaneGame(1, "ai", dino_folder="ai_dino", track=track)
            opp = AIOpponent(ai_type="hybrid", difficulty="hard")
            for _ in range(900):
                if lane.game_over:
                    break
                act = opp.predict(
                    lane.dino, lane.obstacles, lane.game_speed, ground_y=lane.dino.ground_y, dt=1 / 60
                )
                lane.update(action=act, jump_held=False, dt=1 / 60)
            self.assertGreaterEqual(
                lane.obstacles_dodged,
                5,
                f"AI must reliably play and dodge obstacles on map '{mid}' (got {lane.obstacles_dodged})",
            )
