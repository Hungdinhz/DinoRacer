"""
Gymnasium-Compatible Headless Training Environment wrapping `src/sim/WorldSim` directly in-process.
Why direct in-process Python instead of IPC/subprocess?
- `WorldSim` is already 100% pure Python with zero Pygame/DOM overhead -> runs thousands of steps/sec
  with zero serialization cost!
- Gracefully works whether `gymnasium` / `numpy` are installed or not (lazy-checked).
"""
from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Any, Callable, Optional

from src.ai.observation import ACTION_NVEC, OBS_DIM, decode_action, extract_observation
from src.sim.constants import SIM_DT, TILE_SIZE, TileId
from src.sim.sim_types import SimInput
from src.sim.world_sim import SimTileMap, WorldSim


@dataclass
class RewardConfig:
    """Explicit tunable reward weights (documented in docs/AI_TRAINING.md)."""
    progress_per_px: float = 0.015
    coin_reward: float = 1.5
    star_coin_reward: float = 5.0
    block_bump_reward: float = 2.0
    enemy_kill_reward: float = 3.0
    boss_damage_reward: float = 0.15
    goal_clear_reward: float = 25.0
    pvp_win_reward: float = 30.0
    pvp_lose_penalty: float = -20.0
    damage_penalty: float = -6.0
    death_penalty: float = -20.0
    stall_penalty: float = -0.02
    oscillation_penalty: float = -0.05


class _FallbackBoxSpace:
    def __init__(self, low: float, high: float, shape: tuple[int, ...]) -> None:
        self.low = low
        self.high = high
        self.shape = shape

    def contains(self, x: Any) -> bool:
        return len(x) == self.shape[0] and all(self.low <= float(v) <= self.high for v in x)


class _FallbackMultiDiscreteSpace:
    def __init__(self, nvec: tuple[int, ...]) -> None:
        self.nvec = tuple(nvec)

    def sample(self, rng: Optional[random.Random] = None) -> list[int]:
        r = rng or random.Random()
        return [r.randrange(n) for n in self.nvec]


def _get_gym_base_class():
    try:
        import gymnasium as gym
        return gym.Env
    except Exception:
        return object


def _build_curriculum_sim(
    curriculum_stage: int,
    seed: int,
    domain_randomization: bool,
) -> WorldSim:
    rng = random.Random(seed)
    rows = 16
    floor_row = 13
    cols = 60 if curriculum_stage == 0 else (90 if curriculum_stage == 1 else 105)
    tm = SimTileMap(cols, rows, tile_size=TILE_SIZE)

    for c in range(cols):
        for r in range(floor_row, rows):
            tm.set_tile(c, r, TileId.SOLID)
    for r in range(rows):
        tm.set_tile(0, r, TileId.SOLID)
        tm.set_tile(cols - 1, r, TileId.SOLID)

    # Curriculum 0: flat track + gentle coins + a few low step hurdles
    if curriculum_stage == 0:
        for c in range(8, cols - 10, 5):
            tm.set_tile(c, floor_row - 3, TileId.QUESTION, reward="coin")
        for c in range(16, cols - 12, 16):
            tm.set_tile(c, floor_row - 1, TileId.SOLID)
    else:
        # Curriculum 1 & 2: pits, ?/brick blocks (>=2 tiles clear), 1-tile crouch tunnel + upper bypass, enemies!
        for base in range(12, cols - 14, 18):
            tm.set_tile(base, floor_row - 3, TileId.QUESTION, reward="coin")
            tm.set_tile(base + 2, floor_row - 3, TileId.BRICK, reward="none")
            tm.set_tile(base + 3, floor_row - 3, TileId.QUESTION, reward="mushroom_big")
            # Optional narrow crouch tunnel with wide upper bypass
            if base % 36 == 12:
                for tc in range(base + 6, base + 9):
                    tm.set_tile(tc, floor_row - 2, TileId.SOLID)
                    tm.set_tile(tc, floor_row - 3, TileId.BRICK)
                tm.set_tile(base + 5, floor_row - 2, TileId.ONE_WAY)
            # Small 2-tile chasm
            elif base + 8 < cols - 10:
                for gc in (base + 6, base + 7):
                    for gr in range(floor_row, rows):
                        tm.set_tile(gc, gr, TileId.EMPTY)

    mode = "pvp" if curriculum_stage >= 2 else "solo"
    spawn_jitter = rng.uniform(-24.0, 24.0) if domain_randomization else 0.0
    sim = WorldSim(
        tm,
        seed=seed,
        mode=mode,
        map_id=rng.choice(["valley", "desert", "glacier"]) if domain_randomization else "valley",
        spawn_pos=(max(64.0, 140.0 + spawn_jitter), float(floor_row * TILE_SIZE)),
        goal_x=float((cols - 6) * TILE_SIZE),
        goal_ground_y=float(floor_row * TILE_SIZE),
        max_time_sec=90.0,
    )

    for c in range(6, cols - 8, 4):
        sim.add_coin(float(c * TILE_SIZE + 6), float((floor_row - 2) * TILE_SIZE))

    if curriculum_stage >= 1:
        for c in range(18, cols - 12, 13):
            spd_mult = rng.uniform(0.85, 1.15) if domain_randomization else 1.0
            en_kind = rng.choice(["walker", "shell"]) if curriculum_stage >= 2 else "walker"
            sim.add_enemy(en_kind, float(c * TILE_SIZE), float(floor_row * TILE_SIZE - 44), speed=95.0 * spd_mult)

    sim.add_player("agent", name="PPO_Agent", skin_id="dino", is_bot=True)
    if curriculum_stage >= 2:
        sim.add_player("opponent", name="Rival_Bot", skin_id="slime_king", is_bot=True, spawn_offset_x=28.0)
    return sim


class DinoPlatformerEnv(_get_gym_base_class()):  # type: ignore[misc]
    """Gymnasium-standard environment wrapping WorldSim directly."""

    metadata = {"render_modes": []}

    def __init__(
        self,
        curriculum_stage: int = 1,
        domain_randomization: bool = True,
        reward_cfg: Optional[RewardConfig] = None,
        max_steps: int = 1800,
        opponent_policy: Optional[Callable[[list[float]], Any]] = None,
        seed: int = 42,
    ) -> None:
        super().__init__()
        self.curriculum_stage = max(0, min(2, int(curriculum_stage)))
        self.domain_randomization = bool(domain_randomization)
        self.reward_cfg = reward_cfg or RewardConfig()
        self.max_steps = int(max_steps)
        self.opponent_policy = opponent_policy
        self._base_seed = int(seed)
        self._rng = random.Random(self._base_seed)

        try:
            import gymnasium as gym
            import numpy as np
            self._use_numpy = True
            self.observation_space = gym.spaces.Box(low=-1.0, high=1.0, shape=(OBS_DIM,), dtype=np.float32)
            self.action_space = gym.spaces.MultiDiscrete(list(ACTION_NVEC))
        except Exception:
            self._use_numpy = False
            self.observation_space = _FallbackBoxSpace(-1.0, 1.0, (OBS_DIM,))
            self.action_space = _FallbackMultiDiscreteSpace(ACTION_NVEC)

        self.sim: Optional[WorldSim] = None
        self._steps = 0
        self._prev_jump_held = False
        self._opp_prev_jump = False
        self._last_max_x = 0.0
        self._last_dir = 0
        self._stall_ticks = 0
        self._prev_hp = 3
        self._prev_coins = 0
        self._prev_blocks = 0
        self._prev_kills = 0
        self._prev_boss_dmg = 0

    def _fmt_obs(self, obs_list: list[float]):
        if self._use_numpy:
            import numpy as np
            return np.asarray(obs_list, dtype=np.float32)
        return obs_list

    def reset(self, *, seed: Optional[int] = None, options: Optional[dict[str, Any]] = None):
        if seed is not None:
            self._base_seed = int(seed)
            self._rng = random.Random(self._base_seed)
        ep_seed = self._base_seed if seed is not None else self._rng.randint(1, 1_000_000)

        stage = self.curriculum_stage
        if options and "curriculum_stage" in options:
            stage = max(0, min(2, int(options["curriculum_stage"])))

        self.sim = _build_curriculum_sim(stage, ep_seed, self.domain_randomization)
        p = self.sim.players["agent"]
        self._steps = 0
        self._prev_jump_held = False
        self._opp_prev_jump = False
        self._last_max_x = p.hb_cx
        self._last_dir = 0
        self._stall_ticks = 0
        self._prev_hp = p.hp
        self._prev_coins = p.coins
        self._prev_blocks = p.blocks_bumped
        self._prev_kills = p.enemies_killed
        self._prev_boss_dmg = p.boss_damage_dealt

        obs = self._fmt_obs(extract_observation(self.sim, "agent"))
        return obs, {"seed": ep_seed, "curriculum_stage": stage}

    def step(self, action: Any):
        assert self.sim is not None, "Call reset() before step()"
        self._steps += 1
        rc = self.reward_cfg
        inp = decode_action(action, prev_jump_held=self._prev_jump_held)
        self._prev_jump_held = inp.jump_held

        inps: dict[str, SimInput] = {"agent": inp}
        if "opponent" in self.sim.players and self.sim.players["opponent"].alive:
            opp_obs = extract_observation(self.sim, "opponent")
            if self.opponent_policy is not None:
                opp_act = self.opponent_policy(opp_obs)
            else:
                from src.ai.bot_agent import RuleBasedPlatformerBot
                opp_act = RuleBasedPlatformerBot().decide_action(opp_obs)
            opp_inp = decode_action(opp_act, prev_jump_held=self._opp_prev_jump)
            self._opp_prev_jump = opp_inp.jump_held
            inps["opponent"] = opp_inp

        events = self.sim.step(inps, dt=SIM_DT)
        p = self.sim.players["agent"]

        reward = 0.0
        # 1. Forward progress
        if p.hb_cx > self._last_max_x:
            reward += (p.hb_cx - self._last_max_x) * rc.progress_per_px
            self._last_max_x = p.hb_cx
            self._stall_ticks = 0
        else:
            self._stall_ticks += 1
            if self._stall_ticks >= 90:  # > 1.5s standing/stalled
                reward += rc.stall_penalty

        # 2. Oscillation penalty
        if inp.move_x != 0 and self._last_dir != 0 and inp.move_x != self._last_dir:
            reward += rc.oscillation_penalty
        if inp.move_x != 0:
            self._last_dir = inp.move_x

        # 3. Collectibles, blocks, combat
        if p.coins > self._prev_coins:
            reward += (p.coins - self._prev_coins) * rc.coin_reward
            self._prev_coins = p.coins
        if p.blocks_bumped > self._prev_blocks:
            reward += (p.blocks_bumped - self._prev_blocks) * rc.block_bump_reward
            self._prev_blocks = p.blocks_bumped
        if p.enemies_killed > self._prev_kills:
            reward += (p.enemies_killed - self._prev_kills) * rc.enemy_kill_reward
            self._prev_kills = p.enemies_killed
        if p.boss_damage_dealt > self._prev_boss_dmg:
            reward += (p.boss_damage_dealt - self._prev_boss_dmg) * rc.boss_damage_reward
            self._prev_boss_dmg = p.boss_damage_dealt
        if any(e.kind == "star_coin" and e.player_id == "agent" for e in events):
            reward += rc.star_coin_reward

        # 4. Damage / death penalties
        if p.hp < self._prev_hp:
            reward += (self._prev_hp - p.hp) * rc.damage_penalty
            self._prev_hp = p.hp
        elif p.hp > self._prev_hp:
            self._prev_hp = p.hp

        terminated = False
        truncated = False
        if not p.alive:
            reward += rc.death_penalty
            terminated = True
        elif p.finished:
            reward += rc.goal_clear_reward
            terminated = True

        if self.sim.match_over:
            terminated = True
            if self.sim.mode == "pvp":
                if self.sim.winner_id == "agent":
                    reward += rc.pvp_win_reward
                elif self.sim.winner_id is not None:
                    reward += rc.pvp_lose_penalty

        if self._steps >= self.max_steps and not terminated:
            truncated = True

        obs = self._fmt_obs(extract_observation(self.sim, "agent"))
        info = {
            "score": p.score,
            "coins": p.coins,
            "alive": p.alive,
            "cleared": p.finished,
            "won": self.sim.winner_id == "agent",
            "x": p.hb_cx,
        }
        return obs, float(reward), terminated, truncated, info
