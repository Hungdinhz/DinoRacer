"""
Display Manager - Quản lý Virtual Resolution (1280x720) với scaling giữ đúng tỷ lệ (letterbox/pillarbox),
hỗ trợ Resize mượt mà, F11 Fullscreen, HiDPI trên Windows và quy đổi tọa độ chuột/cảm ứng chính xác.
"""
from __future__ import annotations

import os
import sys
import pygame
from typing import Tuple

from config.settings import SCREEN_WIDTH, SCREEN_HEIGHT
from src.paths import is_web


def enable_windows_dpi_awareness() -> None:
    """Bật nhận diện HiDPI trên Windows để tránh cửa sổ bị mờ hoặc bị zoom lệch."""
    if sys.platform != "win32":
        return
    os.environ.setdefault("SDL_HINT_WINDOWS_DPI_AWARENESS", "permonitorv2")
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-Monitor DPI Aware
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


class DisplayManager:
    """Quản lý cửa sổ thật và canvas ảo 1280x720."""

    def __init__(self, virtual_width: int = SCREEN_WIDTH, virtual_height: int = SCREEN_HEIGHT) -> None:
        self.virtual_width = virtual_width
        self.virtual_height = virtual_height
        self.is_fullscreen = False
        self.windowed_size: Tuple[int, int] = (virtual_width, virtual_height)
        self.window: pygame.Surface | None = None
        self.canvas: pygame.Surface = pygame.Surface((virtual_width, virtual_height))

        # Vùng vẽ trên cửa sổ thật (letterbox rect)
        self.scale: float = 1.0
        self.offset_x: int = 0
        self.offset_y: int = 0
        self.scaled_w: int = virtual_width
        self.scaled_h: int = virtual_height
        self.touch_detected: bool = False

    def init_window(self, title: str = "DinoRacer Ultimate", fullscreen: bool = False) -> pygame.Surface:
        """Khởi tạo cửa sổ hiển thị chính và trả về virtual canvas 1280x720."""
        enable_windows_dpi_awareness()
        self.is_fullscreen = bool(fullscreen) and not is_web()
        self._apply_video_mode()
        pygame.display.set_caption(title)
        self.canvas = pygame.Surface((self.virtual_width, self.virtual_height)).convert()
        return self.canvas

    def attach_surface(self, surface: pygame.Surface) -> pygame.Surface:
        """Gắn một surface có sẵn (dùng trong unit tests hoặc caller cũ)."""
        self.window = surface
        self.canvas = pygame.Surface((self.virtual_width, self.virtual_height))
        self._recompute_viewport()
        return self.canvas

    def _apply_video_mode(self) -> None:
        if is_web():
            self.window = pygame.display.set_mode((self.virtual_width, self.virtual_height))
        elif self.is_fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            w, h = self.windowed_size
            w = max(640, int(w))
            h = max(360, int(h))
            self.window = pygame.display.set_mode((w, h), pygame.RESIZABLE)
        self._recompute_viewport()

    def _recompute_viewport(self) -> None:
        if self.window is None:
            return
        win_w, win_h = self.window.get_size()
        if win_w <= 0 or win_h <= 0:
            return
        scale_x = win_w / self.virtual_width
        scale_y = win_h / self.virtual_height
        self.scale = min(scale_x, scale_y)
        self.scaled_w = max(1, int(round(self.virtual_width * self.scale)))
        self.scaled_h = max(1, int(round(self.virtual_height * self.scale)))
        self.offset_x = (win_w - self.scaled_w) // 2
        self.offset_y = (win_h - self.scaled_h) // 2

    def toggle_fullscreen(self) -> bool:
        if is_web():
            return False
        self.is_fullscreen = not self.is_fullscreen
        self._apply_video_mode()
        try:
            from src.storage import get_settings
            s = get_settings()
            s.fullscreen = self.is_fullscreen
            s.save()
        except Exception:
            pass
        return self.is_fullscreen

    def set_fullscreen(self, enabled: bool) -> None:
        if is_web():
            return
        enabled = bool(enabled)
        if enabled != self.is_fullscreen:
            self.toggle_fullscreen()

    def handle_window_event(self, event: pygame.event.Event) -> bool:
        """
        Xử lý sự kiện hệ thống cửa sổ (VIDEORESIZE, F11).
        Trả về True nếu sự kiện đã được tiêu thụ.
        """
        if event.type == pygame.VIDEORESIZE and not self.is_fullscreen and not is_web():
            w = max(640, event.w)
            h = max(360, event.h)
            self.windowed_size = (w, h)
            self.window = pygame.display.set_mode((w, h), pygame.RESIZABLE)
            self._recompute_viewport()
            return True
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.toggle_fullscreen()
            return True
        if event.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            self.touch_detected = True
        return False

    def window_to_virtual(self, pos: Tuple[int, int]) -> Tuple[int, int]:
        """Quy đổi tọa độ cửa sổ thật sang tọa độ virtual canvas (1280x720)."""
        if self.scale <= 0:
            return pos
        vx = int((pos[0] - self.offset_x) / self.scale)
        vy = int((pos[1] - self.offset_y) / self.scale)
        vx = max(0, min(self.virtual_width - 1, vx))
        vy = max(0, min(self.virtual_height - 1, vy))
        return (vx, vy)

    def finger_to_virtual(self, fx: float, fy: float) -> Tuple[int, int]:
        """Quy đổi tọa độ cảm ứng chuẩn hóa (0..1 trên cửa sổ thật) sang tọa độ virtual canvas."""
        if self.window is None:
            return (int(fx * self.virtual_width), int(fy * self.virtual_height))
        win_w, win_h = self.window.get_size()
        return self.window_to_virtual((int(fx * win_w), int(fy * win_h)))

    def get_mouse_pos(self) -> Tuple[int, int]:
        """Lấy vị trí chuột hiện tại đã quy đổi sang hệ tọa độ ảo 1280x720."""
        return self.window_to_virtual(pygame.mouse.get_pos())

    def present(self) -> None:
        """Render virtual canvas ra cửa sổ thật (có letterbox) và lật khung hình."""
        if self.window is None:
            pygame.display.flip()
            return
        win_w, win_h = self.window.get_size()
        if win_w == self.virtual_width and win_h == self.virtual_height and self.offset_x == 0 and self.offset_y == 0:
            self.window.blit(self.canvas, (0, 0))
        else:
            self.window.fill((12, 12, 18))
            scaled = pygame.transform.smoothscale(self.canvas, (self.scaled_w, self.scaled_h))
            self.window.blit(scaled, (self.offset_x, self.offset_y))
        pygame.display.flip()


_display_manager: DisplayManager | None = None


def get_display_manager() -> DisplayManager:
    global _display_manager
    if _display_manager is None:
        _display_manager = DisplayManager()
    return _display_manager


def present_frame() -> None:
    """Hàm tiện ích để tất cả màn hình lật khung hình thông qua DisplayManager."""
    dm = get_display_manager()
    if dm.window is not None:
        dm.present()
    else:
        pygame.display.flip()


def get_virtual_mouse_pos() -> Tuple[int, int]:
    """Lấy tọa độ chuột theo virtual canvas 1280x720."""
    dm = get_display_manager()
    if dm.window is not None:
        return dm.get_mouse_pos()
    return pygame.mouse.get_pos()


def map_event_pos(pos: Tuple[int, int]) -> Tuple[int, int]:
    """Quy đổi event.pos sang virtual canvas 1280x720."""
    dm = get_display_manager()
    if dm.window is not None:
        return dm.window_to_virtual(pos)
    return pos
