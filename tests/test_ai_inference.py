"""Placeholder AI smoke test for Stage 2 (full PPO/Gymnasium/ONNX tests live in test_stage6_ai_env.py)."""
from __future__ import annotations

from src.gameplay.versus_mode import SingleLaneVersusSession
from src.sim import SIM_DT, SimInput
from tests._helpers import HeadlessGameTestCase


class TestAIInferenceAndOpponents(HeadlessGameTestCase):
    def test_pve_single_lane_bots_actually_move_and_score(self) -> None:
        sess = SingleLaneVersusSession(
            self.screen, mode="pve", map_id="valley", bot_count=2, bot_difficulty="normal", seed=42
        )
        sess.countdown = 0.0
        bot_start_x = sess.sim.players["bot_1"].hb_cx
        for _ in range(180):
            sess.step({"p1": SimInput(move_x=1)}, dt=SIM_DT)
            sess.draw(mouse_pos=(640, 360))
        self.assertGreater(sess.sim.players["bot_1"].hb_cx, bot_start_x + 200.0)
        self.assertGreater(sess.sim.players["bot_1"].score, 0)
