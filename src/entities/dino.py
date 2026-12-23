"""
Class Dino - Nhân vật chính hỗ trợ 8 Skin có passive riêng, vật lý Delta-Time,
Double Jump, Jump Buffer, Coyote Time, Fast-Fall, Shield i-frames, Active Sword Slash & pixel-mask cache.
Sprite nạp từ assets/images/characters/<skin_id>/.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import pygame
from typing import Optional, Tuple

import config.settings as gs
from config.skins import get_skin_meta
from src.core.resources import get_character_sheet, get_surface_mask, play_sound

_ANIM_FRAMES: dict[str, int] = {"idle": 3, "move": 6, "jump": 4, "bow": 6}
_ANIM_SPEED_SEC: dict[str, float] = {"idle": 0.16, "move": 0.08, "jump": 0.12, "bow": 0.08}


@dataclass
class PlatformerInput:
    """Trạng thái điều khiển 4 hướng chuẩn cho 1 frame Platformer."""
    move_x: int = 0               # -1 trái | 0 đứng | +1 phải
    move_y: int = 0               # -1 lên (thang/bay) | 0 | +1 xuống (thang/cúi/đập đất/ống)
    jump_pressed: bool = False    # Nhấn mới frame này
    jump_held: bool = False       # Đang giữ nút nhảy
    jump_released: bool = False   # Vừa thả nút nhảy frame này
    down_pressed: bool = False    # Vừa nhấn Xuống frame này (để kích Ground Pound / Slide / Pipe)
    dash_pressed: bool = False    # Vừa nhấn Lướt Gió (Shift / L / bấm đúp trái-phải)
    dash_cooldown_sec: float = gs.PLAT_DASH_COOLDOWN
    speed_mult: float = 1.0       # Hệ số tốc độ từ Buff / Quicksand / Wind
    wind_vx: float = 0.0          # Lực gió đẩy ngang (Sa Mạc)


@dataclass
class PlatformerStepEvents:
    """Sự kiện vật lý phát sinh sau 1 bước mô phỏng Platformer để Session phản hồi VFX/SFX/Gameplay."""
    bumped_blocks: list[tuple[int, int]] = field(default_factory=list)
    smashed_bricks: list[tuple[int, int]] = field(default_factory=list)
    landed: bool = False
    landed_from_pound: bool = False
    wall_jumped: bool = False
    double_jumped: bool = False
    dashed: bool = False
    skidded: bool = False
    stepped_crumble: list = field(default_factory=list)


class Dino:
    """Nhân vật Khủng Long / Skin hỗ trợ cả Runner Delta-Time VÀ Mario 2D Action-Platformer đầy đủ."""

    def __init__(
        self,
        x: int = gs.DINO_X,
        folder: str = "dino",
        ground_y: int = gs.GROUND_Y,
        silent: bool = False,
        platformer_mode: bool = False,
    ) -> None:
        self.x: float | int = float(x) if platformer_mode else int(x)
        self.ground_y: int = ground_y
        self.width: int = gs.DINO_WIDTH
        self.height: int = gs.DINO_HEIGHT
        self.y: float = float(self.ground_y - self.height)
        self.base_y: float = self.y
        self.platformer_mode: bool = bool(platformer_mode)

        self.vel_x: float = 0.0
        self.vel_y: float = 0.0
        self.facing: int = 1  # +1 nhìn phải | -1 nhìn trái
        self.is_jumping: bool = False
        self.is_ducking: bool = False
        self.is_on_ground: bool = True
        self.has_shield: bool = False
        self.invuln_timer: float = 0.0
        self.sword_charges: int = 0
        self.double_jump_enabled: bool = False
        self.magnet_active: bool = False
        self._air_jumps_used: int = 0
        self.just_double_jumped: bool = False

        # Trạng thái Mario Platformer chuyên sâu
        self.is_climbing: bool = False
        self.is_wall_sliding: bool = False
        self.wall_dir: int = 0  # -1 tường bên trái | +1 tường bên phải
        self.wall_jump_lock: float = 0.0
        self.is_ground_pounding: bool = False
        self.ground_pound_pause: float = 0.0
        self.is_sliding: bool = False
        self.slide_timer: float = 0.0
        self.drop_through_timer: float = 0.0
        self.sprint_charge: float = 0.0
        self.stomp_combo: int = 0
        self.dash_timer: float = 0.0
        self.dash_cooldown: float = 0.0
        self.dash_max_cooldown: float = gs.PLAT_DASH_COOLDOWN
        self.air_dash_used: bool = False
        self.dash_dir: int = 1
        self._dash_afterimages: list[tuple[float, float, int, float]] = []
        self.on_ice: bool = False
        self.conveyor_vx: float = 0.0
        self._down_tap_timer: float = 0.0
        self._ladder_exit_cd: float = 0.0
        self.last_safe_pos: tuple[float, float] = (self.x, self.y)

        # Trạng thái Active Skills & Địa hình tương tác
        self.phantom_mode: bool = False       # Ghost Knight: xuyên vật cản, bán trong suốt
        self.colossal_mode: bool = False      # Slime King: phóng to 2.0x (hitbox 72x116 / cúi 72x68)
        self.pending_colossal: bool = False   # Chờ thoát khe hẹp để phóng to an toàn
        self.flight_mode: bool = False        # Astro Capy: bay tự do không trọng lực
        self.zone_gravity_mult: float = 1.0   # Low-G Neon zone override
        self._support_y: int = ground_y       # Mặt đỡ động (ground_y hoặc ElevatedPlatform.y)

        skin_meta = get_skin_meta(folder)
        self.passive: dict = dict(skin_meta.get("passive", {}))
        self.trail_colors: list[Tuple[int, int, int]] = list(skin_meta.get("trail_colors", [(215, 200, 175)]))
        self.map_gravity_mult: float = 1.0
        self.map_coyote_bonus: float = 0.0
        self.map_fast_fall_mult: float = 1.0

        self.color: Tuple[int, int, int] = gs.DINO_COLOR
        self.folder: str = folder
        self.silent: bool = silent

        self.anim_frame: int = 0
        self.anim_timer: float = 0.0
        self._cur_anim: str = "idle" if self.platformer_mode else "move"
        self._aura_phase: float = 0.0

        self._coyote_timer: float = 0.0
        self._jump_buffer_timer: float = 0.0
        self._jump_held: bool = False
        self._pending_duck: bool = False
        self._fast_fall: bool = False
        self.just_landed: bool = False

        self._scale_x: float = 1.0
        self._scale_y: float = 1.0

        self._cached_rect: Optional[pygame.Rect] = None
        self._cached_rect_key: Optional[Tuple[int, int, bool, bool]] = None

        self.slash_effect_active: bool = False
        self.slash_effect_frame: int = 0
        self.slash_effect_timer: float = 0.0

    def _anim_name(self) -> str:
        if self.is_climbing:
            return "move" if abs(self.vel_y) > 10.0 else "idle"
        if self.is_jumping or not self.is_on_ground:
            return "jump"
        if self.is_ducking or self.is_sliding:
            return "bow"
        if self.platformer_mode and abs(self.vel_x) < 18.0:
            return "idle"
        return "move"

    def jump(self) -> bool:
        can_jump = self.is_on_ground or self._coyote_timer > 0.0
        if can_jump and not self.is_ducking:
            self.vel_y = gs.JUMP_VELOCITY
            self.is_jumping = True
            self.is_on_ground = False
            self._coyote_timer = 0.0
            self._jump_buffer_timer = 0.0
            self._jump_held = True
            self._fast_fall = False
            self.anim_frame = 0
            self.anim_timer = 0.0
            self._scale_x = 0.88
            self._scale_y = 1.14
            if not self.silent:
                play_sound("jump", volume=0.75)
            return True
        return False

    def apply_map_physics(self, map_cfg) -> None:
        self.map_gravity_mult = float(getattr(map_cfg, "gravity_mult", 1.0))
        self.map_coyote_bonus = float(getattr(map_cfg, "coyote_bonus_sec", 0.0))
        self.map_fast_fall_mult = float(getattr(map_cfg, "fast_fall_mult", 1.0))

    def bounce(self, velocity: float = -21.2) -> None:
        """Bật vọt siêu cao khi dẫm Nấm Lò Xo (BouncePad)."""
        self.vel_y = float(velocity)
        self.is_jumping = True
        self.is_on_ground = False
        self.is_ducking = False
        self._pending_duck = False
        self._fast_fall = False
        self._air_jumps_used = 0
        self._scale_x = 0.78
        self._scale_y = 1.24
        if not self.silent:
            play_sound("bounce_pad", volume=0.8)

    def set_support_floor(self, support_y: int | None) -> None:
        """Cập nhật mặt đỡ hiện tại (mặt đất chuẩn hoặc ElevatedPlatform trên cao)."""
        self._support_y = int(support_y) if support_y is not None else self.ground_y
        # Nếu đang đứng trên bệ cao mà vừa trượt khỏi mép bệ -> chuyển sang rơi tự do mượt mà
        if not self.is_jumping and self.y < float(self._support_y - self.height) - 2.0:
            self.is_jumping = True
            self.is_on_ground = False
            self.vel_y = 0.0
            self._coyote_timer = gs.COYOTE_TIME_SEC + self.map_coyote_bonus

    def jump_press(self) -> None:
        if not self.is_ducking and (self.is_on_ground or self._coyote_timer > 0.0):
            self.jump()
        elif self.is_jumping and self.double_jump_enabled and self._air_jumps_used < 1:
            self._air_jumps_used += 1
            self.vel_y = gs.DOUBLE_JUMP_VELOCITY
            self.is_ducking = False
            self._pending_duck = False
            self._fast_fall = False
            self._jump_held = True
            self._jump_buffer_timer = 0.0
            self.just_double_jumped = True
            self.anim_frame = 0
            self.anim_timer = 0.0
            self._scale_x = 0.84
            self._scale_y = 1.18
            if not self.silent:
                play_sound("double_jump", volume=0.78)
        else:
            self._jump_buffer_timer = gs.JUMP_BUFFER_SEC

    def jump_release(self) -> None:
        self._jump_held = False
        if self.is_jumping and self.vel_y < gs.JUMP_MIN_VELOCITY:
            self.vel_y = gs.JUMP_MIN_VELOCITY

    def duck(self, is_ducking: bool) -> None:
        if self.is_jumping:
            self._pending_duck = is_ducking
            self._fast_fall = is_ducking
            if is_ducking:
                self._jump_held = False
            return

        was_ducking = self.is_ducking
        self.is_ducking = is_ducking
        self._pending_duck = False
        self._fast_fall = False
        if is_ducking and not was_ducking:
            self._scale_x = 1.10
            self._scale_y = 0.90
            if not self.silent:
                play_sound("duck", volume=0.55)

    def set_duck(self, should_duck: bool) -> None:
        if not self.is_jumping:
            self.is_ducking = should_duck
            self._pending_duck = False
            self._fast_fall = False
        else:
            self._pending_duck = should_duck

    def trigger_shield_break(self) -> None:
        self.has_shield = False
        self.invuln_timer = gs.SHIELD_INVULN_DURATION + float(self.passive.get("invuln_bonus_sec", 0.0))
        if not self.silent:
            play_sound("shield_broken", volume=0.85)

    def start_sword_slash(self) -> None:
        self.slash_effect_active = True
        self.slash_effect_frame = 0
        self.slash_effect_timer = 0.0

    def get_slash_rect(self) -> Optional[pygame.Rect]:
        if not self.slash_effect_active:
            return None
        slash_y = int(self.y + (self.height - gs.SWORD_SLASH_HEIGHT) * 0.5 + gs.SWORD_SLASH_OFFSET_Y)
        if self.is_ducking:
            slash_y += int(self.height * 0.15)
        if self.facing >= 0:
            slash_x = int(self.x + self.width - (gs.SWORD_SLASH_WIDTH * 0.35) + gs.SWORD_SLASH_OFFSET_X)
            return pygame.Rect(
                int(self.x + 12),
                slash_y,
                (slash_x + gs.SWORD_SLASH_WIDTH) - int(self.x + 12) + 12,
                gs.SWORD_SLASH_HEIGHT + 16,
            )
        # Hướng trái: vệt kiếm vươn sang bên trái nhân vật!
        slash_left = int(self.x - gs.SWORD_SLASH_WIDTH * 0.65 - gs.SWORD_SLASH_OFFSET_X)
        right_edge = int(self.x + self.width - 12)
        return pygame.Rect(
            slash_left - 12,
            slash_y,
            max(40, right_edge - (slash_left - 12)),
            gs.SWORD_SLASH_HEIGHT + 16,
        )

    def _update_slash_effect(self, dt: float) -> None:
        if not self.slash_effect_active:
            return
        self.slash_effect_timer += dt
        while self.slash_effect_timer >= gs.SWORD_SLASH_FRAME_SPEED:
            self.slash_effect_timer -= gs.SWORD_SLASH_FRAME_SPEED
            self.slash_effect_frame += 1
            if self.slash_effect_frame >= gs.SWORD_SLASH_FRAMES:
                self.slash_effect_active = False
                self.slash_effect_frame = 0
                break

    def update(self, jump_held: bool = False, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        step = dt * gs.REF_FPS
        self.just_landed = False
        self.just_double_jumped = False
        self._aura_phase += dt * 5.0

        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self._jump_buffer_timer > 0.0:
            self._jump_buffer_timer = max(0.0, self._jump_buffer_timer - dt)

        ground_level = float(self._support_y - self.height)

        if self.flight_mode:
            # Chế độ bay tự do Astro Capybara: giữ nút Nhảy để bay lên, thả để hạ nhẹ
            self.is_jumping = True
            self.is_on_ground = False
            self.is_ducking = False
            target_vy = -7.5 if (jump_held or self._jump_held) else 4.2
            self.vel_y += (target_vy - self.vel_y) * min(1.0, dt * 10.0)
            self.y += self.vel_y * step
            self.y = max(90.0, min(ground_level, self.y))
        elif self.is_jumping:
            skin_ff = float(self.passive.get("fast_fall_mult", 1.0))
            skin_float = float(self.passive.get("jump_float_mult", 1.0))
            grav_scale = self.map_gravity_mult * self.zone_gravity_mult
            if self._fast_fall:
                gravity = gs.FAST_FALL_GRAVITY * skin_ff * self.map_fast_fall_mult
            elif (jump_held or self._jump_held) and self.vel_y < 0.0:
                gravity = gs.JUMP_HOLD_GRAVITY * skin_float * grav_scale
            else:
                gravity = gs.GRAVITY * grav_scale

            prev_vel = self.vel_y
            self.vel_y += gravity * step
            self.y += 0.5 * (prev_vel + self.vel_y) * step

            if self.y >= ground_level:
                self.y = ground_level
                self.vel_y = 0.0
                self.is_jumping = False
                self.is_on_ground = True
                self._air_jumps_used = 0
                self._fast_fall = False
                self._jump_held = False
                self._coyote_timer = (
                    gs.COYOTE_TIME_SEC
                    + float(self.passive.get("coyote_bonus_sec", 0.0))
                    + self.map_coyote_bonus
                )
                self.just_landed = True
                self._scale_x = 1.14
                self._scale_y = 0.86

                if self._pending_duck:
                    self.is_ducking = True
                    self._pending_duck = False
                elif self._jump_buffer_timer > 0.0:
                    self.jump()
        else:
            self.is_on_ground = True
            self.y = ground_level
            if self._coyote_timer > 0.0:
                self._coyote_timer = max(0.0, self._coyote_timer - dt)
            if self._jump_buffer_timer > 0.0 and not self.is_ducking:
                self.jump()

        lerp = min(1.0, dt * 14.0)
        self._scale_x += (1.0 - self._scale_x) * lerp
        self._scale_y += (1.0 - self._scale_y) * lerp

        anim = self._anim_name()
        if anim != self._cur_anim:
            self._cur_anim = anim
            self.anim_frame = 0
            self.anim_timer = 0.0
        else:
            self.anim_timer += dt
            frame_dur = _ANIM_SPEED_SEC.get(anim, 0.1)
            if self.anim_timer >= frame_dur:
                self.anim_timer -= frame_dur
                self.anim_frame = (self.anim_frame + 1) % _ANIM_FRAMES.get(anim, 1)

        self._update_slash_effect(dt)

    # ==================== MARIO 2D ACTION-PLATFORMER PHYSICS ====================

    @property
    def scale(self) -> float:
        return gs.PLAT_BIG_SCALE if self.colossal_mode else 1.0

    def _hitbox_size(self, ducking: Optional[bool] = None) -> tuple[int, int]:
        from src.sim.constants import compute_hitbox_size
        is_d = (self.is_ducking or self.is_sliding) if ducking is None else ducking
        return compute_hitbox_size(self.colossal_mode, is_d)

    def _sync_from_hitbox(self, hb_left: float, hb_bottom: float) -> None:
        w, _ = self._hitbox_size()
        self.x = hb_left - (self.width - w) * 0.5
        self.y = hb_bottom - self.height
        self._cached_rect = None

    def _can_stand_up(self, tilemap) -> bool:
        w, h_stand = self._hitbox_size(False)
        left = int(round(self.x + (self.width - w) * 0.5))
        bottom = int(round(self.y + self.height))
        stand_rect = pygame.Rect(left, bottom - h_stand, w, h_stand)
        return len(tilemap.query_solid_tiles(stand_rect)) == 0

    def _is_rect_clear(self, rect: pygame.Rect, tilemap) -> bool:
        if rect.left < 2 or rect.right > tilemap.pixel_width - 2:
            return False
        return len(tilemap.query_solid_tiles(rect)) == 0

    def unstick_from_solids(self, tilemap, max_radius: int = 96) -> bool:
        """Đẩy nhân vật ra vị trí trống gần nhất nếu bị kẹt trong tile rắn (ví dụ khi đổi kích cỡ)."""
        if tilemap is None:
            return True
        cur = self.get_rect()
        if self._is_rect_clear(cur, tilemap):
            return True
        for r in range(4, max_radius + 1, 4):
            for dx, dy in ((0, -r), (-r, 0), (r, 0), (-r, -r), (r, -r), (0, r), (-r, r), (r, r)):
                cand = cur.move(dx, dy)
                if self._is_rect_clear(cand, tilemap):
                    self._sync_from_hitbox(float(cand.left), float(cand.bottom))
                    return True
        return False

    def set_colossal_mode(self, enabled: bool, tilemap=None) -> bool:
        """Chuyển đổi an toàn giữa kích cỡ nhỏ (1.0x) và to (2.0x), không bao giờ kẹt trong tường."""
        from src.sim.constants import compute_hitbox_size

        self._cached_rect = None
        if enabled:
            if self.colossal_mode:
                self.pending_colossal = False
                return True
            if tilemap is None:
                self.colossal_mode = True
                self.pending_colossal = False
                return True
            w, h = compute_hitbox_size(True, self.is_ducking or self.is_sliding)
            cx = self.x + self.width * 0.5
            bottom = self.y + self.height
            target = pygame.Rect(int(round(cx - w * 0.5)), int(round(bottom - h)), w, h)
            if self._is_rect_clear(target, tilemap):
                self.colossal_mode = True
                self.pending_colossal = False
                self._cached_rect = None
                return True
            for r in range(4, 97, 4):
                for dx, dy in ((0, -r), (-r, 0), (r, 0), (-r, -r), (r, -r), (0, r), (-r, r), (r, r)):
                    cand = target.move(dx, dy)
                    if self._is_rect_clear(cand, tilemap):
                        self.colossal_mode = True
                        self.pending_colossal = False
                        self._sync_from_hitbox(float(cand.left), float(cand.bottom))
                        return True
            # Khe quá hẹp -> trì hoãn phóng to tới khi thoát ra ngoài!
            self.pending_colossal = True
            return False

        self.pending_colossal = False
        self.colossal_mode = False
        self._cached_rect = None
        self.unstick_from_solids(tilemap)
        return True

    def trigger_stomp_bounce(self, jump_held: bool = False) -> None:
        """Bật nảy lên sau khi dẫm đầu quái hoặc Boss (giữ phím nhảy để bật siêu cao!)."""
        self.is_ground_pounding = False
        self.ground_pound_pause = 0.0
        self.vel_y = gs.PLAT_STOMP_HIGH_VY if jump_held else gs.PLAT_STOMP_BOUNCE_VY
        self.is_jumping = True
        self.is_on_ground = False
        self._air_jumps_used = 0
        self._scale_x = 0.82
        self._scale_y = 1.22

    def trigger_platformer_bounce(self, vel_y: float = -960.0) -> None:
        """Bật siêu cao trên Nấm Lò Xo (BouncePad) trong thế giới Platformer."""
        self.is_ground_pounding = False
        self.ground_pound_pause = 0.0
        self.is_climbing = False
        self.vel_y = float(vel_y)
        self.is_jumping = True
        self.is_on_ground = False
        self._air_jumps_used = 0
        self._scale_x = 0.78
        self._scale_y = 1.26

    def step_platformer(
        self,
        inp: PlatformerInput,
        tilemap,
        moving_platforms: list | None = None,
        crumbling_platforms: list | None = None,
        warp_pipes: list | None = None,
        dt: float = 1.0 / 60.0,
    ) -> PlatformerStepEvents:
        """
        Mô phỏng 1 bước vật lý chuẩn Mario 2D Platformer (Delta-Time):
        - Chạy Trái/Phải có gia tốc, phanh, trượt băng, Sprint tự tăng đà & Crouch-Slide
        - Nhảy biến thiên độ cao, Apex Hang-Time, Coyote Time, Jump Buffer, Corner Correction
        - Trượt tường & Bật tường (Wall-Slide / Wall-Jump)
        - Leo thang Lên/Xuống (Ladder) & Bay 4 hướng (Cosmic Flight)
        - Bệ 1 chiều & Tụt xuyên bệ (Down + Jump hoặc nhấn đúp Down)
        - Đập đất (Ground Pound) phá gạch & dẫm 2x
        """
        from src.entities.level_tiles import TileType

        dt = max(0.0, min(dt, gs.MAX_DT))
        ev = PlatformerStepEvents()
        self.platformer_mode = True
        self.just_landed = False
        self.just_double_jumped = False
        self._aura_phase += dt * 5.0

        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self._jump_buffer_timer > 0.0:
            self._jump_buffer_timer = max(0.0, self._jump_buffer_timer - dt)
        if self.wall_jump_lock > 0.0:
            self.wall_jump_lock = max(0.0, self.wall_jump_lock - dt)
        if self.drop_through_timer > 0.0:
            self.drop_through_timer = max(0.0, self.drop_through_timer - dt)
        if self._down_tap_timer > 0.0:
            self._down_tap_timer = max(0.0, self._down_tap_timer - dt)
        if self._ladder_exit_cd > 0.0:
            self._ladder_exit_cd = max(0.0, self._ladder_exit_cd - dt)
        if self.slide_timer > 0.0:
            self.slide_timer = max(0.0, self.slide_timer - dt)
            if self.slide_timer <= 0.0:
                self.is_sliding = False

        # Thử hoàn tất phóng to đang trì hoãn nếu nhân vật đã rời khỏi khe hẹp
        if self.pending_colossal and not self.colossal_mode:
            self.set_colossal_mode(True, tilemap)

        # Bắt sự kiện nhấn nhảy vào Jump Buffer ngay từ đầu
        if inp.jump_pressed:
            self._jump_buffer_timer = gs.JUMP_BUFFER_SEC

        # Nhấn đúp Xuống -> Tụt xuyên bệ 1 chiều mượt mà
        if inp.down_pressed and self.is_on_ground and not self.is_climbing:
            if self._down_tap_timer > 0.0:
                self.drop_through_timer = gs.PLAT_DROP_THROUGH_SEC
                self._down_tap_timer = 0.0
            else:
                self._down_tap_timer = 0.26

        # Cập nhật hồi chiêu Lướt Gió (Dino Dash) & vệt bóng mờ
        if self.dash_cooldown > 0.0:
            self.dash_cooldown = max(0.0, self.dash_cooldown - dt)
        if self.is_on_ground or self.is_wall_sliding:
            self.air_dash_used = False
        if self._dash_afterimages:
            self._dash_afterimages = [
                (ax, ay, af, t_rem - dt) for (ax, ay, af, t_rem) in self._dash_afterimages if t_rem - dt > 0.0
            ]

        # Kích hoạt Dino Dash / Air-Dash (Shift / L / bấm đúp Trái-Phải)
        if inp.dash_pressed and self.dash_timer <= 0.0 and self.dash_cooldown <= 0.0 and not self.is_climbing:
            can_dash = self.is_on_ground or (not self.air_dash_used)
            if can_dash:
                self.dash_dir = (1 if inp.move_x > 0 else (-1 if inp.move_x < 0 else self.facing))
                self.facing = self.dash_dir
                self.dash_timer = gs.PLAT_DASH_DURATION
                self.dash_max_cooldown = max(0.75, float(inp.dash_cooldown_sec))
                self.dash_cooldown = self.dash_max_cooldown
                if not self.is_on_ground:
                    self.air_dash_used = True
                self.is_ground_pounding = False
                self.is_wall_sliding = False
                self.vel_x = gs.PLAT_DASH_SPEED * self.dash_dir
                self.vel_y = 0.0
                self._scale_x = 1.28
                self._scale_y = 0.76
                ev.dashed = True
                if not self.silent:
                    play_sound("double_jump", volume=0.72)

        if self.dash_timer > 0.0:
            self.dash_timer = max(0.0, self.dash_timer - dt)
            self.vel_x = gs.PLAT_DASH_SPEED * self.dash_dir
            self.vel_y = 0.0
            self._dash_afterimages.append((self.x, self.y, self.facing, 0.20))
            if len(self._dash_afterimages) > 8:
                self._dash_afterimages.pop(0)
            self._resolve_platformer_movement(
                tilemap, moving_platforms or [], crumbling_platforms or [], warp_pipes or [], dt, ev, allow_oneway=True
            )
            if self.dash_timer <= 0.0:
                self.vel_x = gs.PLAT_MAX_RUN_SPEED * 0.95 * self.dash_dir
            self._update_platformer_anim_and_scale(dt)
            return ev

        # Chế độ bay tự do 4 hướng (Astro Capy Cosmic Flight!)
        if self.flight_mode:
            self.is_climbing = False
            self.is_ground_pounding = False
            self.is_wall_sliding = False
            self.is_ducking = False
            self.is_sliding = False
            self.is_on_ground = False
            self.is_jumping = True
            if inp.move_x != 0:
                self.facing = 1 if inp.move_x > 0 else -1
            target_vx = inp.move_x * gs.PLAT_FLIGHT_SPEED * inp.speed_mult
            fy_dir = inp.move_y
            if inp.jump_held and fy_dir == 0:
                fy_dir = -1
            target_vy = fy_dir * gs.PLAT_FLIGHT_SPEED
            self.vel_x += (target_vx - self.vel_x) * min(1.0, dt * 12.0)
            self.vel_y += (target_vy - self.vel_y) * min(1.0, dt * 12.0)
            self._resolve_platformer_movement(
                tilemap, moving_platforms or [], crumbling_platforms or [], warp_pipes or [], dt, ev, allow_oneway=False
            )
            self._update_platformer_anim_and_scale(dt)
            return ev

        # Kiểm tra bám Thang / Dây leo (Lên / Xuống)
        cur_rect = self.get_rect()
        on_ladder, ladder_cx = tilemap.is_overlapping_ladder(cur_rect)
        if not self.is_climbing and on_ladder and self._ladder_exit_cd <= 0.0:
            if inp.move_y < 0 or (inp.move_y > 0 and not self.is_on_ground):
                self.is_climbing = True
                self.is_ground_pounding = False
                self.is_wall_sliding = False
                self.is_ducking = False
                self.is_sliding = False
                self.vel_x = 0.0
                self.vel_y = 0.0
                self._air_jumps_used = 0
                w, _ = self._hitbox_size(False)
                self._sync_from_hitbox(ladder_cx - w * 0.5, self.y + self.height)
            elif inp.move_y > 0 and self.is_on_ground:
                # Đứng ngay trên đỉnh thang & ấn Xuống -> tụt xuống leo thang!
                below_probe = cur_rect.move(0, 14)
                has_below, below_cx = tilemap.is_overlapping_ladder(below_probe)
                if has_below:
                    self.is_climbing = True
                    self.is_on_ground = False
                    self.drop_through_timer = gs.PLAT_DROP_THROUGH_SEC
                    self.vel_x = 0.0
                    self.vel_y = gs.PLAT_CLIMB_SPEED * 0.6
                    w, _ = self._hitbox_size(False)
                    self._sync_from_hitbox(below_cx - w * 0.5, self.y + self.height + 8)

        if self.is_climbing:
            if inp.move_x != 0:
                self.facing = 1 if inp.move_x > 0 else -1
            self.vel_x = inp.move_x * (gs.PLAT_CLIMB_SPEED * 0.55)
            self.vel_y = inp.move_y * gs.PLAT_CLIMB_SPEED
            if inp.jump_pressed:
                # Nhảy vọt khỏi thang!
                self.is_climbing = False
                self._ladder_exit_cd = 0.22
                self._jump_buffer_timer = 0.0
                self.vel_y = gs.PLAT_JUMP_SPEED * 0.92
                self.is_jumping = True
                self.is_on_ground = False
                if not self.silent:
                    play_sound("jump", volume=0.72)
            else:
                self._resolve_platformer_movement(
                    tilemap, moving_platforms or [], crumbling_platforms or [], warp_pipes or [], dt, ev, allow_oneway=False
                )
                still_on, _ = tilemap.is_overlapping_ladder(self.get_rect())
                if not still_on:
                    self.is_climbing = False
                    self._coyote_timer = gs.COYOTE_TIME_SEC
                self._update_platformer_anim_and_scale(dt)
                return ev

        # Ground Pound (Đập đất kiểu Mario khi nhấn Xuống trên không!)
        if not self.is_on_ground and not self.is_ground_pounding and inp.down_pressed and not self.is_wall_sliding:
            self.is_ground_pounding = True
            self.ground_pound_pause = gs.PLAT_GROUND_POUND_PAUSE
            self.vel_x *= 0.2
            self.vel_y = 0.0
            self.is_ducking = False
            self._scale_x = 1.24
            self._scale_y = 0.78

        if self.is_ground_pounding:
            self.vel_x *= max(0.0, 1.0 - dt * 10.0)
            if self.ground_pound_pause > 0.0:
                self.ground_pound_pause = max(0.0, self.ground_pound_pause - dt)
                self.vel_y = 0.0
            else:
                self.vel_y = gs.PLAT_GROUND_POUND_VY
            self._resolve_platformer_movement(
                tilemap, moving_platforms or [], crumbling_platforms or [], warp_pipes or [], dt, ev, allow_oneway=False
            )
            if self.is_on_ground:
                self.is_ground_pounding = False
                ev.landed_from_pound = True
                self._scale_x = 1.32
                self._scale_y = 0.70
                if not self.silent:
                    play_sound("ground_pound", volume=0.8)
            self._update_platformer_anim_and_scale(dt)
            return ev

        # Xử lý Cúi & Trượt gầm (Crouch & Slide) trên mặt đất
        want_duck = self.is_on_ground and inp.move_y > 0
        if want_duck:
            if not self.is_ducking and not self.is_sliding and abs(self.vel_x) >= gs.PLAT_MAX_RUN_SPEED * 0.72:
                self.is_sliding = True
                self.slide_timer = gs.PLAT_SLIDE_DURATION
                self.vel_x = gs.PLAT_SLIDE_SPEED * (1 if self.vel_x >= 0 else -1)
                self._scale_x = 1.18
                self._scale_y = 0.82
                if not self.silent:
                    play_sound("duck", volume=0.6)
            self.is_ducking = True
        elif self.is_ducking:
            # Không cho đứng dậy nếu trần hầm 1 ô đang chặn ngay trên đầu!
            if self._can_stand_up(tilemap):
                self.is_ducking = False
                self.is_sliding = False
                self.slide_timer = 0.0

        # Tụt xuống xuyên bệ 1 chiều khi giữ Xuống + bấm Nhảy!
        if self.is_on_ground and inp.move_y > 0 and inp.jump_pressed:
            self.drop_through_timer = gs.PLAT_DROP_THROUGH_SEC
            self._jump_buffer_timer = 0.0
            self.is_on_ground = False
            self.is_jumping = True
            self.y += 4.0
            self.vel_y = 110.0

        # Điều khiển tốc độ ngang Trái / Phải (gia tốc, ma sát băng, thắng gấp & Sprint tự tăng đà)
        eff_move_x = 0 if self.wall_jump_lock > 0.0 else inp.move_x
        if eff_move_x != 0 and not self.is_sliding:
            self.facing = 1 if eff_move_x > 0 else -1

        if self.is_on_ground and eff_move_x != 0 and not self.is_ducking and abs(self.vel_x) > gs.PLAT_MAX_RUN_SPEED * 0.65:
            self.sprint_charge = min(gs.PLAT_SPRINT_CHARGE_SEC, self.sprint_charge + dt)
        elif eff_move_x == 0 or (self.is_on_ground and self.is_ducking):
            self.sprint_charge = max(0.0, self.sprint_charge - dt * 2.4)

        sprint_ratio = self.sprint_charge / max(0.01, gs.PLAT_SPRINT_CHARGE_SEC)
        max_spd = (gs.PLAT_MAX_RUN_SPEED + (gs.PLAT_SPRINT_SPEED - gs.PLAT_MAX_RUN_SPEED) * sprint_ratio) * inp.speed_mult
        if self.is_ducking and not self.is_sliding:
            max_spd *= 0.35

        fric_mult = gs.PLAT_ICE_FRICTION_MULT if self.on_ice else 1.0
        if self.is_sliding:
            decel = gs.PLAT_GROUND_DECEL * 0.55 * fric_mult * dt
            if abs(self.vel_x) <= decel:
                self.vel_x = 0.0
            else:
                self.vel_x -= math.copysign(decel, self.vel_x)
        elif eff_move_x != 0:
            target_vx = eff_move_x * max_spd
            if self.is_on_ground:
                reversing = (self.vel_x * eff_move_x < -45.0)
                accel = (gs.PLAT_SKID_DECEL if reversing else gs.PLAT_GROUND_ACCEL) * fric_mult
                if reversing and abs(self.vel_x) > 170.0:
                    ev.skidded = True
            else:
                accel = gs.PLAT_AIR_ACCEL
            diff = target_vx - self.vel_x
            step_vx = max(-accel * dt, min(accel * dt, diff))
            self.vel_x += step_vx
        else:
            if self.is_on_ground:
                decel = gs.PLAT_GROUND_DECEL * fric_mult * dt
                if abs(self.vel_x) <= decel:
                    self.vel_x = 0.0
                else:
                    self.vel_x -= math.copysign(decel, self.vel_x)
            else:
                drag = gs.PLAT_AIR_DRAG * dt
                if abs(self.vel_x) <= drag:
                    self.vel_x = 0.0
                else:
                    self.vel_x -= math.copysign(drag, self.vel_x)

        # Áp gió đẩy ngang (Sa Mạc) & băng chuyền (Cyber)
        if inp.wind_vx != 0.0:
            self.vel_x += inp.wind_vx * dt

        # Xử lý Nhảy (Mặt đất / Coyote / Bật tường Wall-Jump / Nhảy Kép Double Jump)
        if self._jump_buffer_timer > 0.0:
            can_ground_jump = self.is_on_ground or self._coyote_timer > 0.0
            if can_ground_jump and (not self.is_ducking or self._can_stand_up(tilemap)):
                self.is_ducking = False
                self.is_sliding = False
                sprint_bonus = 1.07 if sprint_ratio > 0.85 else 1.0
                self.vel_y = gs.PLAT_JUMP_SPEED * sprint_bonus
                self.is_jumping = True
                self.is_on_ground = False
                self._coyote_timer = 0.0
                self._jump_buffer_timer = 0.0
                self._jump_held = True
                self._scale_x = 0.84
                self._scale_y = 1.18
                if not self.silent:
                    play_sound("jump", volume=0.75)
            elif self.is_wall_sliding and self.wall_dir != 0:
                # Bật tường (Wall-Jump) chéo mạnh ngược hướng tường!
                kick_dir = -self.wall_dir
                self.facing = kick_dir
                self.vel_x = gs.PLAT_WALL_JUMP_VX * kick_dir
                self.vel_y = gs.PLAT_WALL_JUMP_VY
                self.wall_jump_lock = gs.PLAT_WALL_JUMP_LOCK_SEC
                self.is_wall_sliding = False
                self.is_jumping = True
                self.is_on_ground = False
                self._jump_buffer_timer = 0.0
                self._jump_held = True
                self._scale_x = 0.82
                self._scale_y = 1.20
                ev.wall_jumped = True
                if not self.silent:
                    play_sound("wall_jump", volume=0.78)
            elif (not self.is_on_ground) and self.double_jump_enabled and self._air_jumps_used < 1:
                self._air_jumps_used += 1
                self.vel_y = gs.PLAT_DOUBLE_JUMP_SPEED
                self.is_ducking = False
                self.is_jumping = True
                self._jump_buffer_timer = 0.0
                self._jump_held = True
                self.just_double_jumped = True
                ev.double_jumped = True
                self._scale_x = 0.82
                self._scale_y = 1.20
                if not self.silent:
                    play_sound("double_jump", volume=0.78)

        # Nhả phím nhảy sớm -> cắt vòng cung mượt (Variable Jump Height!)
        if inp.jump_released:
            self._jump_held = False
            if self.vel_y < gs.PLAT_JUMP_CUT_SPEED:
                self.vel_y = gs.PLAT_JUMP_CUT_SPEED

        # Trọng lực thông minh: Jump Hold + Apex Hang-Time + Wall-Slide!
        grav_scale = self.map_gravity_mult * self.zone_gravity_mult
        skin_float = float(self.passive.get("jump_float_mult", 1.0))
        if abs(self.vel_y) < gs.PLAT_APEX_VY_THRESHOLD and not self.is_on_ground:
            gravity = gs.PLAT_GRAVITY * gs.PLAT_APEX_GRAVITY_MULT * grav_scale
        elif (inp.jump_held or self._jump_held) and self.vel_y < 0.0:
            gravity = gs.PLAT_JUMP_HOLD_GRAVITY * skin_float * grav_scale
        else:
            gravity = gs.PLAT_GRAVITY * grav_scale

        self.vel_y = min(gs.PLAT_MAX_FALL_SPEED, self.vel_y + gravity * dt)
        if self.is_wall_sliding and self.vel_y > gs.PLAT_WALL_SLIDE_MAX_VY:
            self.vel_y = gs.PLAT_WALL_SLIDE_MAX_VY

        was_on_ground = self.is_on_ground
        self._resolve_platformer_movement(
            tilemap, moving_platforms or [], crumbling_platforms or [], warp_pipes or [], dt, ev, allow_oneway=(self.drop_through_timer <= 0.0)
        )

        # Cập nhật Wall-Slide (áp sát tường khi đang rơi + giữ phím về phía tường)
        if not self.is_on_ground and self.vel_y > 20.0 and self.wall_dir != 0 and inp.move_x == self.wall_dir:
            self.is_wall_sliding = True
        else:
            self.is_wall_sliding = False

        # Coyote time khi vừa rời khỏi mép bệ
        if was_on_ground and not self.is_on_ground and self.vel_y >= 0.0:
            self._coyote_timer = (
                gs.COYOTE_TIME_SEC
                + float(self.passive.get("coyote_bonus_sec", 0.0))
                + self.map_coyote_bonus
            )
        elif self.is_on_ground:
            self._coyote_timer = (
                gs.COYOTE_TIME_SEC
                + float(self.passive.get("coyote_bonus_sec", 0.0))
                + self.map_coyote_bonus
            )
            self._air_jumps_used = 0
            self.stomp_combo = 0
            if not was_on_ground:
                self.just_landed = True
                ev.landed = True
                self._scale_x = 1.16
                self._scale_y = 0.84
        elif self._coyote_timer > 0.0:
            self._coyote_timer = max(0.0, self._coyote_timer - dt)

        self._update_platformer_anim_and_scale(dt)
        return ev

    def _resolve_platformer_movement(
        self,
        tilemap,
        moving_platforms: list,
        crumbling_platforms: list,
        warp_pipes: list,
        dt: float,
        ev: PlatformerStepEvents,
        allow_oneway: bool = True,
    ) -> None:
        from src.entities.level_tiles import TileType

        w, h = self._hitbox_size()
        hb_left = self.x + (self.width - w) * 0.5
        hb_bottom = self.y + self.height

        # 1. Trục X (cộng thêm băng chuyền nếu đang đứng trên Conveyor)
        total_vx = self.vel_x + (self.conveyor_vx if self.is_on_ground else 0.0)
        hb_left += total_vx * dt
        self.wall_dir = 0

        rect = pygame.Rect(int(round(hb_left)), int(round(hb_bottom - h)), w, h)
        solid_rects: list[pygame.Rect] = [trect for _, _, _, trect in tilemap.query_solid_tiles(rect)]
        for pipe in warp_pipes:
            pr = pipe.get_rect()
            if rect.colliderect(pr):
                solid_rects.append(pr)

        for srect in solid_rects:
            if not rect.colliderect(srect):
                continue
            if total_vx > 0.0:
                hb_left = float(srect.left - w)
                self.vel_x = 0.0
                self.wall_dir = 1
            elif total_vx < 0.0:
                hb_left = float(srect.right)
                self.vel_x = 0.0
                self.wall_dir = -1
            rect = pygame.Rect(int(round(hb_left)), int(round(hb_bottom - h)), w, h)

        # Kiểm tra áp sát tường 2px mỗi bên cho Wall-Slide mượt ngay cả khi vx đã về 0
        if self.wall_dir == 0 and not self.is_on_ground:
            right_probe = rect.move(2, 0)
            left_probe = rect.move(-2, 0)
            if tilemap.query_solid_tiles(right_probe):
                self.wall_dir = 1
            elif tilemap.query_solid_tiles(left_probe):
                self.wall_dir = -1

        # Giữ trong biên ngang thế giới
        if hb_left < 2.0:
            hb_left = 2.0
            self.vel_x = max(0.0, self.vel_x)
        elif hb_left + w > tilemap.pixel_width - 2:
            hb_left = float(tilemap.pixel_width - 2 - w)
            self.vel_x = min(0.0, self.vel_x)

        # 2. Trục Y
        prev_bottom = hb_bottom
        hb_bottom += self.vel_y * dt
        self.is_on_ground = False
        self.on_ice = False
        self.conveyor_vx = 0.0

        rect = pygame.Rect(int(round(hb_left)), int(round(hb_bottom - h)), w, h)

        # Va chạm ô rắn + Corner Correction (lách mép gạch đầu kiểu Mario/Celeste!)
        solid_tiles = tilemap.query_solid_tiles(rect)
        if self.vel_y < 0.0 and len(solid_tiles) == 1:
            _, _, _, trect = solid_tiles[0]
            overlap_left = rect.right - trect.left
            overlap_right = trect.right - rect.left
            if 0 < overlap_left <= gs.PLAT_CORNER_NUDGE_PX:
                nudged = rect.move(-overlap_left, 0)
                if not tilemap.query_solid_tiles(nudged):
                    hb_left -= overlap_left
                    rect = nudged
                    solid_tiles = []
            elif 0 < overlap_right <= gs.PLAT_CORNER_NUDGE_PX:
                nudged = rect.move(overlap_right, 0)
                if not tilemap.query_solid_tiles(nudged):
                    hb_left += overlap_right
                    rect = nudged
                    solid_tiles = []

        if self.vel_y >= 0.0:
            # Ground Pound: đập tan gạch BRICK ngay bên dưới chân!
            if self.is_ground_pounding:
                for c, r, tt, trect in list(solid_tiles):
                    if tt == TileType.BRICK and prev_bottom <= trect.top + 18:
                        if tilemap.smash_brick_at(c, r):
                            ev.smashed_bricks.append((c, r))
                solid_tiles = tilemap.query_solid_tiles(rect)

            for c, r, tt, trect in solid_tiles:
                if rect.colliderect(trect):
                    hb_bottom = float(trect.top)
                    self.vel_y = 0.0
                    self.is_on_ground = True
                    self.is_jumping = False
                    if tt == TileType.ICE:
                        self.on_ice = True
                    elif tt == TileType.CONVEYOR_R:
                        self.conveyor_vx = 135.0
                    elif tt == TileType.CONVEYOR_L:
                        self.conveyor_vx = -135.0
                    # Ghi nhận bệ rắn an toàn gần nhất (trừ băng chuyền/mép cực sát)
                    if tt in (TileType.SOLID, TileType.ICE, TileType.USED_BLOCK):
                        self.last_safe_pos = (hb_left - (self.width - w) * 0.5, hb_bottom - self.height)
                    rect = pygame.Rect(int(round(hb_left)), int(round(hb_bottom - h)), w, h)

            # Đứng trên miệng Ống WarpPipe
            for pipe in warp_pipes:
                pr = pipe.get_rect()
                if rect.colliderect(pr) and prev_bottom <= pr.top + 16:
                    hb_bottom = float(pr.top)
                    self.vel_y = 0.0
                    self.is_on_ground = True
                    self.is_jumping = False
                    self.last_safe_pos = (hb_left - (self.width - w) * 0.5, hb_bottom - self.height)
                    rect = pygame.Rect(int(round(hb_left)), int(round(hb_bottom - h)), w, h)

            # Bệ 1 chiều (One-Way)
            if allow_oneway and not self.is_on_ground:
                for _, _, orect in tilemap.query_oneway_tiles(rect):
                    if prev_bottom <= orect.top + 12 and hb_bottom >= orect.top:
                        hb_bottom = float(orect.top)
                        self.vel_y = 0.0
                        self.is_on_ground = True
                        self.is_jumping = False
                        rect = pygame.Rect(int(round(hb_left)), int(round(hb_bottom - h)), w, h)
                        break

            # Bệ di chuyển (MovingPlatform) — tự động kéo Dino theo (dx, dy)!
            if allow_oneway and not self.is_on_ground:
                for mp in moving_platforms:
                    mrect = mp.get_rect()
                    if rect.right > mrect.left + 4 and rect.left < mrect.right - 4:
                        if prev_bottom <= mrect.top + 16 and hb_bottom >= mrect.top - 4:
                            hb_left += mp.dx
                            hb_bottom = float(mrect.top)
                            self.vel_y = 0.0
                            self.is_on_ground = True
                            self.is_jumping = False
                            rect = pygame.Rect(int(round(hb_left)), int(round(hb_bottom - h)), w, h)
                            break

            # Cầu sập (CrumblingPlatform)
            if allow_oneway and not self.is_on_ground:
                for cp in crumbling_platforms:
                    if not cp.is_solid_now():
                        continue
                    crect = cp.get_rect()
                    if rect.right > crect.left + 4 and rect.left < crect.right - 4:
                        if prev_bottom <= crect.top + 14 and hb_bottom >= crect.top - 2:
                            hb_bottom = float(crect.top)
                            self.vel_y = 0.0
                            self.is_on_ground = True
                            self.is_jumping = False
                            cp.trigger_step()
                            ev.stepped_crumble.append(cp)
                            break
        else:
            # Đang bay lên (vel_y < 0) -> Húc đầu vào gạch ? hoặc Brick từ bên dưới!
            if solid_tiles:
                # Ưu tiên ô gần tâm đầu Dino nhất (chuẩn Mario: không kích hoạt cùng lúc 2 khối)
                dino_cx = hb_left + w * 0.5
                best = min(solid_tiles, key=lambda item: abs(item[3].centerx - dino_cx))
                c, r, tt, trect = best
                hb_bottom = float(trect.bottom + h)
                self.vel_y = 60.0
                if tt in (TileType.QUESTION, TileType.QUESTION_MULTI, TileType.BRICK):
                    ev.bumped_blocks.append((c, r))

        self._sync_from_hitbox(hb_left, hb_bottom)

    def _update_platformer_anim_and_scale(self, dt: float) -> None:
        lerp = min(1.0, dt * 14.0)
        self._scale_x += (1.0 - self._scale_x) * lerp
        self._scale_y += (1.0 - self._scale_y) * lerp

        anim = self._anim_name()
        if anim != self._cur_anim:
            self._cur_anim = anim
            self.anim_frame = 0
            self.anim_timer = 0.0
        else:
            self.anim_timer += dt
            speed_scale = 1.35 if (anim == "move" and abs(self.vel_x) > gs.PLAT_MAX_RUN_SPEED * 0.95) else 1.0
            frame_dur = _ANIM_SPEED_SEC.get(anim, 0.1) / speed_scale
            if self.anim_timer >= frame_dur:
                self.anim_timer -= frame_dur
                self.anim_frame = (self.anim_frame + 1) % _ANIM_FRAMES.get(anim, 1)

        self._update_slash_effect(dt)

    def get_rect(self) -> pygame.Rect:
        duck_flag = self.is_ducking or self.is_sliding
        key = (int(round(self.x)), int(round(self.y)), duck_flag, self.platformer_mode, self.colossal_mode)
        if self._cached_rect is not None and self._cached_rect_key == key:
            return self._cached_rect

        if self.platformer_mode:
            w, h = self._hitbox_size(duck_flag)
            rect = pygame.Rect(
                int(round(self.x + (self.width - w) * 0.5)),
                int(round(self.y + self.height - h)),
                w,
                h,
            )
            self._cached_rect = rect
            self._cached_rect_key = key
            return rect

        rect = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        if self.is_ducking:
            trim_left, trim_right = 8, 8
            trim_top = int(self.height * 0.44)
        else:
            trim_left, trim_right = 15, 15
            trim_top = 12

        rect.x += trim_left
        rect.width -= (trim_left + trim_right)
        rect.y += trim_top
        rect.height -= trim_top

        self._cached_rect = rect
        self._cached_rect_key = key
        return rect

    def _get_current_frame(self) -> Optional[pygame.Surface]:
        anim = self._anim_name()
        num_frames = _ANIM_FRAMES.get(anim, 1)
        if anim == "bow":
            target_w = int(self.width * 1.08)
            target_h = int(self.height * 0.72)
        else:
            target_w = self.width
            target_h = self.height

        frames = get_character_sheet(
            self.folder, anim, num_frames, target_w, target_h, flip_x=(self.facing < 0)
        )
        if not frames:
            return None
        return frames[min(self.anim_frame, len(frames) - 1)]

    def _get_frame_draw_pos(self, frame: pygame.Surface) -> Tuple[int, int]:
        return int(self.x), int(self.y + (self.height - frame.get_height()))

    def get_mask_info(self):
        frame = self._get_current_frame()
        if frame is not None:
            dx, dy = self._get_frame_draw_pos(frame)
            return get_surface_mask(frame), dx, dy
        return None, int(self.x), int(self.y)

    def draw(
        self,
        screen: pygame.Surface,
        camera_offset: tuple[int, int] = (0, 0),
        shadow_floor_y: Optional[int] = None,
        alpha: int = 255,
    ) -> None:
        ox, oy = int(round(camera_offset[0])), int(round(camera_offset[1]))
        hb = self.get_rect()
        scale_val = self.scale
        floor_y = shadow_floor_y if shadow_floor_y is not None else (int(round(self.y + self.height)) if self.platformer_mode else self.ground_y)
        altitude = max(0.0, float(floor_y - hb.bottom))
        if altitude < 220.0:
            shadow_scale = max(0.35, 1.0 - altitude / 240.0)
            sw = int(round(50 * scale_val * shadow_scale))
            sh = max(6, int(round(10 * shadow_scale)))
            sx = int(round(hb.centerx - sw * 0.5 - ox))
            sy = int(round(floor_y - 6 - oy))
            pygame.draw.ellipse(screen, (25, 22, 32), (sx, sy, sw, sh))

        # Vẽ vệt bóng mờ sau lưng khi Lướt Gió (Dino Dash afterimages!)
        if self._dash_afterimages:
            base_fr = self._get_current_frame()
            if base_fr is not None:
                for ax, ay, af, rem in self._dash_afterimages:
                    ghost = pygame.transform.flip(base_fr, (af < 0) != (self.facing < 0), False)
                    ghost = ghost.copy()
                    ghost.set_alpha(int(max(20, min(145, (rem / 0.20) * 145))))
                    gx = int(round(ax + (self.width - ghost.get_width()) * 0.5 - ox))
                    gy = int(round(ay + (self.height - ghost.get_height()) - oy))
                    screen.blit(ghost, (gx, gy))

        if self.invuln_timer > 0.0 and int(self.invuln_timer * 18) % 2 == 0:
            return

        # Vòng hiệu ứng (Khiên / Nam châm / Đôi cánh) CHỈ là hình ảnh, KHÔNG phải hitbox!
        cx = int(round(hb.centerx - ox))
        cy = int(round(hb.centery - oy))
        if self.magnet_active:
            mag_pulse = int((self._aura_phase * 10) % 16)
            pygame.draw.circle(screen, (255, 200, 70), (cx, cy), int(hb.w * 0.85) + mag_pulse // 2, 2)
        if self.double_jump_enabled and self._air_jumps_used == 0:
            wing_bob = int(math.sin(self._aura_phase * 1.4) * 3)
            pygame.draw.arc(screen, (125, 240, 255), (cx - int(28 * scale_val), cy - 18 + wing_bob, 28, 28), 1.6, 4.4, 3)
        if self.has_shield:
            pulse = int(math.sin(self._aura_phase) * 3)
            radius = int(max(hb.w, hb.h) * 0.62) + pulse
            pygame.draw.circle(screen, (80, 225, 255), (cx, cy), radius, 3)
            pygame.draw.circle(screen, (180, 245, 255), (cx, cy), max(4, radius - 5), 1)
        if self.is_ground_pounding:
            pygame.draw.polygon(
                screen,
                (255, 208, 72),
                [(cx, cy + int(34 * scale_val)), (cx - 24, cy + 12), (cx + 24, cy + 12)],
                3,
            )

        frame = self._get_current_frame()
        if frame is not None:
            fw, fh = frame.get_size()
            sx_f = self._scale_x * scale_val
            sy_f = self._scale_y * scale_val
            if abs(sx_f - 1.0) > 0.02 or abs(sy_f - 1.0) > 0.02:
                new_w = max(8, int(round(fw * sx_f)))
                new_h = max(8, int(round(fh * sy_f)))
                draw_surf = pygame.transform.scale(frame, (new_w, new_h))
            else:
                draw_surf = frame
                new_w, new_h = fw, fh
            # Căn khớp tâm-đáy hình vẽ với tâm-đáy hitbox thực tế ở MỌI scale!
            draw_pos = (int(round(hb.centerx - new_w * 0.5 - ox)), int(round(hb.bottom - new_h - oy)))

            eff_alpha = 125 if self.phantom_mode else int(max(0, min(255, alpha)))
            if eff_alpha < 255:
                temp = draw_surf.copy()
                temp.set_alpha(eff_alpha)
                screen.blit(temp, draw_pos)
            else:
                screen.blit(draw_surf, draw_pos)
        else:
            rect = hb.move(-ox, -oy)
            pygame.draw.rect(screen, self.color, rect, border_radius=6)
            eye_x = rect.right - 10 if self.facing >= 0 else rect.left + 10
            pygame.draw.circle(screen, (255, 255, 255), (eye_x, rect.top + 12), 4)
            pygame.draw.circle(screen, (0, 0, 0), (eye_x + self.facing, rect.top + 12), 2)

        if self.slash_effect_active:
            slash_frames = get_character_sheet(
                self.folder,
                "slash_sword",
                gs.SWORD_SLASH_FRAMES,
                gs.SWORD_SLASH_WIDTH,
                gs.SWORD_SLASH_HEIGHT,
                flip_x=(self.facing < 0),
            )
            if slash_frames:
                idx = min(self.slash_effect_frame, len(slash_frames) - 1)
                if self.facing >= 0:
                    slash_x = int(round(hb.centerx - (gs.SWORD_SLASH_WIDTH * 0.15) + gs.SWORD_SLASH_OFFSET_X - ox))
                else:
                    slash_x = int(round(hb.centerx - (gs.SWORD_SLASH_WIDTH * 0.85) - gs.SWORD_SLASH_OFFSET_X - ox))
                slash_y = int(round(hb.centery - gs.SWORD_SLASH_HEIGHT * 0.5 + gs.SWORD_SLASH_OFFSET_Y - oy))
                screen.blit(slash_frames[idx], (slash_x, slash_y))
