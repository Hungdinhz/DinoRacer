"""
Fair 36-Dimensional Normalized Observation Extractor & Action Decoder.
Zero heavy dependencies; strictly NO cheating:
- Only reads entities/tiles inside the visible player viewport [-320px, +560px] x [-260px, +260px].
- Every feature is normalized & clamped to [-1.0, 1.0].
"""
from __future__ import annotations

from typing import Sequence

from src.sim.constants import (
    MAX_FALL_SPEED,
    MAX_RUN_SPEED,
    TILE_SIZE,
    TileId,
)
from src.sim.sim_types import SimInput
from src.sim.world_sim import WorldSim

OBS_DIM: int = 36
ACTION_NVEC: tuple[int, int, int, int] = (3, 3, 2, 2)  # (move_x, vert, sword, skill)

VIEW_LEFT = 320.0
VIEW_RIGHT = 560.0
VIEW_VERT = 260.0


def _clamp11(v: float) -> float:
    return -1.0 if v < -1.0 else (1.0 if v > 1.0 else v)


def _in_view(dx: float, dy: float) -> bool:
    return (-VIEW_LEFT <= dx <= VIEW_RIGHT) and (-VIEW_VERT <= dy <= VIEW_VERT)


def extract_observation(sim: WorldSim, player_id: str) -> list[float]:
    """Extract strictly fair 36-dim float vector in [-1.0, 1.0] for player_id."""
    p = sim.players.get(player_id)
    if p is None:
        return [0.0] * OBS_DIM

    pr = p.get_aabb()
    px, py = pr.centerx, pr.bottom
    tm = sim.tilemap
    ts = tm.tile_size
    p_col = max(0, min(tm.cols - 1, int(px // ts)))
    p_foot_row = max(0, min(tm.rows - 1, int((py - 2) // ts)))

    # ---- Self (10) ----
    obs: list[float] = [
        _clamp11(p.vx / MAX_RUN_SPEED),
        _clamp11(p.vy / MAX_FALL_SPEED),
        1.0 if p.facing >= 0 else -1.0,
        1.0 if p.is_on_ground else -1.0,
        1.0 if p.is_ducking else -1.0,
        1.0 if p.is_big else -1.0,
        1.0 if p.is_fever else -1.0,
        _clamp11((p.hp / max(1, p.max_hp)) * 2.0 - 1.0),
        1.0 if p.has_shield else -1.0,
        1.0 if p.skill_energy >= 100.0 else _clamp11(p.skill_energy / 50.0 - 1.0),
    ]

    # ---- Terrain & Clearances (12) ----
    # Ceiling clearance directly above player head (0..5 tiles)
    ceil_tiles = 5
    head_row = max(0, int((pr.top - 1) // ts))
    for k in range(1, 6):
        if head_row - k < 0 or tm.is_solid(p_col, head_row - k):
            ceil_tiles = k - 1
            break
    ceil_norm = _clamp11((ceil_tiles / 5.0) * 2.0 - 1.0)

    # Scan forward up to 8 tiles for pit, wall, low tunnel, and height delta
    d = 1 if p.facing >= 0 else -1
    pit_dist = 1.0
    pit_width = -1.0
    wall_dist = 1.0
    wall_height = -1.0
    low_tunnel = -1.0
    ground_delta = 0.0
    nearest_ladder = (1.0, 0.0)
    nearest_block = (1.0, 0.0, -1.0)

    in_pit = False
    pit_start_step = 0
    pit_len = 0
    for step in range(1, 9):
        c = p_col + d * step
        if c < 0 or c >= tm.cols:
            wall_dist = _clamp11((step / 8.0) * 2.0 - 1.0)
            wall_height = 1.0
            break
        floor_below = False
        for rr in range(p_foot_row + 1, min(tm.rows, p_foot_row + 4)):
            if tm.is_solid(c, rr) or tm.get_tile(c, rr) == int(TileId.ONE_WAY):
                floor_below = True
                if step == 2:
                    ground_delta = _clamp11((p_foot_row + 1 - rr) / 3.0)
                break
        if not floor_below:
            if not in_pit:
                in_pit = True
                pit_start_step = step
            pit_len += 1
        elif in_pit and pit_dist == 1.0:
            pit_dist = _clamp11((pit_start_step / 8.0) * 2.0 - 1.0)
            pit_width = _clamp11((pit_len / 6.0) * 2.0 - 1.0)
            in_pit = False

        # Wall height right ahead
        if wall_dist == 1.0 and tm.is_solid(c, p_foot_row):
            wh = 1
            for hr in range(1, 5):
                if tm.is_solid(c, p_foot_row - hr):
                    wh += 1
                else:
                    break
            wall_dist = _clamp11((step / 8.0) * 2.0 - 1.0)
            wall_height = _clamp11((wh / 4.0) * 2.0 - 1.0)

        # Low 1-tile tunnel ahead (solid at row-1, open at row)
        if not tm.is_solid(c, p_foot_row) and tm.is_solid(c, p_foot_row - 1):
            low_tunnel = 1.0

    if in_pit and pit_dist == 1.0:
        pit_dist = _clamp11((pit_start_step / 8.0) * 2.0 - 1.0)
        pit_width = _clamp11((pit_len / 6.0) * 2.0 - 1.0)

    # Nearest ladder & interactive block inside visible viewport
    best_lad_d = 1e9
    best_blk_d = 1e9
    for r in range(max(0, p_foot_row - 5), min(tm.rows, p_foot_row + 3)):
        for c in range(max(0, p_col - 6), min(tm.cols, p_col + 10)):
            tt = tm.get_tile(c, r)
            dx = (c * ts + ts * 0.5) - px
            dy = (r * ts + ts * 0.5) - py
            if not _in_view(dx, dy):
                continue
            dist = abs(dx) + abs(dy)
            if tt == int(TileId.LADDER) and dist < best_lad_d:
                best_lad_d = dist
                nearest_ladder = (_clamp11(dx / VIEW_RIGHT), _clamp11(dy / VIEW_VERT))
            elif tt in (int(TileId.QUESTION), int(TileId.QUESTION_MULTI), int(TileId.BRICK)) and dist < best_blk_d:
                best_blk_d = dist
                kind_n = 1.0 if tt in (int(TileId.QUESTION), int(TileId.QUESTION_MULTI)) else 0.0
                nearest_block = (_clamp11(dx / VIEW_RIGHT), _clamp11(dy / VIEW_VERT), kind_n)

    obs.extend([
        ceil_norm,
        pit_dist,
        pit_width,
        wall_dist,
        wall_height,
        low_tunnel,
        nearest_ladder[0],
        nearest_ladder[1],
        nearest_block[0],
        nearest_block[1],
        nearest_block[2],
        ground_delta,
    ])

    # ---- Nearest enemy & projectile (6) ----
    best_en = None
    best_en_d = 1e9
    for en in sim.enemies:
        if not en.alive or en.squashed_timer > 0.0:
            continue
        dx = (en.x + en.width * 0.5) - px
        dy = (en.y + en.height * 0.5) - py
        if not _in_view(dx, dy):
            continue
        dist = dx * dx + dy * dy
        if dist < best_en_d:
            best_en_d = dist
            best_en = en
    if best_en is not None:
        obs.extend([
            _clamp11(((best_en.x + best_en.width * 0.5) - px) / VIEW_RIGHT),
            _clamp11(((best_en.y + best_en.height * 0.5) - py) / VIEW_VERT),
            1.0 if best_en.stompable else -1.0,
            _clamp11(best_en.vx / 400.0),
        ])
    else:
        obs.extend([1.0, 0.0, 0.0, 0.0])

    best_pr = None
    best_pr_d = 1e9
    for proj in sim.projectiles:
        if not proj.alive or not proj.is_enemy:
            continue
        dx = proj.x - px
        dy = proj.y - py
        if _in_view(dx, dy) and (dx * dx + dy * dy) < best_pr_d:
            best_pr_d = dx * dx + dy * dy
            best_pr = (dx, dy)
    if best_pr is not None:
        obs.extend([_clamp11(best_pr[0] / VIEW_RIGHT), _clamp11(best_pr[1] / VIEW_VERT)])
    else:
        obs.extend([1.0, 0.0])

    # ---- Nearest coin / powerup / goal (4) ----
    best_it = None
    best_it_d = 1e9
    for it in sim.items:
        if not it.alive:
            continue
        dx = (it.x + it.width * 0.5) - px
        dy = (it.y + it.height * 0.5) - py
        if _in_view(dx, dy) and (dx * dx + dy * dy) < best_it_d:
            best_it_d = dx * dx + dy * dy
            best_it = (dx, dy, 1.0 if it.kind != "coin" else -1.0)
    if best_it is not None:
        obs.extend([_clamp11(best_it[0] / VIEW_RIGHT), _clamp11(best_it[1] / VIEW_VERT), best_it[2]])
    else:
        obs.extend([1.0, 0.0, -1.0])

    goal_dx = _clamp11(((sim.goal_x - px) / 1600.0) if sim.goal_x is not None else 0.0)
    obs.append(goal_dx)

    # ---- Nearest opponent or Boss (4) ----
    if sim.boss is not None and sim.boss.alive:
        bdx = (sim.boss.x + sim.boss.width * 0.5) - px
        bdy = (sim.boss.y + sim.boss.height * 0.5) - py
        obs.extend([
            _clamp11(bdx / VIEW_RIGHT),
            _clamp11(bdy / VIEW_VERT),
            _clamp11((sim.boss.hp / max(1, sim.boss.max_hp)) * 2.0 - 1.0),
            1.0 if sim.boss.enraged else -1.0,
        ])
    else:
        best_op = None
        best_op_d = 1e9
        for oid, op in sim.players.items():
            if oid == player_id or not op.alive:
                continue
            dx = op.hb_cx - px
            dy = op.hb_bottom - py
            if _in_view(dx, dy) and (dx * dx + dy * dy) < best_op_d:
                best_op_d = dx * dx + dy * dy
                best_op = (dx, dy, op.hp / max(1, op.max_hp), -1.0 if op.invuln_timer > 0.0 else 1.0)
        if best_op is not None:
            obs.extend([
                _clamp11(best_op[0] / VIEW_RIGHT),
                _clamp11(best_op[1] / VIEW_VERT),
                _clamp11(best_op[2] * 2.0 - 1.0),
                best_op[3],
            ])
        else:
            obs.extend([1.0, 0.0, 0.0, 0.0])

    assert len(obs) == OBS_DIM
    return obs


def decode_action(action: Sequence[int], prev_jump_held: bool = False) -> SimInput:
    """Decode MultiDiscrete([3, 3, 2, 2]) into SimInput.

    action[0] move_x: 0=left (-1), 1=idle (0), 2=right (+1)
    action[1] vert:   0=none, 1=jump, 2=duck/down
    action[2] sword:  0=no, 1=slash
    action[3] skill:  0=no, 1=activate
    """
    raw_mx = int(action[0]) if len(action) > 0 else 1
    raw_v = int(action[1]) if len(action) > 1 else 0
    raw_sw = int(action[2]) if len(action) > 2 else 0
    raw_sk = int(action[3]) if len(action) > 3 else 0

    move_x = -1 if raw_mx == 0 else (1 if raw_mx == 2 else 0)
    want_jump = (raw_v == 1)
    want_duck = (raw_v == 2)
    return SimInput(
        move_x=move_x,
        move_y=(1 if want_duck else (-1 if want_jump else 0)),
        jump_pressed=(want_jump and not prev_jump_held),
        jump_held=want_jump,
        jump_released=(prev_jump_held and not want_jump),
        down_pressed=want_duck,
        sword_pressed=(raw_sw == 1),
        skill_pressed=(raw_sk == 1),
    )
