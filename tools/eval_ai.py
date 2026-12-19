"""
Automated Evaluation Script on Held-Out Unseen Seeds.
Reports: mean_score, mean_reward, survival_rate, clear_rate, win_rate.

Usage:
    python tools/eval_ai.py --policy fallback --difficulty normal --episodes 5 --max-steps 300
    python tools/eval_ai.py --policy onnx --model assets/models/bot_hard.onnx --episodes 20
    python tools/eval_ai.py --policy ppo --model models_ppo/stage2_final.zip --episodes 20
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ai.bot_agent import BotAgent
from src.ai.platformer_env import DinoPlatformerEnv


def evaluate(
    policy: str = "fallback",
    model_path: str = "",
    difficulty: str = "normal",
    stage: int = 1,
    episodes: int = 10,
    max_steps: int = 1200,
    seed_offset: int = 100_000,
) -> dict:
    env = DinoPlatformerEnv(curriculum_stage=stage, domain_randomization=True, max_steps=max_steps)

    ppo_model = None
    bot_agent = None
    if policy == "ppo":
        import numpy as np
        from stable_baselines3 import PPO
        ppo_model = PPO.load(model_path, device="cpu")
    else:
        bot_agent = BotAgent(difficulty=difficulty, model_path=(model_path or None))

    scores = []
    rewards = []
    survived = 0
    cleared = 0
    won = 0

    for ep in range(episodes):
        ep_seed = seed_offset + ep * 17
        obs, _ = env.reset(seed=ep_seed)
        ep_r = 0.0
        info = {}
        for _ in range(max_steps):
            if policy == "ppo" and ppo_model is not None:
                import numpy as np
                act, _ = ppo_model.predict(np.asarray(obs, dtype=np.float32), deterministic=True)
            else:
                assert bot_agent is not None
                act = bot_agent.decide_from_obs(obs)
            obs, r, terminated, truncated, info = env.step(act)
            ep_r += r
            if terminated or truncated:
                break
        scores.append(float(info.get("score", 0)))
        rewards.append(ep_r)
        if info.get("alive", False):
            survived += 1
        if info.get("cleared", False):
            cleared += 1
        if info.get("won", False):
            won += 1

    n = max(1, episodes)
    return {
        "policy": policy,
        "difficulty": difficulty,
        "stage": stage,
        "episodes": episodes,
        "seed_offset": seed_offset,
        "mean_score": round(sum(scores) / n, 2),
        "mean_reward": round(sum(rewards) / n, 2),
        "survival_rate": round(survived / n, 3),
        "clear_rate": round(cleared / n, 3),
        "win_rate": round(won / n, 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate DinoRacer AI Agent on unseen seeds")
    parser.add_argument("--policy", choices=["fallback", "onnx", "ppo"], default="fallback")
    parser.add_argument("--model", default="")
    parser.add_argument("--difficulty", choices=["easy", "normal", "hard"], default="normal")
    parser.add_argument("--stage", type=int, default=1, choices=[0, 1, 2])
    parser.add_argument("--episodes", type=int, default=10)
    parser.add_argument("--max-steps", type=int, default=1200)
    parser.add_argument("--seed-offset", type=int, default=100_000)
    args = parser.parse_args()

    res = evaluate(
        policy=args.policy,
        model_path=args.model,
        difficulty=args.difficulty,
        stage=args.stage,
        episodes=args.episodes,
        max_steps=args.max_steps,
        seed_offset=args.seed_offset,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
