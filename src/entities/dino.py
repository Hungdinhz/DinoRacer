"""
Class Dino - Nhân vật chính hỗ trợ 8 Skin có passive riêng, vật lý Delta-Time,
Double Jump, Jump Buffer, Coyote Time, Fast-Fall, Shield i-frames, Active Sword Slash & pixel-mask cache.
Sprite nạp từ assets/images/characters/<skin_id>/.
"""
from __future__ import annotations

import math
import pygame
from typing import Optional, Tuple

import config.settings as gs
from config.skins import get_skin_meta
from src.core.resources import get_character_sheet, get_surface_mask, play_sound

_ANIM_FRAMES: dict[str, int] = {"idle": 3, "move": 6, "jump": 4, "bow": 6}
_ANIM_SPEED_SEC: dict[str, float] = {"idle": 0.16, "move": 0.08, "jump": 0.12, "bow": 0.08}


class Dino:
    """Nhân vật Khủng Long / Skin hỗ trợ vật lý Delta-Time & kỹ năng thụ động."""

    def __init__(self, x: int = gs.DINO_X, folder: str = "dino", ground_y: int = gs.GROUND_Y, silent: bool = False) -> None:
        self.x: int = x
        self.ground_y: int = ground_y
        self.width: int = gs.DINO_WIDTH
        self.height: int = gs.DINO_HEIGHT
        self.y: float = float(self.ground_y - self.height)
        self.base_y: float = self.y

        self.vel_y: float = 0.0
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

        # Trạng thái Active Skills & Địa hình tương tác
        self.phantom_mode: bool = False       # Ghost Knight: xuyên vật cản, bán trong suốt
        self.colossal_mode: bool = False      # Slime King: phóng to 2.1x đè bẹp vật cản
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
        self._cur_anim: str = "move"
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
        self._cached_rect_key: Optional[Tuple[int, int, bool]] = None

        self.slash_effect_active: bool = False
        self.slash_effect_frame: int = 0
        self.slash_effect_timer: float = 0.0

    def _anim_name(self) -> str:
        if self.is_jumping:
            return "jump"
        if self.is_ducking:
            return "bow"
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
        slash_x = int(self.x + self.width - (gs.SWORD_SLASH_WIDTH * 0.35) + gs.SWORD_SLASH_OFFSET_X)
        slash_y = int(self.y + (self.height - gs.SWORD_SLASH_HEIGHT) * 0.5 + gs.SWORD_SLASH_OFFSET_Y)
        if self.is_ducking:
            slash_y += int(self.height * 0.15)
        return pygame.Rect(
            int(self.x + 12),
            slash_y,
            (slash_x + gs.SWORD_SLASH_WIDTH) - int(self.x + 12) + 12,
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

    def get_rect(self) -> pygame.Rect:
        key = (int(self.x), int(self.y), self.is_ducking)
        if self._cached_rect is not None and self._cached_rect_key == key:
            return self._cached_rect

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

        frames = get_character_sheet(self.folder, anim, num_frames, target_w, target_h)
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

    def draw(self, screen: pygame.Surface) -> None:
        altitude = max(0.0, (self.ground_y - self.height) - self.y)
        shadow_scale = max(0.35, 1.0 - altitude / 240.0)
        sw = int(56 * shadow_scale)
        sh = max(6, int(12 * shadow_scale))
        sx = int(self.x + self.width * 0.5 - sw * 0.5)
        sy = int(self.ground_y - 12)
        pygame.draw.ellipse(screen, (25, 22, 32), (sx, sy, sw, sh))

        if self.invuln_timer > 0.0 and int(self.invuln_timer * 18) % 2 == 0:
            return

        cx = int(self.x + self.width * 0.5)
        cy = int(self.y + self.height * (0.68 if self.is_ducking else 0.5))
        if self.magnet_active:
            mag_pulse = int((self._aura_phase * 10) % 16)
            pygame.draw.circle(screen, (255, 200, 70), (cx, cy), int(self.width * 0.62) + mag_pulse // 2, 2)
        if self.double_jump_enabled and self._air_jumps_used == 0:
            wing_bob = int(math.sin(self._aura_phase * 1.4) * 3)
            pygame.draw.arc(screen, (125, 240, 255), (cx - 38, cy - 22 + wing_bob, 28, 28), 1.6, 4.4, 3)
        if self.has_shield:
            pulse = int(math.sin(self._aura_phase) * 3)
            radius = int(self.width * 0.56) + pulse
            pygame.draw.circle(screen, (80, 225, 255), (cx, cy), radius, 3)
            pygame.draw.circle(screen, (180, 245, 255), (cx, cy), max(4, radius - 5), 1)

        frame = self._get_current_frame()
        if frame is not None:
            fx, fy = self._get_frame_draw_pos(frame)
            fw, fh = frame.get_size()
            giant_mult = 2.05 if self.colossal_mode else 1.0
            sx_f = self._scale_x * giant_mult
            sy_f = self._scale_y * giant_mult
            if abs(sx_f - 1.0) > 0.02 or abs(sy_f - 1.0) > 0.02:
                new_w = max(8, int(fw * sx_f))
                new_h = max(8, int(fh * sy_f))
                draw_surf = pygame.transform.scale(frame, (new_w, new_h))
                draw_pos = (fx + (fw - new_w) // 2, fy + fh - new_h)
            else:
                draw_surf = frame
                draw_pos = (fx, fy)

            if self.phantom_mode:
                ghost = draw_surf.copy()
                ghost.set_alpha(125)
                screen.blit(ghost, draw_pos)
            else:
                screen.blit(draw_surf, draw_pos)
        else:
            rect = self.get_rect()
            pygame.draw.rect(screen, self.color, rect, border_radius=6)
            pygame.draw.circle(screen, (255, 255, 255), (rect.right - 10, rect.top + 12), 4)
            pygame.draw.circle(screen, (0, 0, 0), (rect.right - 9, rect.top + 12), 2)

        if self.slash_effect_active:
            slash_frames = get_character_sheet(
                self.folder,
                "slash_sword",
                gs.SWORD_SLASH_FRAMES,
                gs.SWORD_SLASH_WIDTH,
                gs.SWORD_SLASH_HEIGHT,
            )
            if slash_frames:
                idx = min(self.slash_effect_frame, len(slash_frames) - 1)
                slash_x = int(self.x + self.width - (gs.SWORD_SLASH_WIDTH * 0.35) + gs.SWORD_SLASH_OFFSET_X)
                slash_y = int(self.y + (self.height - gs.SWORD_SLASH_HEIGHT) * 0.5 + gs.SWORD_SLASH_OFFSET_Y)
                if self.is_ducking:
                    slash_y += int(self.height * 0.15)
                screen.blit(slash_frames[idx], (slash_x, slash_y))
