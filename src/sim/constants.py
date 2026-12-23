"""
Shared deterministic simulation constants (single source of truth for
headless WorldSim, Pygame Dino client, Authoritative Server, and AI Env).
"""
from __future__ import annotations

from enum import IntEnum

# Fixed-timestep simulation rate (60Hz)
SIM_HZ: int = 60
SIM_DT: float = 1.0 / SIM_HZ

# World tile size (px)
TILE_SIZE: int = 48

# Base sprite dimensions (used for anchoring bottom-center of hitboxes)
BASE_SPRITE_W: int = 80
BASE_SPRITE_H: int = 80

# Exact Mario-style platformer hitboxes (bottom-center anchored)
BASE_HITBOX_W: int = 36
BASE_STAND_H: int = 58
BASE_DUCK_H: int = 34
BIG_SCALE: float = 2.0

# Coin ergonomics (generous pickup + passive micro-magnet)
COIN_MAGNET_PASSIVE_RADIUS: float = 54.0
COIN_MAGNET_PULL_SPEED: float = 260.0
COIN_PICKUP_MARGIN: int = 6

# Physics (world-space px/s) — mirrors config/settings.py
MAX_RUN_SPEED: float = 370.0
SPRINT_SPEED: float = 465.0
SPRINT_CHARGE_SEC: float = 0.65
GROUND_ACCEL: float = 2600.0
GROUND_DECEL: float = 3000.0
SKID_DECEL: float = 4800.0
AIR_ACCEL: float = 1950.0
AIR_DRAG: float = 420.0
ICE_FRICTION_MULT: float = 0.24

GRAVITY: float = 2150.0
JUMP_HOLD_GRAVITY: float = 1280.0
APEX_GRAVITY_MULT: float = 0.68
APEX_VY_THRESHOLD: float = 95.0
MAX_FALL_SPEED: float = 920.0
JUMP_SPEED: float = -730.0
JUMP_CUT_SPEED: float = -290.0
DOUBLE_JUMP_SPEED: float = -660.0
HEAD_BUMP_BOUNCE_VY: float = 60.0
CORNER_NUDGE_PX: int = 12

COYOTE_TIME_SEC: float = 0.12
JUMP_BUFFER_SEC: float = 0.14

WALL_SLIDE_MAX_VY: float = 165.0
WALL_JUMP_VX: float = 400.0
WALL_JUMP_VY: float = -690.0
WALL_JUMP_LOCK_SEC: float = 0.13

CLIMB_SPEED: float = 235.0
DROP_THROUGH_SEC: float = 0.22
GROUND_POUND_PAUSE: float = 0.08
GROUND_POUND_VY: float = 980.0
STOMP_BOUNCE_VY: float = -510.0
STOMP_HIGH_VY: float = -720.0
SLIDE_SPEED: float = 420.0
SLIDE_DURATION: float = 0.34
FLIGHT_SPEED: float = 360.0

# Scale transition unstick radius (px)
UNSTICK_MAX_RADIUS: int = 96

# PvP 1-lane interaction constants
PVP_HIT_INVULN_SEC: float = 1.4
PVP_COIN_STEAL: int = 5
PVP_KNOCKBACK_VX: float = 320.0
PVP_KNOCKBACK_VY: float = -340.0
PVP_FINISH_GRACE_SEC: float = 5.0
PVP_FLAGPOLE_BONUS: int = 150

# Anti-cheat velocity ceiling (px/s)
MAX_ALLOWED_SPEED_X: float = 920.0
MAX_ALLOWED_SPEED_Y: float = 1350.0

# FEVER & Skill thresholds synced with Gameplay v3.0
SIM_FEVER_MAX: float = 500.0
SIM_SKILL_COST_BY_SKIN: dict[str, float] = {
    "dino": 210.0,
    "ninja_cat": 220.0,
    "dino2": 235.0,
    "dino3": 245.0,
    "cyber_bot": 255.0,
    "astro_capy": 260.0,
    "ghost_knight": 265.0,
    "thunder_wolf": 270.0,
    "slime_king": 285.0,
    "cosmic_rex": 300.0,
}


class TileId(IntEnum):
    EMPTY = 0
    SOLID = 1
    ONE_WAY = 2
    ICE = 3
    CONVEYOR_R = 4
    CONVEYOR_L = 5
    LADDER = 6
    BRICK = 7
    QUESTION = 8
    QUESTION_MULTI = 9
    USED_BLOCK = 10
    SPIKES = 11
    LAVA = 12


SOLID_TILE_IDS: frozenset[int] = frozenset({
    int(TileId.SOLID),
    int(TileId.ICE),
    int(TileId.CONVEYOR_R),
    int(TileId.CONVEYOR_L),
    int(TileId.BRICK),
    int(TileId.QUESTION),
    int(TileId.QUESTION_MULTI),
    int(TileId.USED_BLOCK),
})

DAMAGING_TILE_IDS: frozenset[int] = frozenset({
    int(TileId.SPIKES),
    int(TileId.LAVA),
})


def compute_hitbox_size(is_big: bool, is_ducking: bool) -> tuple[int, int]:
    """Return exact (width, height) hitbox for (size x posture).

    Small stand: 36 x 58   Small duck: 36 x 34  (fits 48px tunnel)
    Big stand:   72 x 116  Big duck:   72 x 68  (blocked by 48px tunnel!)
    """
    scale = BIG_SCALE if is_big else 1.0
    w = int(round(BASE_HITBOX_W * scale))
    h = int(round((BASE_DUCK_H if is_ducking else BASE_STAND_H) * scale))
    return w, h
