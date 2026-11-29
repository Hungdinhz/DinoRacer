"""
Utils - Các hàm dùng chung cho toàn bộ game:
Font caching (dùng font Việt hóa bundled font_vn.ttf cho mọi nền tảng),
background gradient cache, overlay surface cache và shared utilities.
"""
from __future__ import annotations

import os
import pygame
from typing import Optional, Tuple

from src.paths import get_resource_path

# Type aliases
Color = Tuple[int, int, int]
ColorAlpha = Tuple[int, int, int, int]
Size = Tuple[int, int]

# ==================== FONT CACHE ====================
_font_cache: dict[Tuple[str, int, bool], pygame.font.Font] = {}
_BUNDLED_FONT_PATH: Optional[str] = None


def _get_bundled_font_path() -> Optional[str]:
    global _BUNDLED_FONT_PATH
    if _BUNDLED_FONT_PATH is None:
        candidate = str(get_resource_path("assets", "fonts", "font_vn.ttf"))
        _BUNDLED_FONT_PATH = candidate if os.path.exists(candidate) else ""
    return _BUNDLED_FONT_PATH or None


def get_cached_font(name: str = "vn", size: int = 24, bold: bool = False) -> pygame.font.Font:
    """
    Lấy font từ cache, ưu tiên tuyệt đối font bundled `assets/fonts/font_vn.ttf`
    để hiển thị chuẩn Tiếng Việt & Tiếng Anh trên Windows, macOS, Linux, Web và Android.
    """
    key = (name, int(size), bool(bold))
    if key not in _font_cache:
        bundled = _get_bundled_font_path()
        font: Optional[pygame.font.Font] = None
        if bundled:
            try:
                font = pygame.font.Font(bundled, int(size))
                if bold:
                    font.set_bold(True)
            except pygame.error:
                font = None
        if font is None:
            font = pygame.font.SysFont(name or "Arial", int(size), bold=bold)
        _font_cache[key] = font
    return _font_cache[key]


def clear_font_cache() -> None:
    """Xóa font cache - gọi khi cần giải phóng bộ nhớ."""
    global _font_cache
    _font_cache = {}


# ==================== BACKGROUND & OVERLAY CACHE ====================
_gradient_cache: dict[Tuple[int, int, int, Color, Color], pygame.Surface] = {}
_overlay_cache: dict[Tuple[int, int, ColorAlpha], pygame.Surface] = {}
_hud_bg_cache: Optional[pygame.Surface] = None


def get_gradient_bg(
    width: int,
    height: int,
    bg_index: int = 0,
    top_color: Optional[Color] = None,
    bottom_color: Optional[Color] = None,
) -> pygame.Surface:
    """Tạo/cached gradient background."""
    if top_color is None:
        top_color = (100, 180, 230)
    if bottom_color is None:
        bottom_color = (255, 210, 120)

    key = (width, height, bg_index, top_color, bottom_color)
    if key not in _gradient_cache:
        surf = pygame.Surface((width, height))
        denom = max(1, height)
        for y in range(height):
            t = y / denom
            r = int(top_color[0] + (bottom_color[0] - top_color[0]) * t)
            g = int(top_color[1] + (bottom_color[1] - top_color[1]) * t)
            b = int(top_color[2] + (bottom_color[2] - top_color[2]) * t)
            pygame.draw.line(surf, (r, g, b), (0, y), (width, y))
        _gradient_cache[key] = surf
    return _gradient_cache[key]


def get_overlay_surface(width: int, height: int, color_alpha: ColorAlpha) -> pygame.Surface:
    """Lấy SRCALPHA overlay surface được cache để tránh cấp phát mới 60-120 lần/giây."""
    key = (width, height, color_alpha)
    surf = _overlay_cache.get(key)
    if surf is None:
        if len(_overlay_cache) > 32:
            _overlay_cache.clear()
        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        surf.fill(color_alpha)
        _overlay_cache[key] = surf
    return surf


def clear_gradient_cache() -> None:
    """Xóa gradient và overlay cache."""
    global _gradient_cache, _overlay_cache, _hud_bg_cache
    _gradient_cache = {}
    _overlay_cache = {}
    _hud_bg_cache = None


# ==================== MENU BACKGROUND ====================
_menu_bg_cache: Optional[pygame.Surface] = None
_menu_bg_size: Size = (0, 0)


def get_menu_background(screen_width: int, screen_height: int) -> pygame.Surface:
    """Tạo/cached gradient background cho menu."""
    global _menu_bg_cache, _menu_bg_size

    if _menu_bg_cache is None or _menu_bg_size != (screen_width, screen_height):
        _menu_bg_size = (screen_width, screen_height)
        _menu_bg_cache = get_gradient_bg(
            screen_width,
            screen_height,
            bg_index=999,
            top_color=(32, 20, 56),
            bottom_color=(180, 88, 48),
        )
    return _menu_bg_cache


def clear_menu_background_cache() -> None:
    """Xóa menu background cache."""
    global _menu_bg_cache, _menu_bg_size
    _menu_bg_cache = None
    _menu_bg_size = (0, 0)


# ==================== SHARED CONSTANTS ====================
GO_RED: Color = (255, 215, 0)  # Gold/Yellow highlight
GO_GREEN: Color = (80, 220, 110)
GO_DANGER: Color = (235, 75, 75)

PARTICLE_COLORS: list[Color] = [
    (255, 80, 30), (255, 180, 0), (255, 230, 80), (200, 50, 20)
]

HUD_BG_WIDTH = 260
HUD_BG_HEIGHT = 70
HUD_BG_ALPHA = 135
HUD_BG_BORDER_COLOR = (255, 200, 50)
HUD_BG_BORDER_ALPHA = 180


def get_hud_bg_surface() -> pygame.Surface:
    """Lấy cached HUD background surface (chỉ tạo 1 lần)."""
    global _hud_bg_cache
    if _hud_bg_cache is None:
        surf = pygame.Surface((HUD_BG_WIDTH, HUD_BG_HEIGHT), pygame.SRCALPHA)
        surf.fill((12, 16, 28, HUD_BG_ALPHA))
        pygame.draw.rect(
            surf,
            (HUD_BG_BORDER_COLOR[0], HUD_BG_BORDER_COLOR[1], HUD_BG_BORDER_COLOR[2], HUD_BG_BORDER_ALPHA),
            (0, 0, HUD_BG_WIDTH, HUD_BG_HEIGHT),
            2,
            border_radius=8,
        )
        _hud_bg_cache = surf
    return _hud_bg_cache
