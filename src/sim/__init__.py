"""
Pure-Python deterministic 60Hz headless simulation core for DinoRacer Platformer.
Zero Pygame, DOM, audio, or heavy ML dependencies.
Shared across Client, Authoritative Server, and Gymnasium AI Training.
"""
from src.sim.constants import (
    BASE_DUCK_H,
    BASE_HITBOX_W,
    BASE_STAND_H,
    BIG_SCALE,
    COIN_MAGNET_PASSIVE_RADIUS,
    COIN_PICKUP_MARGIN,
    SIM_DT,
    SIM_HZ,
    TILE_SIZE,
    TileId,
    compute_hitbox_size,
)
from src.sim.sim_types import (
    AABB,
    SimBlock,
    SimBoss,
    SimCrumblingPlatform,
    SimEnemy,
    SimEvent,
    SimInput,
    SimItem,
    SimMovingPlatform,
    SimPlayer,
    SimProjectile,
    SimStarCoin,
)
from src.sim.world_sim import SimTileMap, WorldSim

__all__ = [
    "AABB",
    "BASE_DUCK_H",
    "BASE_HITBOX_W",
    "BASE_STAND_H",
    "BIG_SCALE",
    "COIN_MAGNET_PASSIVE_RADIUS",
    "COIN_PICKUP_MARGIN",
    "SIM_DT",
    "SIM_HZ",
    "TILE_SIZE",
    "TileId",
    "compute_hitbox_size",
    "SimBlock",
    "SimBoss",
    "SimCrumblingPlatform",
    "SimEnemy",
    "SimEvent",
    "SimInput",
    "SimItem",
    "SimMovingPlatform",
    "SimPlayer",
    "SimProjectile",
    "SimStarCoin",
    "SimTileMap",
    "WorldSim",
]
