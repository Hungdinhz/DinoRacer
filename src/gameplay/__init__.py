"""
DinoRacer Gameplay Package.

Contains game modes, deterministic track generation, split-screen lane engine,
and achievement tracking.
"""
from __future__ import annotations

from src.gameplay.achievements import (
    ACHIEVEMENTS,
    Achievements,
    check_achievements,
    get_achievements,
    reset_achievements_cache,
)
from src.gameplay.lane import GROUND_Y_LANE, LANE_HEIGHT, LOGIC_Y, LaneGame
from src.gameplay.platformer_session import (
    PlatformerSession,
    SoloPlatformerSession,
    run_platformer_classic,
    run_platformer_endless,
    run_platformer_time_attack,
)
from src.gameplay.solo_session import (
    SoloGameSession,
    run_classic,
    run_endless,
    run_time_attack,
)
from src.gameplay.track import (
    ItemBlueprint,
    ObstacleBlueprint,
    SharedTrack,
    instantiate_items,
    instantiate_obstacle,
)
from src.gameplay.versus_mode import run_pve_mode, run_pvp_mode

__all__ = [
    "ACHIEVEMENTS",
    "Achievements",
    "GROUND_Y_LANE",
    "ItemBlueprint",
    "LANE_HEIGHT",
    "LOGIC_Y",
    "LaneGame",
    "ObstacleBlueprint",
    "SharedTrack",
    "SoloGameSession",
    "check_achievements",
    "get_achievements",
    "instantiate_items",
    "instantiate_obstacle",
    "reset_achievements_cache",
    "run_classic",
    "run_endless",
    "run_pve_mode",
    "run_pvp_mode",
    "run_time_attack",
]
