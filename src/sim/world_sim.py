"""
WorldSim - Deterministic 60Hz Headless Multi-Actor Platformer Simulation.
Zero Pygame/render/audio dependencies; uses seeded random.Random exclusively.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from typing import Any, Optional

from src.sim.constants import (
    AIR_ACCEL,
    AIR_DRAG,
    APEX_GRAVITY_MULT,
    APEX_VY_THRESHOLD,
    CLIMB_SPEED,
    COIN_MAGNET_PASSIVE_RADIUS,
    COIN_MAGNET_PULL_SPEED,
    COIN_PICKUP_MARGIN,
    CORNER_NUDGE_PX,
    COYOTE_TIME_SEC,
    DAMAGING_TILE_IDS,
    DROP_THROUGH_SEC,
    FLIGHT_SPEED,
    GRAVITY,
    GROUND_ACCEL,
    GROUND_DECEL,
    GROUND_POUND_PAUSE,
    GROUND_POUND_VY,
    HEAD_BUMP_BOUNCE_VY,
    ICE_FRICTION_MULT,
    JUMP_BUFFER_SEC,
    JUMP_CUT_SPEED,
    JUMP_HOLD_GRAVITY,
    JUMP_SPEED,
    MAX_ALLOWED_SPEED_X,
    MAX_ALLOWED_SPEED_Y,
    MAX_FALL_SPEED,
    MAX_RUN_SPEED,
    PVP_COIN_STEAL,
    PVP_FINISH_GRACE_SEC,
    PVP_FLAGPOLE_BONUS,
    PVP_HIT_INVULN_SEC,
    PVP_KNOCKBACK_VX,
    PVP_KNOCKBACK_VY,
    SIM_DT,
    SKID_DECEL,
    SLIDE_DURATION,
    SLIDE_SPEED,
    SOLID_TILE_IDS,
    SPRINT_CHARGE_SEC,
    SPRINT_SPEED,
    STOMP_BOUNCE_VY,
    STOMP_HIGH_VY,
    TILE_SIZE,
    UNSTICK_MAX_RADIUS,
    WALL_JUMP_LOCK_SEC,
    WALL_JUMP_VX,
    WALL_JUMP_VY,
    WALL_SLIDE_MAX_VY,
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


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


class SimTileMap:
    """Pure-Python tile grid mirroring src/entities/level_tiles.TileMap."""

    def __init__(self, cols: int, rows: int, tile_size: int = TILE_SIZE) -> None:
        self.cols = int(cols)
        self.rows = int(rows)
        self.tile_size = int(tile_size)
        self.grid: list[list[int]] = [[int(TileId.EMPTY)] * self.cols for _ in range(self.rows)]
        self.blocks: dict[tuple[int, int], SimBlock] = {}
        self.changed_blocks: list[tuple[int, int, int]] = []  # delta queue (col, row, new_tile)

    @property
    def pixel_width(self) -> int:
        return self.cols * self.tile_size

    @property
    def pixel_height(self) -> int:
        return self.rows * self.tile_size

    def in_bounds(self, col: int, row: int) -> bool:
        return 0 <= col < self.cols and 0 <= row < self.rows

    def get_tile(self, col: int, row: int) -> int:
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return self.grid[row][col]
        return int(TileId.EMPTY)

    def set_tile(self, col: int, row: int, tile_type: int, reward: str = "coin", hits: int = 1) -> None:
        if not self.in_bounds(col, row):
            return
        tv = int(tile_type)
        self.grid[row][col] = tv
        if tv in (int(TileId.BRICK), int(TileId.QUESTION), int(TileId.QUESTION_MULTI)):
            h = 5 if tv == int(TileId.QUESTION_MULTI) else max(1, int(hits))
            self.blocks[(col, row)] = SimBlock(col, row, tv, reward=reward, hits_left=h)
        else:
            self.blocks.pop((col, row), None)

    def is_solid(self, col: int, row: int) -> bool:
        return self.get_tile(col, row) in SOLID_TILE_IDS

    def query_solid_tiles(self, rect: AABB) -> list[tuple[int, int, int, AABB]]:
        ts = self.tile_size
        # Use floor/ceil-minus-epsilon so exact edge contact (right == trect.left) does NOT collide!
        c0 = max(0, int(math.floor(rect.left / ts)))
        c1 = min(self.cols - 1, int(math.floor((rect.right - 0.001) / ts)))
        r0 = max(0, int(math.floor(rect.top / ts)))
        r1 = min(self.rows - 1, int(math.floor((rect.bottom - 0.001) / ts)))
        out: list[tuple[int, int, int, AABB]] = []
        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            for c in range(c0, c1 + 1):
                tt = row_data[c]
                if tt in SOLID_TILE_IDS:
                    out.append((c, r, tt, AABB(c * ts, r * ts, ts, ts)))
        return out

    def query_oneway_tiles(self, rect: AABB) -> list[tuple[int, int, AABB]]:
        ts = self.tile_size
        c0 = max(0, int(math.floor(rect.left / ts)))
        c1 = min(self.cols - 1, int(math.floor((rect.right - 0.001) / ts)))
        r0 = max(0, int(math.floor(rect.top / ts)))
        r1 = min(self.rows - 1, int(math.floor((rect.bottom - 0.001) / ts)))
        out: list[tuple[int, int, AABB]] = []
        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            for c in range(c0, c1 + 1):
                tt = row_data[c]
                if tt == int(TileId.ONE_WAY):
                    out.append((c, r, AABB(c * ts, r * ts, ts, 16)))
                elif tt == int(TileId.LADDER) and self.get_tile(c, r - 1) != int(TileId.LADDER):
                    out.append((c, r, AABB(c * ts, r * ts, ts, 12)))
        return out

    def is_overlapping_ladder(self, rect: AABB) -> tuple[bool, float]:
        ts = self.tile_size
        c0 = max(0, int(math.floor(rect.left / ts)))
        c1 = min(self.cols - 1, int(math.floor((rect.right - 0.001) / ts)))
        r0 = max(0, int(math.floor(rect.top / ts)))
        r1 = min(self.rows - 1, int(math.floor((rect.bottom - 0.001) / ts)))
        best_cx = 0.0
        best_dist = 1e9
        found = False
        rcx = rect.centerx
        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            for c in range(c0, c1 + 1):
                if row_data[c] == int(TileId.LADDER):
                    cx = c * ts + ts * 0.5
                    dist = abs(cx - rcx)
                    if dist < best_dist:
                        best_dist = dist
                        best_cx = cx
                        found = True
        return found, best_cx

    def query_damaging_tiles(self, rect: AABB) -> list[tuple[int, int, int, AABB]]:
        ts = self.tile_size
        c0 = max(0, int(math.floor(rect.left / ts)))
        c1 = min(self.cols - 1, int(math.floor((rect.right - 0.001) / ts)))
        r0 = max(0, int(math.floor(rect.top / ts)))
        r1 = min(self.rows - 1, int(math.floor((rect.bottom - 0.001) / ts)))
        out: list[tuple[int, int, int, AABB]] = []
        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            for c in range(c0, c1 + 1):
                tt = row_data[c]
                if tt == int(TileId.SPIKES):
                    sr = AABB(c * ts + 6, r * ts + ts // 2, ts - 12, ts // 2)
                    if rect.colliderect(sr):
                        out.append((c, r, tt, sr))
                elif tt == int(TileId.LAVA):
                    lr = AABB(c * ts + 2, r * ts + 10, ts - 4, ts - 10)
                    if rect.colliderect(lr):
                        out.append((c, r, tt, lr))
        return out

    def bump_block(self, col: int, row: int, is_big_or_fever: bool = False) -> tuple[Optional[str], bool]:
        """Bump a BRICK or QUESTION block from below.

        BRICK rule:
        - Small & non-FEVER: bounces/shakes only, does NOT break!
        - Big (colossal) OR FEVER: shatters into debris!
        QUESTION / QUESTION_MULTI rule:
        - Pops reward, bounces, converts to USED_BLOCK (gray) when exhausted.
        """
        blk = self.blocks.get((col, row))
        if blk is None:
            return None, False

        if blk.tile_type == int(TileId.BRICK):
            if is_big_or_fever:
                reward = "coin" if blk.reward == "coin_hidden" else None
                self.grid[row][col] = int(TileId.EMPTY)
                self.blocks.pop((col, row), None)
                self.changed_blocks.append((col, row, int(TileId.EMPTY)))
                return reward, True
            # Small bounce & shake — NEVER shatter!
            blk.bump_vel = -180.0
            blk.bump_offset = -3.0
            if blk.reward == "coin_hidden" and blk.hits_left > 0:
                blk.hits_left -= 1
                blk.reward = "none"
                return "coin", False
            return None, False

        if blk.tile_type in (int(TileId.QUESTION), int(TileId.QUESTION_MULTI)):
            if blk.hits_left <= 0:
                return None, False
            blk.hits_left -= 1
            blk.bump_vel = -210.0
            blk.bump_offset = -3.0
            reward = blk.reward
            if blk.hits_left <= 0:
                blk.tile_type = int(TileId.USED_BLOCK)
                self.grid[row][col] = int(TileId.USED_BLOCK)
                self.changed_blocks.append((col, row, int(TileId.USED_BLOCK)))
            return reward, False

        return None, False

    def smash_brick_at(self, col: int, row: int) -> bool:
        if self.get_tile(col, row) != int(TileId.BRICK):
            return False
        self.grid[row][col] = int(TileId.EMPTY)
        self.blocks.pop((col, row), None)
        self.changed_blocks.append((col, row, int(TileId.EMPTY)))
        return True

    def update(self, dt: float) -> None:
        for blk in self.blocks.values():
            if blk.bump_offset < 0.0 or blk.bump_vel != 0.0:
                blk.bump_vel += 950.0 * dt
                blk.bump_offset += blk.bump_vel * dt
                if blk.bump_offset >= 0.0:
                    blk.bump_offset = 0.0
                    blk.bump_vel = 0.0


def _generate_spiral_offsets(max_radius: int = UNSTICK_MAX_RADIUS, step: int = 4) -> list[tuple[int, int]]:
    offsets: list[tuple[int, int]] = [(0, 0)]
    for r in range(step, max_radius + 1, step):
        # Prioritize upward push first (most natural when standing on floor!)
        offsets.append((0, -r))
        offsets.append((-r, 0))
        offsets.append((r, 0))
        offsets.append((-r, -r))
        offsets.append((r, -r))
        offsets.append((0, r))
        offsets.append((-r, r))
        offsets.append((r, r))
    return offsets


_UNSTICK_OFFSETS: list[tuple[int, int]] = _generate_spiral_offsets()


class WorldSim:
    """Deterministic multi-actor 60Hz platformer world simulation."""

    def __init__(
        self,
        tilemap: SimTileMap,
        seed: int = 42,
        mode: str = "solo",  # solo | pve | pvp | boss_coop
        map_id: str = "valley",
        spawn_pos: tuple[float, float] = (120.0, 672.0),
        goal_x: Optional[float] = None,
        goal_ground_y: float = 672.0,
        max_time_sec: float = 180.0,
    ) -> None:
        self.tilemap = tilemap
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.mode = mode
        self.map_id = map_id
        self.spawn_cx = float(spawn_pos[0])
        self.spawn_bottom = float(spawn_pos[1])
        self.goal_x = goal_x
        self.goal_ground_y = float(goal_ground_y)
        self.max_time_sec = float(max_time_sec)

        self.tick: int = 0
        self.elapsed: float = 0.0
        self.match_over: bool = False
        self.winner_id: Optional[str] = None
        self.finish_grace_timer: float = -1.0
        self._next_id: int = 1

        self.players: dict[str, SimPlayer] = {}
        self.enemies: list[SimEnemy] = []
        self.items: list[SimItem] = []
        self.star_coins: list[SimStarCoin] = []
        self.moving_platforms: list[SimMovingPlatform] = []
        self.crumbling_platforms: list[SimCrumblingPlatform] = []
        self.projectiles: list[SimProjectile] = []
        self.checkpoints: list[tuple[float, float, bool]] = []  # (x, ground_y, activated)
        self.boss: Optional[SimBoss] = None

    def alloc_id(self) -> int:
        val = self._next_id
        self._next_id += 1
        return val

    def add_player(
        self,
        player_id: str,
        name: str = "Player",
        skin_id: str = "dino",
        is_bot: bool = False,
        bot_difficulty: str = "normal",
        spawn_offset_x: float = 0.0,
    ) -> SimPlayer:
        cx = self.spawn_cx + spawn_offset_x
        bot = self.spawn_bottom
        p = SimPlayer(
            player_id=player_id,
            name=name,
            skin_id=skin_id,
            is_bot=is_bot,
            bot_difficulty=bot_difficulty,
            hb_cx=cx,
            hb_bottom=bot,
            last_safe_cx=cx,
            last_safe_bottom=bot,
            checkpoint_cx=cx,
            checkpoint_bottom=bot,
            max_x_reached=cx,
        )
        self.players[player_id] = p
        return p

    def add_coin(self, x: float, y: float) -> SimItem:
        it = SimItem(
            item_id=self.alloc_id(),
            kind="coin",
            x=float(x),
            y=float(y),
            base_y=float(y),
            width=36,
            height=36,
            bob_phase=self.rng.uniform(0.0, math.tau),
        )
        self.items.append(it)
        return it

    def add_item(self, kind: str, x: float, y: float, pop_target_y: Optional[float] = None) -> SimItem:
        it = SimItem(
            item_id=self.alloc_id(),
            kind=kind,
            x=float(x),
            y=float(y),
            base_y=float(y),
            width=36,
            height=36,
            pop_target_y=pop_target_y,
            bob_phase=self.rng.uniform(0.0, math.tau),
        )
        self.items.append(it)
        return it

    def add_enemy(self, kind: str, x: float, y: float, speed: float = 95.0, facing: int = -1) -> SimEnemy:
        dims = {
            "walker": (42, 40, True, False),
            "shell": (42, 44, True, False),
            "flyer": (56, 38, True, True),
            "spiky": (42, 38, False, False),
            "shooter": (42, 46, True, False),
            "charger": (52, 40, True, False),
            "hopper": (44, 44, True, False),
            "shield_guard": (48, 48, True, False),
        }
        w, h, stomp, aerial = dims.get(kind, (42, 40, True, False))
        en = SimEnemy(
            enemy_id=self.alloc_id(),
            kind=kind,
            x=float(x),
            y=float(y),
            width=w,
            height=h,
            vx=speed * (-1 if facing < 0 else 1),
            speed=float(speed),
            facing=(-1 if facing < 0 else 1),
            stompable=stomp,
            is_aerial=aerial,
            base_y=float(y),
        )
        self.enemies.append(en)
        return en

    # ==================== SCALE TRANSITIONS & UNSTICK ====================

    def _is_aabb_valid(self, rect: AABB) -> bool:
        if rect.left < 2.0 or rect.right > self.tilemap.pixel_width - 2.0:
            return False
        if len(self.tilemap.query_solid_tiles(rect)) > 0:
            return False
        return True

    def unstick_player(self, p: SimPlayer, max_radius: int = UNSTICK_MAX_RADIUS) -> bool:
        """Guarantee player hitbox does not overlap any solid tile."""
        cur = p.get_aabb()
        if self._is_aabb_valid(cur):
            return True
        offsets = _UNSTICK_OFFSETS if max_radius == UNSTICK_MAX_RADIUS else _generate_spiral_offsets(max_radius)
        for dx, dy in offsets:
            cand = cur.move(dx, dy)
            if self._is_aabb_valid(cand):
                p.hb_cx = cand.centerx
                p.hb_bottom = cand.bottom
                return True
        return False

    def can_stand_up(self, p: SimPlayer) -> bool:
        """Check whether ceiling leaves room for standing height at CURRENT scale."""
        stand_rect = p.get_aabb(ducking=False)
        return len(self.tilemap.query_solid_tiles(stand_rect)) == 0

    def set_player_big(self, player_id: str, enabled: bool, duration: float = 0.0) -> bool:
        """Safely transition player between small (1.0x) and big (2.0x) scale.

        - Growing in a narrow space searches spiral push-out offsets; if blocked,
          defers via `p.pending_big = True` until space clears (never clips!).
        - Shrinking keeps bottom anchor and runs `unstick_player()`.
        """
        p = self.players.get(player_id)
        if p is None:
            return False

        if enabled:
            p.big_timer = duration
            if p.is_big:
                p.pending_big = False
                return True
            w, h = compute_hitbox_size(True, p.is_ducking or p.is_sliding)
            target = AABB(p.hb_cx - w * 0.5, p.hb_bottom - h, float(w), float(h))
            if self._is_aabb_valid(target):
                p.is_big = True
                p.pending_big = False
                return True
            # Try spiral push-out within UNSTICK_MAX_RADIUS
            for dx, dy in _UNSTICK_OFFSETS:
                if abs(dx) > UNSTICK_MAX_RADIUS or abs(dy) > UNSTICK_MAX_RADIUS:
                    continue
                cand = target.move(dx, dy)
                if self._is_aabb_valid(cand):
                    p.hb_cx = cand.centerx
                    p.hb_bottom = cand.bottom
                    p.is_big = True
                    p.pending_big = False
                    return True
            # Too cramped right now — defer safely until player leaves narrow space!
            p.pending_big = True
            return False

        # Shrinking back to 1.0x
        p.pending_big = False
        p.big_timer = 0.0
        p.is_big = False
        self.unstick_player(p)
        return True

    # ==================== CORE STEP ====================

    def step(self, inputs: Optional[dict[str, SimInput]] = None, dt: float = SIM_DT) -> list[SimEvent]:
        """Advance the entire multi-actor world by one fixed deterministic step."""
        events: list[SimEvent] = []
        if self.match_over:
            return events

        self.tick += 1
        self.elapsed += dt
        inps = inputs or {}

        self.tilemap.update(dt)
        self._update_platforms(dt)

        # Update each player (players pass through each other with zero physical collision!)
        for pid, p in self.players.items():
            if not p.alive:
                continue
            inp = inps.get(pid, SimInput())
            self._step_player(p, inp, dt, events)

        # Update items & micro-magnet pickup
        self._update_items(dt, events)

        # Update enemies & player-enemy combat
        self._update_enemies(dt, inps, events)

        # Update boss (if boss_coop or boss arena)
        if self.boss is not None and self.boss.alive:
            self._update_boss(dt, events)

        # Update projectiles (enemy & hero)
        self._update_projectiles(dt, events)

        # PvP direct combat (same-lane pass-through actors interact via rules!)
        if self.mode == "pvp":
            self._update_pvp_interactions(events)

        # Goal flagpole & win condition checks
        self._check_match_end(dt, events)

        return events

    def _update_platforms(self, dt: float) -> None:
        for mp in self.moving_platforms:
            px, py = mp.x, mp.y
            mp.phase += dt * mp.omega
            t = 0.5 - 0.5 * math.cos(mp.phase)
            mp.x = mp.start_x + (mp.end_x - mp.start_x) * t
            mp.y = mp.start_y + (mp.end_y - mp.start_y) * t
            mp.dx = mp.x - px
            mp.dy = mp.y - py

        for cp in self.crumbling_platforms:
            if cp.state == "shaking":
                cp.timer -= dt
                if cp.timer <= 0.0:
                    cp.state = "falling"
                    cp.vy = 40.0
                    cp.timer = 0.75
            elif cp.state == "falling":
                cp.vy += 1200.0 * dt
                cp.y += cp.vy * dt
                cp.timer -= dt
                if cp.timer <= 0.0:
                    cp.state = "respawning"
                    cp.timer = 3.2
            elif cp.state == "respawning":
                cp.timer -= dt
                if cp.timer <= 0.0:
                    cp.x = cp.origin_x
                    cp.y = cp.origin_y
                    cp.vy = 0.0
                    cp.state = "idle"

    def _step_player(self, p: SimPlayer, inp: SimInput, dt: float, events: list[SimEvent]) -> None:
        # Track acknowledged input sequence for client-side reconciliation
        if inp.seq > p.last_ack_seq:
            p.last_ack_seq = inp.seq

        # Cooldowns / buffs
        if p.invuln_timer > 0.0:
            p.invuln_timer = max(0.0, p.invuln_timer - dt)
        if p.slash_timer > 0.0:
            p.slash_timer = max(0.0, p.slash_timer - dt)
        if p.jump_buffer_timer > 0.0:
            p.jump_buffer_timer = max(0.0, p.jump_buffer_timer - dt)
        if p.wall_jump_lock > 0.0:
            p.wall_jump_lock = max(0.0, p.wall_jump_lock - dt)
        if p.drop_through_timer > 0.0:
            p.drop_through_timer = max(0.0, p.drop_through_timer - dt)
        if p.down_tap_timer > 0.0:
            p.down_tap_timer = max(0.0, p.down_tap_timer - dt)
        if p.ladder_exit_cd > 0.0:
            p.ladder_exit_cd = max(0.0, p.ladder_exit_cd - dt)
        if p.slide_timer > 0.0:
            p.slide_timer = max(0.0, p.slide_timer - dt)
            if p.slide_timer <= 0.0:
                p.is_sliding = False

        if p.big_timer > 0.0:
            p.big_timer = max(0.0, p.big_timer - dt)
            if p.big_timer <= 0.0 and p.is_big:
                self.set_player_big(p.player_id, False)
        if p.pending_big and not p.is_big:
            self.set_player_big(p.player_id, True, duration=p.big_timer)

        if p.fever_timer > 0.0:
            p.fever_timer = max(0.0, p.fever_timer - dt)
            p.fever_gauge = max(0.0, (p.fever_timer / 5.0) * 100.0)
            if p.fever_timer <= 0.0:
                p.is_fever = False
        if p.speed_timer > 0.0:
            p.speed_timer = max(0.0, p.speed_timer - dt)
        if p.magnet_timer > 0.0:
            p.magnet_timer = max(0.0, p.magnet_timer - dt)
        if p.x2_timer > 0.0:
            p.x2_timer = max(0.0, p.x2_timer - dt)
        if p.skill_active_timer > 0.0:
            p.skill_active_timer = max(0.0, p.skill_active_timer - dt)
        else:
            p.skill_energy = min(100.0, p.skill_energy + 5.0 * dt)

        if p.finished:
            p.vx = 0.0
            p.vy = 0.0
            return

        # Clamp input domains strictly (anti-cheat safe!)
        mx = -1 if inp.move_x < 0 else (1 if inp.move_x > 0 else 0)
        my = -1 if inp.move_y < 0 else (1 if inp.move_y > 0 else 0)

        # Sword slash trigger
        if inp.sword_pressed and p.sword_charges > 0 and p.slash_timer <= 0.0:
            p.sword_charges -= 1
            p.slash_timer = 0.28
            events.append(SimEvent(self.tick, "sword_slash", p.player_id, p.hb_cx, p.hb_bottom - 30))
            self._resolve_sword_slash(p, events)

        # Active skill trigger (grants short FEVER/big/burst)
        if inp.skill_pressed and p.skill_energy >= 100.0 and p.skill_active_timer <= 0.0:
            p.skill_energy = 0.0
            p.skill_active_timer = 3.2
            p.is_fever = True
            p.fever_timer = max(p.fever_timer, 3.2)
            events.append(SimEvent(self.tick, "skill_activate", p.player_id, p.hb_cx, p.hb_bottom - 30))

        if inp.jump_pressed:
            p.jump_buffer_timer = JUMP_BUFFER_SEC

        # Double-tap down drops through one-way platforms
        if inp.down_pressed and p.is_on_ground and not p.is_climbing:
            if p.down_tap_timer > 0.0:
                p.drop_through_timer = DROP_THROUGH_SEC
                p.down_tap_timer = 0.0
            else:
                p.down_tap_timer = 0.26

        # Ladder grab
        cur_rect = p.get_aabb()
        on_ladder, ladder_cx = self.tilemap.is_overlapping_ladder(cur_rect)
        if not p.is_climbing and on_ladder and p.ladder_exit_cd <= 0.0:
            if my < 0 or (my > 0 and not p.is_on_ground):
                p.is_climbing = True
                p.is_ground_pounding = False
                p.is_wall_sliding = False
                p.is_ducking = False
                p.is_sliding = False
                p.vx = 0.0
                p.vy = 0.0
                p.air_jumps_used = 0
                p.hb_cx = ladder_cx
            elif my > 0 and p.is_on_ground:
                has_below, below_cx = self.tilemap.is_overlapping_ladder(cur_rect.move(0, 14))
                if has_below:
                    p.is_climbing = True
                    p.is_on_ground = False
                    p.drop_through_timer = DROP_THROUGH_SEC
                    p.vx = 0.0
                    p.vy = CLIMB_SPEED * 0.6
                    p.hb_cx = below_cx
                    p.hb_bottom += 8.0

        if p.is_climbing:
            if mx != 0:
                p.facing = mx
            p.vx = mx * (CLIMB_SPEED * 0.55)
            p.vy = my * CLIMB_SPEED
            if inp.jump_pressed:
                p.is_climbing = False
                p.ladder_exit_cd = 0.22
                p.jump_buffer_timer = 0.0
                p.vy = JUMP_SPEED * 0.92
                p.is_on_ground = False
            else:
                self._resolve_player_movement(p, dt, events, allow_oneway=False)
                still_on, _ = self.tilemap.is_overlapping_ladder(p.get_aabb())
                if not still_on:
                    p.is_climbing = False
                    p.coyote_timer = COYOTE_TIME_SEC
                return

        # Flight mode
        if p.flight_mode:
            if mx != 0:
                p.facing = mx
            p.vx += (mx * FLIGHT_SPEED - p.vx) * min(1.0, dt * 12.0)
            fy_dir = -1 if (inp.jump_held and my == 0) else my
            p.vy += (fy_dir * FLIGHT_SPEED - p.vy) * min(1.0, dt * 12.0)
            self._resolve_player_movement(p, dt, events, allow_oneway=False)
            return

        # Ground Pound
        if not p.is_on_ground and not p.is_ground_pounding and inp.down_pressed and not p.is_wall_sliding:
            p.is_ground_pounding = True
            p.ground_pound_pause = GROUND_POUND_PAUSE
            p.vx *= 0.2
            p.vy = 0.0
            p.is_ducking = False

        if p.is_ground_pounding:
            p.vx *= max(0.0, 1.0 - dt * 10.0)
            if p.ground_pound_pause > 0.0:
                p.ground_pound_pause = max(0.0, p.ground_pound_pause - dt)
                p.vy = 0.0
            else:
                p.vy = GROUND_POUND_VY
            self._resolve_player_movement(p, dt, events, allow_oneway=False)
            if p.is_on_ground:
                p.is_ground_pounding = False
                events.append(SimEvent(self.tick, "ground_pound", p.player_id, p.hb_cx, p.hb_bottom))
            return

        # Crouch & Slide with STRICT ceiling stand-up check at CURRENT scale!
        want_duck = p.is_on_ground and my > 0
        if want_duck:
            if not p.is_ducking and not p.is_sliding and abs(p.vx) >= MAX_RUN_SPEED * 0.72:
                p.is_sliding = True
                p.slide_timer = SLIDE_DURATION
                p.vx = SLIDE_SPEED * (1 if p.vx >= 0 else -1)
            p.is_ducking = True
        elif p.is_ducking:
            if self.can_stand_up(p):
                p.is_ducking = False
                p.is_sliding = False
                p.slide_timer = 0.0

        # Drop through one-way platform (Down + Jump)
        if p.is_on_ground and my > 0 and inp.jump_pressed:
            p.drop_through_timer = DROP_THROUGH_SEC
            p.jump_buffer_timer = 0.0
            p.is_on_ground = False
            p.hb_bottom += 4.0
            p.vy = 110.0

        # Horizontal movement
        eff_mx = 0 if p.wall_jump_lock > 0.0 else mx
        if eff_mx != 0 and not p.is_sliding:
            p.facing = eff_mx

        if p.is_on_ground and eff_mx != 0 and not p.is_ducking and abs(p.vx) > MAX_RUN_SPEED * 0.65:
            p.sprint_charge = min(SPRINT_CHARGE_SEC, p.sprint_charge + dt)
        elif eff_mx == 0 or (p.is_on_ground and p.is_ducking):
            p.sprint_charge = max(0.0, p.sprint_charge - dt * 2.4)

        sprint_ratio = p.sprint_charge / max(0.01, SPRINT_CHARGE_SEC)
        spd_mult = 1.0
        if p.speed_timer > 0.0:
            spd_mult *= 1.22
        if p.is_fever:
            spd_mult *= 1.15
        max_spd = (MAX_RUN_SPEED + (SPRINT_SPEED - MAX_RUN_SPEED) * sprint_ratio) * spd_mult
        if p.is_ducking and not p.is_sliding:
            max_spd *= 0.35

        fric = ICE_FRICTION_MULT if p.on_ice else 1.0
        if p.is_sliding:
            decel = GROUND_DECEL * 0.55 * fric * dt
            p.vx = 0.0 if abs(p.vx) <= decel else p.vx - math.copysign(decel, p.vx)
        elif eff_mx != 0:
            target_vx = eff_mx * max_spd
            if p.is_on_ground:
                reversing = p.vx * eff_mx < -45.0
                accel = (SKID_DECEL if reversing else GROUND_ACCEL) * fric
            else:
                accel = AIR_ACCEL
            diff = target_vx - p.vx
            p.vx += _clamp(diff, -accel * dt, accel * dt)
        else:
            if p.is_on_ground:
                decel = GROUND_DECEL * fric * dt
                p.vx = 0.0 if abs(p.vx) <= decel else p.vx - math.copysign(decel, p.vx)
            else:
                drag = AIR_DRAG * dt
                p.vx = 0.0 if abs(p.vx) <= drag else p.vx - math.copysign(drag, p.vx)

        # Jump (Ground / Coyote / Wall-Jump / Double-Jump)
        if p.jump_buffer_timer > 0.0:
            can_ground_jump = p.is_on_ground or p.coyote_timer > 0.0
            if can_ground_jump and (not p.is_ducking or self.can_stand_up(p)):
                p.is_ducking = False
                p.is_sliding = False
                p.vy = JUMP_SPEED * (1.07 if sprint_ratio > 0.85 else 1.0)
                p.is_on_ground = False
                p.coyote_timer = 0.0
                p.jump_buffer_timer = 0.0
                p.jump_held_internal = True
                events.append(SimEvent(self.tick, "jump", p.player_id, p.hb_cx, p.hb_bottom))
            elif p.is_wall_sliding and p.wall_dir != 0:
                kick_dir = -p.wall_dir
                p.facing = kick_dir
                p.vx = WALL_JUMP_VX * kick_dir
                p.vy = WALL_JUMP_VY
                p.wall_jump_lock = WALL_JUMP_LOCK_SEC
                p.is_wall_sliding = False
                p.is_on_ground = False
                p.jump_buffer_timer = 0.0
                p.jump_held_internal = True
                events.append(SimEvent(self.tick, "wall_jump", p.player_id, p.hb_cx, p.hb_bottom))
            elif (not p.is_on_ground) and p.double_jump_enabled and p.air_jumps_used < 1:
                p.air_jumps_used += 1
                p.vy = -660.0
                p.is_ducking = False
                p.jump_buffer_timer = 0.0
                p.jump_held_internal = True
                events.append(SimEvent(self.tick, "double_jump", p.player_id, p.hb_cx, p.hb_bottom))

        if inp.jump_released:
            p.jump_held_internal = False
            if p.vy < JUMP_CUT_SPEED:
                p.vy = JUMP_CUT_SPEED

        # Gravity
        if abs(p.vy) < APEX_VY_THRESHOLD and not p.is_on_ground:
            gravity = GRAVITY * APEX_GRAVITY_MULT
        elif (inp.jump_held or p.jump_held_internal) and p.vy < 0.0:
            gravity = JUMP_HOLD_GRAVITY
        else:
            gravity = GRAVITY

        p.vy = min(MAX_FALL_SPEED, p.vy + gravity * dt)
        if p.is_wall_sliding and p.vy > WALL_SLIDE_MAX_VY:
            p.vy = WALL_SLIDE_MAX_VY

        # Clamp anti-cheat speed bounds
        p.vx = _clamp(p.vx, -MAX_ALLOWED_SPEED_X, MAX_ALLOWED_SPEED_X)
        p.vy = _clamp(p.vy, -MAX_ALLOWED_SPEED_Y, MAX_ALLOWED_SPEED_Y)

        was_on_ground = p.is_on_ground
        self._resolve_player_movement(p, dt, events, allow_oneway=(p.drop_through_timer <= 0.0))

        # Wall slide check
        if not p.is_on_ground and p.vy > 20.0 and p.wall_dir != 0 and mx == p.wall_dir:
            p.is_wall_sliding = True
        else:
            p.is_wall_sliding = False

        if was_on_ground and not p.is_on_ground and p.vy >= 0.0:
            p.coyote_timer = COYOTE_TIME_SEC
        elif p.is_on_ground:
            p.coyote_timer = COYOTE_TIME_SEC
            p.air_jumps_used = 0
            p.stomp_combo = 0
            if not was_on_ground:
                events.append(SimEvent(self.tick, "land", p.player_id, p.hb_cx, p.hb_bottom))
        elif p.coyote_timer > 0.0:
            p.coyote_timer = max(0.0, p.coyote_timer - dt)

        # Progress score
        if p.hb_cx > p.max_x_reached:
            dx = p.hb_cx - p.max_x_reached
            prev_tiles = int(p.max_x_reached // TILE_SIZE)
            p.max_x_reached = p.hb_cx
            new_tiles = int(p.max_x_reached // TILE_SIZE)
            if new_tiles > prev_tiles and dx > 0:
                p.score += new_tiles - prev_tiles

        # Damaging tiles (spikes/lava)
        dmg_tiles = self.tilemap.query_damaging_tiles(p.get_aabb())
        if dmg_tiles:
            is_lava = any(tt == int(TileId.LAVA) for _, _, tt, _ in dmg_tiles)
            if is_lava:
                self._rescue_player_from_pit(p, events)
            elif p.invuln_timer <= 0.0 and not p.is_fever:
                self._damage_player(p, events, reason="spikes")
                p.vy = -420.0

        # Checkpoints
        pr = p.get_aabb()
        for idx, (cx, gy, act) in enumerate(self.checkpoints):
            cr = AABB(cx - 16, gy - 110, 48, 110)
            if pr.colliderect(cr):
                p.checkpoint_cx = cx
                p.checkpoint_bottom = gy
                if not act:
                    self.checkpoints[idx] = (cx, gy, True)
                    p.score += 20
                    events.append(SimEvent(self.tick, "checkpoint", p.player_id, cx, gy))

        # Pit fall rescue
        if p.hb_bottom > self.tilemap.pixel_height + 60.0:
            self._rescue_player_from_pit(p, events)

    def _resolve_player_movement(
        self, p: SimPlayer, dt: float, events: list[SimEvent], allow_oneway: bool = True
    ) -> None:
        w, h = p.hitbox_size()
        hb_left = p.hb_cx - w * 0.5
        hb_bottom = p.hb_bottom

        # ---- 1. AXIS X (strict solid blocking against real W x H!) ----
        total_vx = p.vx + (p.conveyor_vx if p.is_on_ground else 0.0)
        hb_left += total_vx * dt
        p.wall_dir = 0

        rect = AABB(hb_left, hb_bottom - h, float(w), float(h))
        solid_tiles = self.tilemap.query_solid_tiles(rect)
        for _, _, _, trect in solid_tiles:
            if not rect.colliderect(trect):
                continue
            if total_vx > 0.0:
                hb_left = trect.left - w
                p.vx = 0.0
                p.wall_dir = 1
            elif total_vx < 0.0:
                hb_left = trect.right
                p.vx = 0.0
                p.wall_dir = -1
            rect = AABB(hb_left, hb_bottom - h, float(w), float(h))

        # Wall probe for smooth wall-slide even when vx == 0
        if p.wall_dir == 0 and not p.is_on_ground:
            if self.tilemap.query_solid_tiles(rect.move(2.0, 0.0)):
                p.wall_dir = 1
            elif self.tilemap.query_solid_tiles(rect.move(-2.0, 0.0)):
                p.wall_dir = -1

        # World horizontal bounds
        if hb_left < 2.0:
            hb_left = 2.0
            p.vx = max(0.0, p.vx)
        elif hb_left + w > self.tilemap.pixel_width - 2.0:
            hb_left = float(self.tilemap.pixel_width - 2.0 - w)
            p.vx = min(0.0, p.vx)

        # ---- 2. AXIS Y ----
        prev_bottom = hb_bottom
        hb_bottom += p.vy * dt
        p.is_on_ground = False
        p.on_ice = False
        p.conveyor_vx = 0.0

        rect = AABB(hb_left, hb_bottom - h, float(w), float(h))
        solid_tiles = self.tilemap.query_solid_tiles(rect)

        # Corner correction nudge when jumping up near a single block corner
        if p.vy < 0.0 and len(solid_tiles) == 1:
            _, _, _, trect = solid_tiles[0]
            overlap_left = rect.right - trect.left
            overlap_right = trect.right - rect.left
            if 0.0 < overlap_left <= CORNER_NUDGE_PX:
                nudged = rect.move(-overlap_left, 0.0)
                if not self.tilemap.query_solid_tiles(nudged):
                    hb_left -= overlap_left
                    rect = nudged
                    solid_tiles = []
            elif 0.0 < overlap_right <= CORNER_NUDGE_PX:
                nudged = rect.move(overlap_right, 0.0)
                if not self.tilemap.query_solid_tiles(nudged):
                    hb_left += overlap_right
                    rect = nudged
                    solid_tiles = []

        if p.vy >= 0.0:
            # Ground Pound breaks bricks underneath
            if p.is_ground_pounding:
                for c, r, tt, trect in list(solid_tiles):
                    if tt == int(TileId.BRICK) and prev_bottom <= trect.top + 18.0:
                        if self.tilemap.smash_brick_at(c, r):
                            p.score += 5
                            events.append(SimEvent(self.tick, "brick_break", p.player_id, trect.centerx, trect.centery, c, r))
                solid_tiles = self.tilemap.query_solid_tiles(rect)

            for c, r, tt, trect in solid_tiles:
                if rect.colliderect(trect) and prev_bottom <= trect.top + max(24.0, abs(p.vy) * dt + 6.0):
                    hb_bottom = trect.top
                    p.vy = 0.0
                    p.is_on_ground = True
                    if tt == int(TileId.ICE):
                        p.on_ice = True
                    elif tt == int(TileId.CONVEYOR_R):
                        p.conveyor_vx = 135.0
                    elif tt == int(TileId.CONVEYOR_L):
                        p.conveyor_vx = -135.0
                    if tt in (int(TileId.SOLID), int(TileId.ICE), int(TileId.USED_BLOCK)):
                        p.last_safe_cx = hb_left + w * 0.5
                        p.last_safe_bottom = hb_bottom
                    rect = AABB(hb_left, hb_bottom - h, float(w), float(h))

            if allow_oneway and not p.is_on_ground:
                for _, _, orect in self.tilemap.query_oneway_tiles(rect):
                    if prev_bottom <= orect.top + 12.0 and hb_bottom >= orect.top:
                        hb_bottom = orect.top
                        p.vy = 0.0
                        p.is_on_ground = True
                        rect = AABB(hb_left, hb_bottom - h, float(w), float(h))
                        break

            if allow_oneway and not p.is_on_ground:
                for mp in self.moving_platforms:
                    mrect = mp.get_aabb()
                    if rect.right > mrect.left + 4 and rect.left < mrect.right - 4:
                        if prev_bottom <= mrect.top + 16.0 and hb_bottom >= mrect.top - 4.0:
                            hb_left += mp.dx
                            hb_bottom = mrect.top
                            p.vy = 0.0
                            p.is_on_ground = True
                            break

            if allow_oneway and not p.is_on_ground:
                for cp in self.crumbling_platforms:
                    if not cp.is_solid_now():
                        continue
                    crect = cp.get_aabb()
                    if rect.right > crect.left + 4 and rect.left < crect.right - 4:
                        if prev_bottom <= crect.top + 14.0 and hb_bottom >= crect.top - 2.0:
                            hb_bottom = crect.top
                            p.vy = 0.0
                            p.is_on_ground = True
                            if cp.state == "idle":
                                cp.state = "shaking"
                                cp.timer = 0.55
                            break
        else:
            # Head-bump upward into BRICK / QUESTION / SOLID ceiling!
            if solid_tiles:
                dino_cx = hb_left + w * 0.5
                best = min(solid_tiles, key=lambda item: abs(item[3].centerx - dino_cx))
                c, r, tt, trect = best
                hb_bottom = trect.bottom + h
                p.vy = HEAD_BUMP_BOUNCE_VY
                if tt in (int(TileId.QUESTION), int(TileId.QUESTION_MULTI), int(TileId.BRICK)):
                    self._handle_block_bump(p, c, r, events)

        p.hb_cx = hb_left + w * 0.5
        p.hb_bottom = hb_bottom

    def _handle_block_bump(self, p: SimPlayer, col: int, row: int, events: list[SimEvent]) -> None:
        ts = self.tilemap.tile_size
        strong = bool(p.is_big or p.is_fever)
        reward, shattered = self.tilemap.bump_block(col, row, is_big_or_fever=strong)
        p.blocks_bumped += 1
        bx = col * ts + ts * 0.5
        by = row * ts

        # Toss enemies standing right on top of the bumped block
        top_zone = AABB(col * ts - 4, row * ts - 22, ts + 8, 24)
        for en in self.enemies:
            if en.alive and top_zone.colliderect(en.get_aabb()):
                en.alive = False
                p.enemies_killed += 1
                p.score += 15
                events.append(SimEvent(self.tick, "enemy_kill", p.player_id, en.x + en.width * 0.5, en.y))

        if shattered:
            p.score += 5
            events.append(SimEvent(self.tick, "brick_break", p.player_id, bx, by + ts * 0.5, col, row))
        else:
            tt = self.tilemap.get_tile(col, row)
            ev_kind = "question_bump" if (tt == int(TileId.USED_BLOCK) or reward is not None) else "brick_bump"
            events.append(SimEvent(self.tick, ev_kind, p.player_id, bx, by, col, row, {"reward": reward or ""}))

        if reward == "coin":
            mult = 2 if (p.x2_timer > 0.0 or p.is_fever) else 1
            p.coins += mult
            p.score += 4 * mult
            p.skill_energy = min(100.0, p.skill_energy + 3.0)
            events.append(SimEvent(self.tick, "coin_pickup", p.player_id, bx, by - 12, col, row, {"count": mult}))
        elif reward and reward != "none":
            self.add_item(reward, bx - 18, by - 4, pop_target_y=by - 42)

    def _resolve_sword_slash(self, p: SimPlayer, events: list[SimEvent]) -> None:
        pr = p.get_aabb()
        reach = 130.0
        if p.facing >= 0:
            slash_box = AABB(pr.left, pr.top - 10, pr.w + reach, pr.h + 24)
        else:
            slash_box = AABB(pr.left - reach, pr.top - 10, pr.w + reach, pr.h + 24)

        for en in self.enemies:
            if en.alive and slash_box.colliderect(en.get_aabb()):
                en.alive = False
                p.enemies_killed += 1
                p.score += 18
                events.append(SimEvent(self.tick, "enemy_kill", p.player_id, en.x + en.width * 0.5, en.y))

        for c, r, tt, trect in self.tilemap.query_solid_tiles(slash_box):
            if tt == int(TileId.BRICK) and self.tilemap.smash_brick_at(c, r):
                p.score += 4
                events.append(SimEvent(self.tick, "brick_break", p.player_id, trect.centerx, trect.centery, c, r))

        if self.boss is not None and self.boss.alive and slash_box.colliderect(self.boss.get_aabb()):
            self._damage_boss(p, 28, events)

    def _update_items(self, dt: float, events: list[SimEvent]) -> None:
        for it in self.items:
            if not it.alive:
                continue
            it.bob_phase += dt * 4.5
            if it.pop_target_y is not None:
                it.y -= 180.0 * dt
                if it.y <= it.pop_target_y:
                    it.y = it.pop_target_y
                    it.base_y = it.y
                    it.pop_target_y = None
            elif it.kind == "coin":
                it.y = it.base_y + math.sin(it.bob_phase) * 3.0

            # Passive micro-magnet (54px) + Magnet buff pulls coins smoothly toward nearest living player!
            if it.kind == "coin":
                best_p: Optional[SimPlayer] = None
                best_d2 = 1e18
                for p in self.players.values():
                    if not p.alive:
                        continue
                    radius = 280.0 if p.magnet_timer > 0.0 else COIN_MAGNET_PASSIVE_RADIUS
                    pr = p.get_aabb()
                    dx = pr.centerx - (it.x + it.width * 0.5)
                    dy = pr.centery - (it.y + it.height * 0.5)
                    d2 = dx * dx + dy * dy
                    if d2 <= radius * radius and d2 < best_d2:
                        best_d2 = d2
                        best_p = p
                if best_p is not None and best_d2 > 1.0:
                    dist = math.sqrt(best_d2)
                    pr = best_p.get_aabb()
                    dx = pr.centerx - (it.x + it.width * 0.5)
                    dy = pr.centery - (it.y + it.height * 0.5)
                    pull_spd = 780.0 if best_p.magnet_timer > 0.0 else COIN_MAGNET_PULL_SPEED
                    it.x += (dx / dist) * pull_spd * dt
                    it.base_y += (dy / dist) * pull_spd * dt
                    it.y = it.base_y

            # Collect check (exact hitbox + ±6px margin for coins — NEVER uses shield ring!)
            ir = it.get_aabb().inflate(COIN_PICKUP_MARGIN * 2, COIN_PICKUP_MARGIN * 2) if it.kind == "coin" else it.get_aabb()
            for p in self.players.values():
                if not p.alive:
                    continue
                if p.get_aabb().colliderect(ir):
                    it.alive = False
                    self._apply_item_pickup(p, it, events)
                    break

        self.items = [it for it in self.items if it.alive]

        for sc in self.star_coins:
            if sc.collected:
                continue
            sr = sc.get_aabb()
            for p in self.players.values():
                if p.alive and p.get_aabb().colliderect(sr):
                    sc.collected = True
                    p.coins += 10
                    p.score += 35
                    events.append(SimEvent(self.tick, "star_coin", p.player_id, sc.x, sc.y, data={"index": sc.index}))
                    break

    def _apply_item_pickup(self, p: SimPlayer, it: SimItem, events: list[SimEvent]) -> None:
        if it.kind == "coin":
            mult = 2 if (p.x2_timer > 0.0 or p.is_fever) else 1
            p.coins += mult
            p.score += 5 * mult
            p.skill_energy = min(100.0, p.skill_energy + 3.0)
            p.fever_gauge = min(100.0, p.fever_gauge + 2.0)
            if p.fever_gauge >= 100.0 and not p.is_fever:
                p.is_fever = True
                p.fever_timer = 5.0
                events.append(SimEvent(self.tick, "fever_start", p.player_id, p.hb_cx, p.hb_bottom - 30))
            events.append(SimEvent(self.tick, "coin_pickup", p.player_id, it.x, it.y, data={"count": mult}))
        elif it.kind == "shield":
            p.has_shield = True
            p.score += 10
        elif it.kind == "sword":
            p.sword_charges += 1
            p.score += 10
        elif it.kind == "speed":
            p.speed_timer = 5.0
            p.score += 10
        elif it.kind == "x2":
            p.x2_timer = 10.0
            p.score += 10
        elif it.kind == "magnet":
            p.magnet_timer = 8.0
            p.score += 10
        elif it.kind == "double_jump":
            p.double_jump_enabled = True
            p.score += 10
        elif it.kind == "heart":
            p.hp = min(p.max_hp, p.hp + 1)
            p.score += 12
        elif it.kind == "energy_orb":
            p.skill_energy = min(100.0, p.skill_energy + 40.0)
            p.score += 10
        elif it.kind == "fever_star":
            p.fever_gauge = min(100.0, p.fever_gauge + 50.0)
            p.score += 15
            if p.fever_gauge >= 100.0:
                p.is_fever = True
                p.fever_timer = 5.0
                events.append(SimEvent(self.tick, "fever_start", p.player_id, p.hb_cx, p.hb_bottom - 30))
        elif it.kind == "mushroom_big":
            self.set_player_big(p.player_id, True, duration=12.0)
            p.score += 20
        events.append(SimEvent(self.tick, "item_pickup", p.player_id, it.x, it.y, data={"kind": it.kind}))

    def _update_enemies(self, dt: float, inputs: dict[str, SimInput], events: list[SimEvent]) -> None:
        living_players = [p for p in self.players.values() if p.alive]
        for en in self.enemies:
            if not en.alive:
                continue
            if en.squashed_timer > 0.0:
                en.squashed_timer -= dt
                if en.squashed_timer <= 0.0:
                    en.alive = False
                continue

            # Activate enemies near any player (keeps far-away enemies waiting)
            if living_players and en.state != "shell_slide":
                if min(abs(en.x - p.hb_cx) for p in living_players) > 1450.0:
                    continue

            en.anim += dt
            if en.kind == "flyer":
                en.x += en.vx * dt
                en.y = en.base_y + math.sin(en.anim * 3.0) * 34.0
                if en.x < 48.0 or en.x + en.width > self.tilemap.pixel_width - 48.0:
                    en.vx = -en.vx
                    en.facing = 1 if en.vx > 0 else -1
            elif en.kind == "shooter":
                en.shoot_cd -= dt
                if en.shoot_cd <= 0.0 and living_players:
                    nearest = min(living_players, key=lambda pl: abs(pl.hb_cx - en.x))
                    if abs(nearest.hb_cx - en.x) < 640.0:
                        en.shoot_cd = 2.6
                        d = 1 if nearest.hb_cx >= en.x else -1
                        en.facing = d
                        self.projectiles.append(
                            SimProjectile(
                                proj_id=self.alloc_id(),
                                owner_id="",
                                is_enemy=True,
                                x=en.x + en.width * 0.5,
                                y=en.y + 18.0,
                                vx=280.0 * d,
                                vy=0.0,
                                radius=10.0,
                                parriable=True,
                            )
                        )
            else:
                if en.state != "shell_idle":
                    en.x += en.vx * dt
                en.vy = min(820.0, en.vy + 1800.0 * dt)
                en.y += en.vy * dt
                er = en.get_aabb()
                for _, _, _, trect in self.tilemap.query_solid_tiles(er):
                    if en.vy >= 0.0 and er.bottom - en.vy * dt <= trect.top + 16.0:
                        en.y = trect.top - en.height
                        en.vy = 0.0
                        er = en.get_aabb()
                    elif en.vx > 0.0:
                        en.x = trect.left - en.width
                        en.vx = -en.vx
                        en.facing = -1
                    elif en.vx < 0.0:
                        en.x = trect.right
                        en.vx = -en.vx
                        en.facing = 1
                if en.x < 48.0 or en.x + en.width > self.tilemap.pixel_width - 48.0:
                    en.vx = -en.vx
                    en.facing = 1 if en.vx > 0 else -1

            if en.y > self.tilemap.pixel_height + 120.0:
                en.alive = False

        # Shell bowling
        for sh in self.enemies:
            if not sh.alive or sh.state != "shell_slide":
                continue
            sr = sh.get_aabb()
            for other in self.enemies:
                if other is sh or not other.alive or other.squashed_timer > 0.0:
                    continue
                if sr.colliderect(other.get_aabb()):
                    other.alive = False
                    sh.shell_combo_kills += 1
                    events.append(SimEvent(self.tick, "shell_kill", "", other.x, other.y))

        # Player-Enemy collision
        for p in living_players:
            pr = p.get_aabb()
            inp = inputs.get(p.player_id, SimInput())
            for en in self.enemies:
                if not en.alive or en.squashed_timer > 0.0:
                    continue
                er = en.get_aabb()
                if not pr.colliderect(er):
                    continue
                if p.is_fever or p.is_big:
                    en.alive = False
                    p.enemies_killed += 1
                    p.score += 18
                    p.coins += 2
                    events.append(SimEvent(self.tick, "enemy_kill", p.player_id, en.x, en.y))
                    continue
                if en.kind == "shell" and en.state == "shell_idle":
                    kick_dir = 1 if er.centerx >= pr.centerx else -1
                    en.state = "shell_slide"
                    en.vx = 620.0 * kick_dir
                    en.facing = kick_dir
                    p.score += 8
                    continue
                is_above = (
                    (p.vy >= -20.0 or p.is_ground_pounding)
                    and (not p.is_on_ground or p.is_ground_pounding)
                    and (pr.bottom <= er.top + er.h * 0.68)
                )
                if is_above and en.stompable:
                    p.stomp_combo += 1
                    p.enemies_killed += 1
                    p.score += 15 * min(4, p.stomp_combo)
                    p.vy = STOMP_HIGH_VY if inp.jump_held else STOMP_BOUNCE_VY
                    p.is_on_ground = False
                    p.is_ground_pounding = False
                    if en.kind == "shell" and en.state == "walk":
                        en.state = "shell_idle"
                        en.vx = 0.0
                    else:
                        en.squashed_timer = 0.25
                    events.append(SimEvent(self.tick, "enemy_stomp", p.player_id, en.x, en.y))
                elif p.invuln_timer <= 0.0:
                    self._damage_player(p, events, reason="enemy")
                    push_dir = -1 if pr.centerx < er.centerx else 1
                    p.vx = 240.0 * push_dir
                    p.vy = -320.0

        self.enemies = [e for e in self.enemies if e.alive]

    def _update_boss(self, dt: float, events: list[SimEvent]) -> None:
        b = self.boss
        if b is None or not b.alive:
            return
        if b.hurt_timer > 0.0:
            b.hurt_timer = max(0.0, b.hurt_timer - dt)
        b.enraged = b.hp <= b.max_hp * 0.45
        spd_mult = 1.45 if b.enraged else 1.0
        b.x += b.vx * spd_mult * dt
        if b.x <= b.min_x:
            b.x = b.min_x
            b.vx = abs(b.vx)
        elif b.x + b.width >= b.max_x:
            b.x = b.max_x - b.width
            b.vx = -abs(b.vx)

        b.attack_cd -= dt
        if b.attack_cd <= 0.0:
            b.attack_cd = 1.9 if b.enraged else 2.8
            living = [p for p in self.players.values() if p.alive]
            if living:
                tgt = self.rng.choice(living)
                dx = tgt.hb_cx - (b.x + b.width * 0.5)
                d = 1.0 if dx >= 0 else -1.0
                self.projectiles.append(
                    SimProjectile(
                        proj_id=self.alloc_id(),
                        owner_id="boss",
                        is_enemy=True,
                        x=b.x + b.width * 0.5,
                        y=b.y + b.height * 0.6,
                        vx=320.0 * d,
                        vy=0.0,
                        radius=14.0,
                        parriable=True,
                    )
                )

        br = b.get_aabb()
        for p in self.players.values():
            if not p.alive:
                continue
            pr = p.get_aabb()
            if not pr.colliderect(br):
                continue
            is_stomp = p.vy >= 0.0 and pr.bottom <= br.top + 38.0
            if is_stomp or p.is_fever or p.is_big:
                self._damage_boss(p, 24 if is_stomp else 18, events)
                p.vy = STOMP_BOUNCE_VY
                p.is_on_ground = False
            elif p.invuln_timer <= 0.0:
                self._damage_player(p, events, reason="boss")
                push = -1 if pr.centerx < br.centerx else 1
                p.vx = 280.0 * push
                p.vy = -340.0

    def _damage_boss(self, p: SimPlayer, amount: int, events: list[SimEvent]) -> None:
        b = self.boss
        if b is None or not b.alive:
            return
        dmg = max(1, int(amount))
        b.hp = max(0, b.hp - dmg)
        b.hurt_timer = 0.25
        p.boss_damage_dealt += dmg
        p.score += dmg
        events.append(SimEvent(self.tick, "boss_hit", p.player_id, b.x + b.width * 0.5, b.y, data={"dmg": dmg, "hp": b.hp}))
        if b.hp <= 0:
            b.alive = False
            events.append(SimEvent(self.tick, "boss_defeat", p.player_id, b.x + b.width * 0.5, b.y))

    def _update_projectiles(self, dt: float, events: list[SimEvent]) -> None:
        for proj in self.projectiles:
            if not proj.alive:
                continue
            proj.x += proj.vx * dt
            proj.y += proj.vy * dt
            proj.life -= dt
            if proj.life <= 0.0 or proj.x < -80 or proj.x > self.tilemap.pixel_width + 80:
                proj.alive = False
                continue
            pr = proj.get_aabb()
            for p in self.players.values():
                if not p.alive or p.player_id == proj.owner_id:
                    continue
                if p.get_aabb().colliderect(pr):
                    if proj.is_enemy and p.invuln_timer <= 0.0 and not p.is_fever:
                        proj.alive = False
                        self._damage_player(p, events, reason="projectile")
                    elif not proj.is_enemy and self.mode == "pvp" and p.invuln_timer <= 0.0:
                        proj.alive = False
                        self._apply_pvp_hit(self.players.get(proj.owner_id), p, events)
                    break
        self.projectiles = [pr for pr in self.projectiles if pr.alive]

    def _update_pvp_interactions(self, events: list[SimEvent]) -> None:
        """Same-lane PvP: players pass through physically, combat happens via slash / head-stomp."""
        plist = [p for p in self.players.values() if p.alive and not p.finished]
        for i in range(len(plist)):
            a = plist[i]
            ra = a.get_aabb()
            # Active sword hit arc against rivals
            a_slash = None
            if a.slash_timer > 0.0:
                if a.facing >= 0:
                    a_slash = AABB(ra.left, ra.top - 8, ra.w + 110, ra.h + 16)
                else:
                    a_slash = AABB(ra.left - 110, ra.top - 8, ra.w + 110, ra.h + 16)

            for j in range(len(plist)):
                if i == j:
                    continue
                b = plist[j]
                if b.invuln_timer > 0.0 or b.is_fever:
                    continue
                rb = b.get_aabb()
                if a_slash is not None and a_slash.colliderect(rb):
                    self._apply_pvp_hit(a, b, events)
                elif a.vy > 40.0 and not a.is_on_ground and ra.colliderect(rb) and ra.bottom <= rb.top + rb.h * 0.45:
                    self._apply_pvp_hit(a, b, events)
                    a.vy = STOMP_BOUNCE_VY
                    a.is_on_ground = False

    def _apply_pvp_hit(self, attacker: Optional[SimPlayer], victim: SimPlayer, events: list[SimEvent]) -> None:
        if victim.invuln_timer > 0.0:
            return
        stolen = min(victim.coins, PVP_COIN_STEAL)
        victim.coins -= stolen
        if attacker is not None:
            attacker.coins += stolen
            attacker.score += 25
            push_dir = 1 if victim.hb_cx >= attacker.hb_cx else -1
        else:
            push_dir = 1
        victim.vx = PVP_KNOCKBACK_VX * push_dir
        victim.vy = PVP_KNOCKBACK_VY
        victim.is_on_ground = False
        if victim.has_shield:
            victim.has_shield = False
            victim.invuln_timer = PVP_HIT_INVULN_SEC
        else:
            victim.hp = max(0, victim.hp - 1)
            victim.invuln_timer = PVP_HIT_INVULN_SEC
            if victim.hp <= 0:
                victim.alive = False
                events.append(SimEvent(self.tick, "player_ko", victim.player_id, victim.hb_cx, victim.hb_bottom))
        events.append(
            SimEvent(
                self.tick,
                "pvp_hit",
                attacker.player_id if attacker else "",
                victim.hb_cx,
                victim.hb_bottom,
                data={"victim_id": victim.player_id, "stolen_coins": stolen},
            )
        )

    def _damage_player(self, p: SimPlayer, events: list[SimEvent], reason: str = "hit") -> None:
        if p.has_shield:
            p.has_shield = False
            p.invuln_timer = 1.0
            events.append(SimEvent(self.tick, "shield_break", p.player_id, p.hb_cx, p.hb_bottom))
            return
        p.hp = max(0, p.hp - 1)
        p.invuln_timer = 1.35
        events.append(SimEvent(self.tick, "player_hurt", p.player_id, p.hb_cx, p.hb_bottom, data={"reason": reason, "hp": p.hp}))
        if p.hp <= 0:
            p.alive = False
            events.append(SimEvent(self.tick, "player_ko", p.player_id, p.hb_cx, p.hb_bottom))

    def _rescue_player_from_pit(self, p: SimPlayer, events: list[SimEvent]) -> None:
        self._damage_player(p, events, reason="pit")
        if not p.alive:
            return
        rx, ry = p.last_safe_cx, p.last_safe_bottom
        if ry > self.tilemap.pixel_height - 96.0:
            rx, ry = p.checkpoint_cx, p.checkpoint_bottom
        p.hb_cx = rx
        p.hb_bottom = ry - 12.0
        p.vx = 0.0
        p.vy = -240.0
        p.is_ground_pounding = False
        p.is_climbing = False
        p.invuln_timer = max(p.invuln_timer, 1.5)
        self.unstick_player(p)

    def _check_match_end(self, dt: float, events: list[SimEvent]) -> None:
        # Goal Flagpole check
        if self.goal_x is not None:
            pole_rect = AABB(self.goal_x - 18, self.goal_ground_y - 300, 36, 300)
            for p in self.players.values():
                if p.alive and not p.finished and p.get_aabb().colliderect(pole_rect):
                    p.finished = True
                    p.finish_time = self.elapsed
                    already_any = any(q.finished and q is not p for q in self.players.values())
                    bonus = 75 if already_any else PVP_FLAGPOLE_BONUS
                    p.score += bonus
                    events.append(SimEvent(self.tick, "goal_reached", p.player_id, self.goal_x, p.hb_bottom, data={"bonus": bonus}))
                    if self.mode == "solo":
                        self.match_over = True
                        self.winner_id = p.player_id
                        return
                    if self.finish_grace_timer < 0.0:
                        self.finish_grace_timer = PVP_FINISH_GRACE_SEC

        if self.boss is not None and not self.boss.alive:
            self.match_over = True
            best = max(self.players.values(), key=lambda p: (p.boss_damage_dealt, p.score), default=None)
            self.winner_id = best.player_id if best else None
            events.append(SimEvent(self.tick, "match_end", self.winner_id or ""))
            return

        if self.finish_grace_timer > 0.0:
            self.finish_grace_timer -= dt
            if self.finish_grace_timer <= 0.0:
                self._finish_match(events)
                return

        living = [p for p in self.players.values() if p.alive]
        if len(self.players) > 0:
            if len(living) == 0:
                self._finish_match(events)
            elif self.mode == "pvp" and len(self.players) >= 2 and len(living) == 1:
                self.winner_id = living[0].player_id
                self.match_over = True
                events.append(SimEvent(self.tick, "match_end", self.winner_id))
            elif all((not p.alive) or p.finished for p in self.players.values()):
                self._finish_match(events)

        if self.elapsed >= self.max_time_sec:
            self._finish_match(events)

    def _finish_match(self, events: list[SimEvent]) -> None:
        if self.match_over:
            return
        self.match_over = True
        ranked = sorted(
            self.players.values(),
            key=lambda p: (1 if p.finished else 0, 1 if p.alive else 0, p.score, p.coins),
            reverse=True,
        )
        self.winner_id = ranked[0].player_id if ranked else None
        events.append(SimEvent(self.tick, "match_end", self.winner_id or ""))

    # ==================== SNAPSHOT & DETERMINISTIC HASH ====================

    def get_snapshot(self, server_time: float = 0.0, include_delta_clear: bool = False) -> dict[str, Any]:
        blocks_delta = list(self.tilemap.changed_blocks)
        if include_delta_clear:
            self.tilemap.changed_blocks.clear()
        return {
            "tick": self.tick,
            "server_time": round(server_time, 4),
            "elapsed": round(self.elapsed, 3),
            "mode": self.mode,
            "map_id": self.map_id,
            "match_over": self.match_over,
            "winner_id": self.winner_id,
            "goal_x": self.goal_x,
            "players": {pid: p.to_snapshot() for pid, p in self.players.items()},
            "enemies": [e.to_snapshot() for e in self.enemies[:60]],
            "items": [it.to_snapshot() for it in self.items[:80]],
            "boss": self.boss.to_snapshot() if self.boss is not None else None,
            "blocks_delta": blocks_delta,
        }

    def state_hash(self) -> str:
        payload = json.dumps(self.get_snapshot(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
