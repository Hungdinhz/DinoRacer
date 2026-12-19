"""
PPO Training Pipeline (Stable-Baselines3) for DinoRacer 2D Platformer.
Features:
- Parallel environments (`SubprocVecEnv`, automatic `DummyVecEnv` fallback for `--n-envs 1`)
- TensorBoard logging + fixed `--seed` reproducibility + periodic checkpoints
- 3-stage Curriculum (`stage 0: basic -> stage 1: tunnels/blocks/enemies -> stage 2: PvP self-play`)
- PvP Self-Play Opponent Pool: samples historical checkpoints to prevent cyclic forgetting!

Usage (after `pip install -r requirements-ai.txt`):
    python tools/train_ppo.py --stage 0 --timesteps 200000 --n-envs 4 --seed 42
    python tools/train_ppo.py --stage 1 --timesteps 500000 --resume models_ppo/stage0_final.zip
    python tools/train_ppo.py --stage 2 --timesteps 800000 --resume models_ppo/stage1_final.zip --selfplay-pool models_ppo/pool
"""
from __future__ import annotations

import argparse
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _make_env(stage: int, seed: int, rank: int, pool_dir: str | None, randomize: bool):
    def _init():
        from src.ai.platformer_env import DinoPlatformerEnv

        opp_policy = None
        if stage >= 2 and pool_dir:
            pdir = Path(pool_dir)
            zips = sorted(pdir.glob("*.zip"))
            if zips:
                try:
                    import numpy as np
                    from stable_baselines3 import PPO

                    chosen = random.Random(seed + rank).choice(zips)
                    opp_model = PPO.load(str(chosen), device="cpu")

                    def _opp_fn(obs_vec):
                        act, _ = opp_model.predict(np.asarray(obs_vec, dtype=np.float32), deterministic=False)
                        return act

                    opp_policy = _opp_fn
                except Exception:
                    opp_policy = None

        return DinoPlatformerEnv(
            curriculum_stage=stage,
            domain_randomization=randomize,
            opponent_policy=opp_policy,
            seed=seed + rank * 101,
        )

    return _init


def main() -> None:
    parser = argparse.ArgumentParser(description="Train DinoRacer Platformer PPO Agent")
    parser.add_argument("--stage", type=int, default=0, choices=[0, 1, 2], help="Curriculum stage (0/1/2)")
    parser.add_argument("--timesteps", type=int, default=200_000)
    parser.add_argument("--n-envs", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--out-dir", default="models_ppo")
    parser.add_argument("--log-dir", default="runs/dino_ppo")
    parser.add_argument("--save-freq", type=int, default=50_000)
    parser.add_argument("--resume", default="")
    parser.add_argument("--selfplay-pool", default="models_ppo/pool")
    parser.add_argument("--no-rand", action="store_true", help="Disable domain randomization")
    args = parser.parse_args()

    try:
        from stable_baselines3 import PPO
        from stable_baselines3.common.callbacks import CheckpointCallback
        from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv
    except ImportError as exc:
        print(f"Missing AI training dependencies ({exc}). Install with: pip install -r requirements-ai.txt")
        sys.exit(1)

    out_dir = Path(args.out_dir)
    pool_dir = Path(args.selfplay_pool)
    out_dir.mkdir(parents=True, exist_ok=True)
    pool_dir.mkdir(parents=True, exist_ok=True)

    env_fns = [
        _make_env(args.stage, args.seed, i, str(pool_dir), not args.no_rand)
        for i in range(max(1, args.n_envs))
    ]
    vec_env = SubprocVecEnv(env_fns) if args.n_envs > 1 else DummyVecEnv(env_fns)

    if args.resume and Path(args.resume).exists():
        print(f"Resuming PPO from {args.resume}...")
        model = PPO.load(args.resume, env=vec_env, tensorboard_log=args.log_dir)
    else:
        model = PPO(
            "MlpPolicy",
            vec_env,
            learning_rate=args.lr,
            n_steps=1024,
            batch_size=128,
            n_epochs=10,
            gamma=0.99,
            gae_lambda=0.95,
            clip_range=0.2,
            ent_coef=0.01,
            seed=args.seed,
            tensorboard_log=args.log_dir,
            verbose=1,
        )

    cb = CheckpointCallback(
        save_freq=max(1000, args.save_freq // max(1, args.n_envs)),
        save_path=str(pool_dir),
        name_prefix=f"ppo_s{args.stage}",
    )
    model.learn(total_timesteps=args.timesteps, callback=cb, tb_log_name=f"stage{args.stage}")

    final_path = out_dir / f"stage{args.stage}_final.zip"
    model.save(str(final_path))
    pool_copy = pool_dir / f"stage{args.stage}_final.zip"
    model.save(str(pool_copy))
    print(f"Saved final checkpoint: {final_path} (added to self-play pool: {pool_copy})")
    vec_env.close()


if __name__ == "__main__":
    main()
