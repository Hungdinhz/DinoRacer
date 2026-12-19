"""Stage 6 Unit Tests: Fair 36-dim Observation, DinoPlatformerEnv Determinism, Rewards, Curriculum, BotAgent (3 tiers + fallback) & eval_ai CLI."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from src.ai import (
    ACTION_NVEC,
    OBS_DIM,
    BotAgent,
    DinoPlatformerEnv,
    RewardConfig,
    RuleBasedPlatformerBot,
    decode_action,
    extract_observation,
)
from src.sim import TILE_SIZE, SimInput, SimTileMap, TileId, WorldSim


class TestStage6AIEnvironment(unittest.TestCase):
    def test_obs_shape_range_and_fair_visibility(self) -> None:
        tm = SimTileMap(cols=60, rows=14, tile_size=TILE_SIZE)
        for c in range(tm.cols):
            tm.set_tile(c, 12, TileId.SOLID)
        sim = WorldSim(tm, seed=10, mode="pve", spawn_pos=(120.0, 12 * TILE_SIZE))
        sim.add_player("p1")
        # Place an enemy FAR off-screen (> 1500px away) -> observation must NOT leak it!
        sim.add_enemy("walker", 2400.0, 12 * TILE_SIZE - 40.0)
        obs = extract_observation(sim, "p1")
        self.assertEqual(len(obs), OBS_DIM)
        self.assertEqual(OBS_DIM, 36)
        self.assertTrue(all(-1.0 <= v <= 1.0 for v in obs))
        # Enemy slot defaults to [1.0, 0.0, 0.0, 0.0] when out of view
        self.assertEqual(obs[22:26], [1.0, 0.0, 0.0, 0.0])

        # Now move enemy inside viewport -> observation detects it!
        sim.enemies[0].x = 300.0
        obs2 = extract_observation(sim, "p1")
        self.assertLess(obs2[22], 1.0)
        self.assertEqual(obs2[24], 1.0)  # stompable

    def test_decode_action_all_dimensions(self) -> None:
        self.assertEqual(ACTION_NVEC, (3, 3, 2, 2))
        s_left_jump = decode_action([0, 1, 0, 0], prev_jump_held=False)
        self.assertEqual(s_left_jump.move_x, -1)
        self.assertTrue(s_left_jump.jump_pressed)
        self.assertTrue(s_left_jump.jump_held)

        s_release = decode_action([1, 0, 1, 1], prev_jump_held=True)
        self.assertEqual(s_release.move_x, 0)
        self.assertTrue(s_release.jump_released)
        self.assertTrue(s_release.sword_pressed)
        self.assertTrue(s_release.skill_pressed)

        s_duck = decode_action([2, 2, 0, 0], prev_jump_held=False)
        self.assertEqual(s_duck.move_x, 1)
        self.assertTrue(s_duck.down_pressed)

    def test_env_reset_determinism_curriculum_and_rewards(self) -> None:
        def _rollout(stage: int, seed: int):
            env = DinoPlatformerEnv(curriculum_stage=stage, domain_randomization=False, max_steps=120)
            obs0, _ = env.reset(seed=seed)
            traj = [list(obs0)]
            total_r = 0.0
            for t in range(60):
                act = [2, 1 if t in (15, 16, 17) else 0, 0, 0]
                obs, r, term, trunc, _ = env.step(act)
                traj.append(list(obs))
                total_r += r
                if term or trunc:
                    break
            return traj, total_r

        t1, r1 = _rollout(stage=1, seed=42)
        t2, r2 = _rollout(stage=1, seed=42)
        self.assertEqual(t1, t2)
        self.assertAlmostEqual(r1, r2, places=6)
        self.assertGreater(r1, 0.0)  # Forward progress produces positive reward!

        # Verify all 3 curriculum stages (0, 1, 2) + domain randomization execute cleanly
        for st in (0, 1, 2):
            env = DinoPlatformerEnv(curriculum_stage=st, domain_randomization=True, max_steps=80)
            obs, info = env.reset(seed=100 + st)
            self.assertEqual(len(obs), 36)
            self.assertEqual(info["curriculum_stage"], st)
            for _ in range(30):
                obs, _, term, trunc, _ = env.step([2, 0, 0, 0])
                self.assertTrue(all(-1.0 <= float(v) <= 1.0 for v in obs))
                if term or trunc:
                    break

    def test_bot_agent_three_tiers_and_corrupt_onnx_fallback(self) -> None:
        env = DinoPlatformerEnv(curriculum_stage=1, domain_randomization=False)
        obs, _ = env.reset(seed=77)
        rb = RuleBasedPlatformerBot()
        raw_act = rb.decide_action(obs)
        self.assertEqual(len(raw_act), 4)

        with tempfile.TemporaryDirectory() as td:
            corrupt = Path(td) / "bad.onnx"
            corrupt.write_bytes(b"not-a-valid-onnx-model")
            for diff in ("easy", "normal", "hard"):
                bot = BotAgent(difficulty=diff, model_path=corrupt, seed=42)
                self.assertFalse(bot.using_onnx)
                act = bot.act(env.sim, "agent")
                self.assertIsInstance(act, SimInput)

        # Missing model path gracefully falls back
        bot_miss = BotAgent(difficulty="hard", model_path="assets/models/nonexistent_xyz.onnx", seed=1)
        self.assertFalse(bot_miss.using_onnx)
        self.assertIsInstance(bot_miss.decide_from_obs(obs), tuple)

    def test_eval_ai_cli_fallback_end_to_end(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "tools/eval_ai.py",
                "--policy",
                "fallback",
                "--difficulty",
                "normal",
                "--stage",
                "1",
                "--episodes",
                "3",
                "--max-steps",
                "180",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["episodes"], 3)
        self.assertIn("mean_score", data)
        self.assertIn("survival_rate", data)
        self.assertIn("clear_rate", data)
        self.assertIn("win_rate", data)


if __name__ == "__main__":
    unittest.main()
