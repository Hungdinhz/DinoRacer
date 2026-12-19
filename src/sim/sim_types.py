"""
Pure-Python simulation data types for DinoRacer headless core.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from src.sim.constants import BASE_SPRITE_H, BASE_SPRITE_W, compute_hitbox_size


@dataclass(slots=True)
class AABB:
    """Axis-aligned bounding box (pure Python replacement for pygame.Rect in sim)."""
    x: float
    y: float
    w: float
    h: float

    @property
    def left(self) -> float:
        return self.x

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def top(self) -> float:
        return self.y

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def centerx(self) -> float:
        return self.x + self.w * 0.5

    @property
    def centery(self) -> float:
        return self.y + self.h * 0.5

    def colliderect(self, other: AABB) -> bool:
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )

    def inflate(self, dw: float, dh: float) -> AABB:
        return AABB(self.x - dw * 0.5, self.y - dh * 0.5, self.w + dw, self.h + dh)

    def move(self, dx: float, dy: float) -> AABB:
        return AABB(self.x + dx, self.y + dy, self.w, self.h)


@dataclass
class SimInput:
    """Validated per-tick input frame for one player/bot."""
    move_x: int = 0
    move_y: int = 0
    jump_pressed: bool = False
    jump_held: bool = False
    jump_released: bool = False
    down_pressed: bool = False
    sword_pressed: bool = False
    skill_pressed: bool = False
    seq: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": int(self.seq),
            "move_x": int(self.move_x),
            "move_y": int(self.move_y),
            "jump_pressed": bool(self.jump_pressed),
            "jump_held": bool(self.jump_held),
            "jump_released": bool(self.jump_released),
            "down_pressed": bool(self.down_pressed),
            "sword_pressed": bool(self.sword_pressed),
            "skill_pressed": bool(self.skill_pressed),
        }


@dataclass
class SimEvent:
    """Structured event emitted by WorldSim for client VFX/SFX, networking, and AI rewards."""
    tick: int
    kind: str
    player_id: str = ""
    x: float = 0.0
    y: float = 0.0
    col: int = 0
    row: int = 0
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "tick": self.tick,
            "kind": self.kind,
            "player_id": self.player_id,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "col": self.col,
            "row": self.row,
            "data": dict(self.data),
        }


@dataclass
class SimBlock:
    col: int
    row: int
    tile_type: int
    reward: str = "coin"
    hits_left: int = 1
    bump_offset: float = 0.0
    bump_vel: float = 0.0


@dataclass
class SimMovingPlatform:
    plat_id: int
    start_x: float
    start_y: float
    end_x: float
    end_y: float
    width: int = 144
    height: int = 24
    speed: float = 115.0
    x: float = 0.0
    y: float = 0.0
    dx: float = 0.0
    dy: float = 0.0
    phase: float = 0.0
    omega: float = 1.0

    def get_aabb(self) -> AABB:
        return AABB(self.x, self.y, self.width, self.height)


@dataclass
class SimCrumblingPlatform:
    plat_id: int
    origin_x: float
    origin_y: float
    x: float = 0.0
    y: float = 0.0
    width: int = 96
    height: int = 24
    state: str = "idle"  # idle | shaking | falling | respawning
    timer: float = 0.0
    vy: float = 0.0

    def is_solid_now(self) -> bool:
        return self.state in ("idle", "shaking")

    def get_aabb(self) -> AABB:
        return AABB(self.x, self.y, self.width, self.height)


@dataclass
class SimEnemy:
    enemy_id: int
    kind: str  # walker | shell | flyer | spiky | shooter
    x: float
    y: float
    width: int = 42
    height: int = 40
    vx: float = -95.0
    vy: float = 0.0
    speed: float = 95.0
    facing: int = -1
    alive: bool = True
    stompable: bool = True
    is_aerial: bool = False
    state: str = "walk"  # walk | shell_idle | shell_slide
    squashed_timer: float = 0.0
    base_y: float = 0.0
    anim: float = 0.0
    shoot_cd: float = 2.4
    shell_combo_kills: int = 0

    def get_aabb(self) -> AABB:
        return AABB(self.x, self.y, self.width, self.height)

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "id": self.enemy_id,
            "kind": self.kind,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "w": self.width,
            "h": self.height,
            "vx": round(self.vx, 1),
            "facing": self.facing,
            "alive": self.alive,
            "state": self.state,
            "stompable": self.stompable,
        }


@dataclass
class SimItem:
    item_id: int
    kind: str  # coin | shield | sword | speed | x2 | magnet | slowmo | double_jump | heart | energy_orb | fever_star
    x: float
    y: float
    base_y: float = 0.0
    width: int = 36
    height: int = 36
    alive: bool = True
    pop_target_y: Optional[float] = None
    bob_phase: float = 0.0

    def get_aabb(self) -> AABB:
        return AABB(self.x, self.y, self.width, self.height)

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "id": self.item_id,
            "kind": self.kind,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "alive": self.alive,
        }


@dataclass
class SimStarCoin:
    index: int
    x: float
    y: float
    radius: float = 22.0
    collected: bool = False

    def get_aabb(self) -> AABB:
        return AABB(self.x - self.radius, self.y - self.radius, self.radius * 2, self.radius * 2)


@dataclass
class SimProjectile:
    proj_id: int
    owner_id: str
    is_enemy: bool
    x: float
    y: float
    vx: float
    vy: float
    radius: float = 12.0
    damage: int = 1
    life: float = 3.0
    alive: bool = True
    parriable: bool = False

    def get_aabb(self) -> AABB:
        return AABB(self.x - self.radius, self.y - self.radius, self.radius * 2, self.radius * 2)


@dataclass
class SimBoss:
    boss_id: str
    x: float
    y: float
    width: int = 136
    height: int = 136
    hp: int = 240
    max_hp: int = 240
    vx: float = 95.0
    alive: bool = True
    hurt_timer: float = 0.0
    attack_cd: float = 2.6
    enraged: bool = False
    min_x: float = 140.0
    max_x: float = 1320.0

    def get_aabb(self) -> AABB:
        return AABB(self.x, self.y, self.width, self.height)

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "boss_id": self.boss_id,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "hp": self.hp,
            "max_hp": self.max_hp,
            "alive": self.alive,
            "enraged": self.enraged,
        }


@dataclass
class SimPlayer:
    """Headless actor state in WorldSim (local player, remote player, or AI bot)."""
    player_id: str
    name: str = "Player"
    skin_id: str = "dino"
    is_bot: bool = False
    bot_difficulty: str = "normal"

    # Bottom-center anchor of hitbox in world px (canonical physics state!)
    hb_cx: float = 120.0
    hb_bottom: float = 672.0
    vx: float = 0.0
    vy: float = 0.0
    facing: int = 1

    # Posture & scale state
    is_on_ground: bool = True
    is_ducking: bool = False
    is_sliding: bool = False
    slide_timer: float = 0.0
    is_big: bool = False
    pending_big: bool = False
    big_timer: float = 0.0
    is_fever: bool = False
    fever_gauge: float = 0.0
    fever_timer: float = 0.0
    is_climbing: bool = False
    is_wall_sliding: bool = False
    wall_dir: int = 0
    wall_jump_lock: float = 0.0
    is_ground_pounding: bool = False
    ground_pound_pause: float = 0.0
    drop_through_timer: float = 0.0
    sprint_charge: float = 0.0
    on_ice: bool = False
    conveyor_vx: float = 0.0
    double_jump_enabled: bool = False
    air_jumps_used: int = 0
    coyote_timer: float = 0.0
    jump_buffer_timer: float = 0.0
    jump_held_internal: bool = False
    down_tap_timer: float = 0.0
    ladder_exit_cd: float = 0.0
    flight_mode: bool = False

    # Combat, stats & buffs
    hp: int = 3
    max_hp: int = 3
    alive: bool = True
    finished: bool = False
    finish_time: float = 0.0
    score: int = 0
    coins: int = 0
    blocks_bumped: int = 0
    enemies_killed: int = 0
    boss_damage_dealt: int = 0
    stomp_combo: int = 0
    max_x_reached: float = 0.0
    has_shield: bool = False
    sword_charges: int = 1
    slash_timer: float = 0.0
    invuln_timer: float = 0.0
    skill_energy: float = 40.0
    skill_active_timer: float = 0.0
    magnet_timer: float = 0.0
    speed_timer: float = 0.0
    x2_timer: float = 0.0
    last_safe_cx: float = 120.0
    last_safe_bottom: float = 672.0
    checkpoint_cx: float = 120.0
    checkpoint_bottom: float = 672.0
    last_ack_seq: int = 0
    connected: bool = True

    def hitbox_size(self, ducking: Optional[bool] = None) -> tuple[int, int]:
        d = (self.is_ducking or self.is_sliding) if ducking is None else ducking
        return compute_hitbox_size(self.is_big, d)

    def get_aabb(self, ducking: Optional[bool] = None) -> AABB:
        w, h = self.hitbox_size(ducking)
        return AABB(self.hb_cx - w * 0.5, self.hb_bottom - h, float(w), float(h))

    @property
    def draw_x(self) -> float:
        return self.hb_cx - BASE_SPRITE_W * 0.5

    @property
    def draw_y(self) -> float:
        return self.hb_bottom - BASE_SPRITE_H

    def anim_name(self) -> str:
        if self.is_climbing:
            return "move" if abs(self.vy) > 10.0 else "idle"
        if not self.is_on_ground:
            return "jump"
        if self.is_ducking or self.is_sliding:
            return "bow"
        if abs(self.vx) < 18.0:
            return "idle"
        return "move"

    def to_snapshot(self) -> dict[str, Any]:
        return {
            "id": self.player_id,
            "name": self.name,
            "skin_id": self.skin_id,
            "is_bot": self.is_bot,
            "bot_difficulty": self.bot_difficulty,
            "hb_cx": round(self.hb_cx, 2),
            "hb_bottom": round(self.hb_bottom, 2),
            "vx": round(self.vx, 2),
            "vy": round(self.vy, 2),
            "facing": self.facing,
            "on_ground": self.is_on_ground,
            "is_ducking": self.is_ducking,
            "is_sliding": self.is_sliding,
            "is_big": self.is_big,
            "pending_big": self.pending_big,
            "is_fever": self.is_fever,
            "is_climbing": self.is_climbing,
            "is_ground_pounding": self.is_ground_pounding,
            "has_shield": self.has_shield,
            "hp": self.hp,
            "max_hp": self.max_hp,
            "alive": self.alive,
            "finished": self.finished,
            "score": self.score,
            "coins": self.coins,
            "sword_charges": self.sword_charges,
            "slash_timer": round(self.slash_timer, 3),
            "invuln_timer": round(self.invuln_timer, 3),
            "skill_energy": round(self.skill_energy, 1),
            "fever_gauge": round(self.fever_gauge, 1),
            "boss_dmg": self.boss_damage_dealt,
            "ack_seq": self.last_ack_seq,
            "connected": self.connected,
        }

    def apply_snapshot(self, snap: dict[str, Any]) -> None:
        self.name = str(snap.get("name", self.name))
        self.skin_id = str(snap.get("skin_id", self.skin_id))
        self.is_bot = bool(snap.get("is_bot", self.is_bot))
        self.hb_cx = float(snap.get("hb_cx", self.hb_cx))
        self.hb_bottom = float(snap.get("hb_bottom", self.hb_bottom))
        self.vx = float(snap.get("vx", self.vx))
        self.vy = float(snap.get("vy", self.vy))
        self.facing = int(snap.get("facing", self.facing))
        self.is_on_ground = bool(snap.get("on_ground", self.is_on_ground))
        self.is_ducking = bool(snap.get("is_ducking", self.is_ducking))
        self.is_sliding = bool(snap.get("is_sliding", self.is_sliding))
        self.is_big = bool(snap.get("is_big", self.is_big))
        self.pending_big = bool(snap.get("pending_big", self.pending_big))
        self.is_fever = bool(snap.get("is_fever", self.is_fever))
        self.is_climbing = bool(snap.get("is_climbing", self.is_climbing))
        self.is_ground_pounding = bool(snap.get("is_ground_pounding", self.is_ground_pounding))
        self.has_shield = bool(snap.get("has_shield", self.has_shield))
        self.hp = int(snap.get("hp", self.hp))
        self.max_hp = int(snap.get("max_hp", self.max_hp))
        self.alive = bool(snap.get("alive", self.alive))
        self.finished = bool(snap.get("finished", self.finished))
        self.score = int(snap.get("score", self.score))
        self.coins = int(snap.get("coins", self.coins))
        self.sword_charges = int(snap.get("sword_charges", self.sword_charges))
        self.slash_timer = float(snap.get("slash_timer", self.slash_timer))
        self.invuln_timer = float(snap.get("invuln_timer", self.invuln_timer))
        self.skill_energy = float(snap.get("skill_energy", self.skill_energy))
        self.fever_gauge = float(snap.get("fever_gauge", self.fever_gauge))
        self.boss_damage_dealt = int(snap.get("boss_dmg", self.boss_damage_dealt))
        self.last_ack_seq = int(snap.get("ack_seq", self.last_ack_seq))
        self.connected = bool(snap.get("connected", self.connected))
