"""
Class Dino - Xử lý vật lý nhảy/cúi/fast-fall chuẩn Delta-Time, animation, khiên bảo vệ,
bất tử sau vỡ khiên (i-frames), hiệu ứng chém kiếm và cache hitbox/pixel-mask.
"""
from __future__ import annotations

import math
import pygame
from typing import Optional, Tuple

import config.settings as gs
from src.assets_loader import get_sheet, get_surface_mask, play_sound

_ANIM_FRAMES: dict[str, int] = {"idle": 3, "move": 6, "jump": 4, "bow": 6}
_ANIM_SPEED_SEC: dict[str, float] = {"idle": 0.16, "move": 0.08, "jump": 0.12, "bow": 0.08}


class Dino:
    """Nhân vật Khủng Long hỗ trợ nhiều skin, vật lý Delta-Time, Jump Buffer & Fast-Fall."""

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
        self.invuln_timer: float = 0.0  # Giây bất tử sau khi vỡ khiên
        self.sword_charges: int = 0
        self.double_jump_enabled: bool = False
        self.magnet_active: bool = False
        self._air_jumps_used: int = 0
        self.just_double_jumped: bool = False

        # Chỉ số thụ động từ Skin & Hiệu ứng vật lý môi trường theo Map
        skin_meta = gs.get_skin_meta(folder)
        self.passive: dict = dict(skin_meta.get("passive", {}))
        self.trail_colors: list[Tuple[int, int, int]] = list(skin_meta.get("trail_colors", [(215, 200, 175)]))
        self.map_gravity_mult: float = 1.0
        self.map_coyote_bonus: float = 0.0
        self.map_fast_fall_mult: float = 1.0

        self.color: Tuple[int, int, int] = gs.DINO_COLOR
        self.folder: str = folder
        self.silent: bool = silent

        # Animation (tính theo giây)
        self.anim_frame: int = 0
        self.anim_timer: float = 0.0
        self._cur_anim: str = "move"
        self._aura_phase: float = 0.0

        # Smooth physics timers (tính theo giây)
        self._coyote_timer: float = 0.0
        self._jump_buffer_timer: float = 0.0
        self._jump_held: bool = False
        self._pending_duck: bool = False
        self._fast_fall: bool = False
        self.just_landed: bool = False

        # Squash & stretch
        self._scale_x: float = 1.0
        self._scale_y: float = 1.0

        # Cache hitbox rect theo trạng thái (x, y, is_ducking)
        self._cached_rect: Optional[pygame.Rect] = None
        self._cached_rect_key: Optional[Tuple[int, int, bool]] = None

        # Hiệu ứng chém kiếm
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
        """Thực hiện nhảy ngay nếu đang đứng đất hoặc trong coyote time."""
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
        """Áp dụng thông số vật lý môi trường nhẹ từ bản đồ hiện tại."""
        self.map_gravity_mult = float(getattr(map_cfg, "gravity_mult", 1.0))
        self.map_coyote_bonus = float(getattr(map_cfg, "coyote_bonus_sec", 0.0))
        self.map_fast_fall_mult = float(getattr(map_cfg, "fast_fall_mult", 1.0))

    def jump_press(self) -> None:
        """Xử lý khi người chơi nhấn phím/nút Nhảy (hỗ trợ Jump Buffer & Nhảy Kép trên không)."""
        if not self.is_ducking and (self.is_on_ground or self._coyote_timer > 0.0):
            self.jump()
        elif self.is_jumping and self.double_jump_enabled and self._air_jumps_used < 1:
            # Kích hoạt Nhảy Kép (Double Jump) giữa không trung!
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
            # Ghi nhớ yêu cầu nhảy để bật ngay khi vừa chạm đất
            self._jump_buffer_timer = gs.JUMP_BUFFER_SEC

    def jump_release(self) -> None:
        """Nhả phím nhảy sớm -> cắt bớt độ cao nhảy (variable jump height)."""
        self._jump_held = False
        if self.is_jumping and self.vel_y < gs.JUMP_MIN_VELOCITY:
            self.vel_y = gs.JUMP_MIN_VELOCITY

    def duck(self, is_ducking: bool) -> None:
        """Xử lý cúi cho người chơi: nếu đang trên không sẽ bật fast-fall & tự cúi khi chạm đất."""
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
        """API cúi dành cho AI (hỗ trợ pending duck khi đang trên không)."""
        if not self.is_jumping:
            self.is_ducking = should_duck
            self._pending_duck = False
            self._fast_fall = False
        else:
            self._pending_duck = should_duck

    def trigger_shield_break(self) -> None:
        """Kích hoạt khiên vỡ + thời gian bất tử ngắn (có cộng thêm passive skin)."""
        self.has_shield = False
        self.invuln_timer = gs.SHIELD_INVULN_DURATION + float(self.passive.get("invuln_bonus_sec", 0.0))
        if not self.silent:
            play_sound("shield_broken", volume=0.85)

    def start_sword_slash(self) -> None:
        """Bắt đầu animation hiệu ứng chém kiếm."""
        self.slash_effect_active = True
        self.slash_effect_frame = 0
        self.slash_effect_timer = 0.0

    def get_slash_rect(self) -> Optional[pygame.Rect]:
        """Trả về vùng sát thương thực tế của vệt chém kiếm trong suốt 7 frame hoạt ảnh."""
        if not self.slash_effect_active:
            return None
        slash_x = int(self.x + self.width - (gs.SWORD_SLASH_WIDTH * 0.35) + gs.SWORD_SLASH_OFFSET_X)
        slash_y = int(self.y + (self.height - gs.SWORD_SLASH_HEIGHT) * 0.5 + gs.SWORD_SLASH_OFFSET_Y)
        if self.is_ducking:
            slash_y += int(self.height * 0.15)
        # Mở rộng nhẹ về phía Dino để vật cản sát ngay mặt Dino cũng bị chém vỡ
        return pygame.Rect(int(self.x + 12), slash_y, (slash_x + gs.SWORD_SLASH_WIDTH) - int(self.x + 12) + 12, gs.SWORD_SLASH_HEIGHT + 16)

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
        """Cập nhật vật lý và animation chuẩn Delta-Time."""
        dt = max(0.0, min(dt, gs.MAX_DT))
        step = dt * gs.REF_FPS  # 1.0 ở 60 FPS, 0.5 ở 120 FPS -> quỹ đạo giống nhau tuyệt đối
        self.just_landed = False
        self.just_double_jumped = False
        self._aura_phase += dt * 5.0

        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)

        if self._jump_buffer_timer > 0.0:
            self._jump_buffer_timer = max(0.0, self._jump_buffer_timer - dt)

        ground_level = float(self.ground_y - self.height)

        if self.is_jumping:
            skin_ff = float(self.passive.get("fast_fall_mult", 1.0))
            skin_float = float(self.passive.get("jump_float_mult", 1.0))
            if self._fast_fall:
                gravity = gs.FAST_FALL_GRAVITY * skin_ff * self.map_fast_fall_mult
            elif (jump_held or self._jump_held) and self.vel_y < 0.0:
                gravity = gs.JUMP_HOLD_GRAVITY * skin_float * self.map_gravity_mult
            else:
                gravity = gs.GRAVITY * self.map_gravity_mult

            # Tích phân bán-ẩn (semi-implicit / midpoint) cho quỹ đạo ổn định mọi FPS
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

        # Lerp squash & stretch về 1.0 theo thời gian
        lerp = min(1.0, dt * 14.0)
        self._scale_x += (1.0 - self._scale_x) * lerp
        self._scale_y += (1.0 - self._scale_y) * lerp

        # Cập nhật animation theo dt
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
        """Trả về hitbox đã tinh chỉnh và cache theo (x, int(y), is_ducking)."""
        key = (int(self.x), int(self.y), self.is_ducking)
        if self._cached_rect is not None and self._cached_rect_key == key:
            return self._cached_rect

        rect = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        if self.is_ducking:
            # Cúi thấp rõ rệt (khớp với tỷ lệ vẽ 0.72x neo ở chân) để chui dưới mọi con chim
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
            # Khi cúi: hạ chiều cao xuống 72% và kéo dài nhẹ 108% cho dáng cúi thấp rõ ràng
            target_w = int(self.width * 1.08)
            target_h = int(self.height * 0.72)
        else:
            target_w = self.width
            target_h = self.height

        frames = get_sheet(f"{self.folder}/{anim}.png", num_frames, target_w, target_h)
        if not frames and self.folder != "dino":
            frames = get_sheet(f"dino/{anim}.png", num_frames, target_w, target_h)
        if not frames:
            return None
        return frames[min(self.anim_frame, len(frames) - 1)]

    def _get_frame_draw_pos(self, frame: pygame.Surface) -> Tuple[int, int]:
        """Tính vị trí vẽ (neo chân bám sát mặt đất cho cả trạng thái đứng và cúi)."""
        draw_x = int(self.x)
        draw_y = int(self.y + (self.height - frame.get_height()))
        return draw_x, draw_y

    def get_mask_info(self):
        """Trả về (cached_mask, x, y) khớp 100% vị trí vẽ thực tế."""
        frame = self._get_current_frame()
        if frame is not None:
            dx, dy = self._get_frame_draw_pos(frame)
            return get_surface_mask(frame), dx, dy
        return None, int(self.x), int(self.y)

    def draw(self, screen: pygame.Surface) -> None:
        # Bóng tiếp xúc mặt đất giúp định vị khoảng cách khi nhảy cực rõ
        altitude = max(0.0, (self.ground_y - self.height) - self.y)
        shadow_scale = max(0.35, 1.0 - altitude / 240.0)
        sw = int(56 * shadow_scale)
        sh = max(6, int(12 * shadow_scale))
        sx = int(self.x + self.width * 0.5 - sw * 0.5)
        sy = int(self.ground_y - 12)
        pygame.draw.ellipse(screen, (25, 22, 32), (sx, sy, sw, sh))

        # Hiệu ứng nhấp nháy trong thời gian bất tử sau vỡ khiên
        if self.invuln_timer > 0.0 and int(self.invuln_timer * 18) % 2 == 0:
            return

        # Vòng hào quang Khiên bảo vệ / Nam châm / Nhảy kép quanh nhân vật
        cx = int(self.x + self.width * 0.5)
        cy = int(self.y + self.height * (0.68 if self.is_ducking else 0.5))
        if self.magnet_active:
            mag_pulse = int((self._aura_phase * 10) % 16)
            pygame.draw.circle(screen, (255, 200, 70), (cx, cy), int(self.width * 0.62) + mag_pulse // 2, 2)
        if self.double_jump_enabled and self._air_jumps_used == 0:
            wing_bob = int(math.sin(self._aura_phase * 1.4) * 3)
            pygame.draw.arc(
                screen,
                (125, 240, 255),
                (cx - 38, cy - 22 + wing_bob, 28, 28),
                1.6,
                4.4,
                3,
            )
        if self.has_shield:
            pulse = int(math.sin(self._aura_phase) * 3)
            radius = int(self.width * 0.56) + pulse
            pygame.draw.circle(screen, (80, 225, 255), (cx, cy), radius, 3)
            pygame.draw.circle(screen, (180, 245, 255), (cx, cy), max(4, radius - 5), 1)

        frame = self._get_current_frame()
        if frame is not None:
            fx, fy = self._get_frame_draw_pos(frame)
            fw, fh = frame.get_size()
            if abs(self._scale_x - 1.0) > 0.02 or abs(self._scale_y - 1.0) > 0.02:
                new_w = max(8, int(fw * self._scale_x))
                new_h = max(8, int(fh * self._scale_y))
                scaled = pygame.transform.scale(frame, (new_w, new_h))
                offset_x = (fw - new_w) // 2
                offset_y = fh - new_h
                screen.blit(scaled, (fx + offset_x, fy + offset_y))
            else:
                screen.blit(frame, (fx, fy))
        else:
            rect = self.get_rect()
            pygame.draw.rect(screen, self.color, rect, border_radius=6)
            pygame.draw.circle(screen, (255, 255, 255), (rect.right - 10, rect.top + 12), 4)
            pygame.draw.circle(screen, (0, 0, 0), (rect.right - 9, rect.top + 12), 2)

        # Hiệu ứng chém kiếm theo đúng skin hiện tại
        if self.slash_effect_active:
            slash_frames = get_sheet(
                f"{self.folder}/slash_sword.png",
                gs.SWORD_SLASH_FRAMES,
                gs.SWORD_SLASH_WIDTH,
                gs.SWORD_SLASH_HEIGHT,
            )
            if not slash_frames:
                slash_frames = get_sheet(
                    "dino/slash_sword.png",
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
