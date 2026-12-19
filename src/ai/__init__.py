"""
DinoRacer AI Package (Fair 36-dim Observation + Gymnasium Env + ONNX/Fallback BotAgent).
Zero heavy top-level imports so desktop/web runtime stays light.
"""
from src.ai.bot_agent import BOT_NAME_POOL, BotAgent, RuleBasedPlatformerBot
from src.ai.observation import ACTION_NVEC, OBS_DIM, decode_action, extract_observation
from src.ai.platformer_env import DinoPlatformerEnv, RewardConfig

__all__ = [
    "ACTION_NVEC",
    "BOT_NAME_POOL",
    "BotAgent",
    "DinoPlatformerEnv",
    "OBS_DIM",
    "RewardConfig",
    "RuleBasedPlatformerBot",
    "decode_action",
    "extract_observation",
]
