"""
In-Game AI Bot Runner (`BotAgent`) with ONNX Runtime inference + 3 Difficulty Tiers + Fair Fallback.
- Runs strictly on the 36-dim fair observation vector (`extract_observation`) — NEVER cheats!
- Prioritizes `assets/models/bot_{easy,normal,hard}.onnx` via lazy `onnxruntime` import.
- If ONNX Runtime or model file is unavailable/corrupt, seamlessly falls back to `RuleBasedPlatformerBot`
  (consuming the EXACT SAME 36-dim normalized observation vector!).
"""
from __future__ import annotations

from collections import deque
from pathlib import Path
import random
from typing import Optional, Sequence

from src.ai.observation import ACTION_NVEC, decode_action, extract_observation
from src.sim.constants import SIM_DT
from src.sim.sim_types import SimInput
from src.sim.world_sim import WorldSim

BOT_NAME_POOL: tuple[str, ...] = (
    "RexBot",
    "SlimeAI",
    "VeloRunner",
    "NovaBot",
    "ByteHop",
    "CapyZero",
    "TerraBot",
    "KiraAI",
)

DIFFICULTY_PROFILES: dict[str, tuple[float, float]] = {
    # (reaction_delay_sec, action_noise_prob)
    "easy": (0.140, 0.12),
    "normal": (0.060, 0.04),
    "hard": (0.000, 0.00),
}


class RuleBasedPlatformerBot:
    """Fair rule-based fallback bot reading ONLY the 36-dim normalized observation vector."""

    def decide_action(self, obs: Sequence[float]) -> tuple[int, int, int, int]:
        # Self slice
        on_ground = obs[3] > 0.0
        is_big = obs[5] > 0.0
        skill_ready = obs[9] > 0.9

        # Terrain slice
        pit_dist = obs[11]
        wall_dist = obs[13]
        low_tunnel = obs[15] > 0.0
        blk_dx = obs[18]
        blk_dy = obs[19]
        blk_kind = obs[20]

        # Enemy / projectile / goal / opponent slice
        en_dx = obs[22]
        en_dy = obs[23]
        en_stomp = obs[24] > 0.0
        proj_dx = obs[26]
        goal_dx = obs[31]
        op_dx = obs[32]

        move_x = 2 if goal_dx >= -0.02 else 0
        vert = 0
        sword = 0
        skill = 1 if skill_ready else 0

        # Duck through 1-tile tunnels when small; jump over when big!
        if low_tunnel:
            if not is_big:
                vert = 2
            elif on_ground:
                vert = 1

        # Jump pits & walls ahead
        if (-0.85 <= pit_dist <= -0.25) and on_ground:
            vert = 1
        elif (-0.85 <= wall_dist <= -0.35) and on_ground:
            vert = 1

        # Jump to bump ? block overhead
        if blk_kind > 0.5 and abs(blk_dx) < 0.08 and -0.55 <= blk_dy <= -0.15 and on_ground:
            vert = 1

        # Handle approaching enemy or projectile
        if 0.0 < en_dx < 0.22 and abs(en_dy) < 0.35:
            if en_stomp and on_ground:
                vert = 1
            else:
                sword = 1
        if 0.0 < proj_dx < 0.24 and on_ground:
            vert = 1

        # Combat against nearby PvP opponent or Boss
        if 0.0 < op_dx < 0.20:
            sword = 1

        return (move_x, vert, sword, skill)


class BotAgent:
    """Unified Bot runner: ONNX policy if loadable, else fair RuleBasedPlatformerBot fallback."""

    def __init__(
        self,
        difficulty: str = "normal",
        model_path: Optional[str | Path] = None,
        seed: int = 42,
    ) -> None:
        self.difficulty = difficulty if difficulty in DIFFICULTY_PROFILES else "normal"
        self.delay_sec, self.noise_prob = DIFFICULTY_PROFILES[self.difficulty]
        self._rng = random.Random(seed)
        self._fallback = RuleBasedPlatformerBot()
        self._ort_session = None
        self._input_name = ""
        self.using_onnx = False
        self._prev_jump_held = False
        self._delay_queue: deque[tuple[int, int, int, int]] = deque()
        self._delay_ticks = max(0, int(round(self.delay_sec / SIM_DT)))

        candidate = Path(model_path) if model_path else Path("assets") / "models" / f"bot_{self.difficulty}.onnx"
        self._try_load_onnx(candidate)

    def _try_load_onnx(self, path: Path) -> None:
        if not path.exists():
            return
        try:
            import onnxruntime as ort
            sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
            self._ort_session = sess
            self._input_name = sess.get_inputs()[0].name
            self.using_onnx = True
        except Exception:
            self._ort_session = None
            self.using_onnx = False

    def decide_from_obs(self, obs: Sequence[float]) -> tuple[int, int, int, int]:
        if self.using_onnx and self._ort_session is not None:
            try:
                import numpy as np
                arr = np.asarray([obs], dtype=np.float32)
                outs = self._ort_session.run(None, {self._input_name: arr})
                raw = outs[0][0]
                # Support either discrete head indices (len=4) or concatenated logits (sum=10)
                if len(raw) == 4:
                    act = tuple(max(0, min(ACTION_NVEC[i] - 1, int(round(float(raw[i]))))) for i in range(4))
                else:
                    idx = 0
                    chosen = []
                    for n in ACTION_NVEC:
                        seg = raw[idx : idx + n]
                        idx += n
                        chosen.append(int(np.argmax(seg)))
                    act = tuple(chosen)
            except Exception:
                act = self._fallback.decide_action(obs)
        else:
            act = self._fallback.decide_action(obs)

        # Reaction delay queue (differentiates easy / normal / hard)
        if self._delay_ticks > 0:
            self._delay_queue.append(act)
            if len(self._delay_queue) <= self._delay_ticks:
                act = (1, 0, 0, 0)
            else:
                act = self._delay_queue.popleft()

        # Action noise (differentiates easy / normal / hard)
        if self.noise_prob > 0.0 and self._rng.random() < self.noise_prob:
            noisy = list(act)
            slot = self._rng.randrange(2)  # slightly perturb movement or jump/duck
            noisy[slot] = self._rng.randrange(ACTION_NVEC[slot])
            act = (noisy[0], noisy[1], noisy[2], noisy[3])

        return act

    def act(self, sim: WorldSim, player_id: str, dt: float = SIM_DT) -> SimInput:
        obs = extract_observation(sim, player_id)
        raw_act = self.decide_from_obs(obs)
        sinp = decode_action(raw_act, prev_jump_held=self._prev_jump_held)
        self._prev_jump_held = sinp.jump_held
        return sinp


_shared_bots: dict[str, BotAgent] = {}


def get_shared_fallback_input(sim: WorldSim, player_id: str, difficulty: str = "normal") -> SimInput:
    """Shared lightweight bot input helper called by offline SingleLaneVersusSession."""
    key = f"{player_id}:{difficulty}"
    bot = _shared_bots.get(key)
    if bot is None:
        bot = BotAgent(difficulty=difficulty, seed=hash(key) & 0xFFFF)
        _shared_bots[key] = bot
    return bot.act(sim, player_id)
