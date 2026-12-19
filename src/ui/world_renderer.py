"""
World Renderer - Render môi trường màn chơi:
- Background 2 lớp parallax (far + mid) theo từng bản đồ chủ đề
- Lớp sương khí quyển tách nền (atmospheric depth haze)
- Pool hạt thời tiết cố định 0-allocation (sand, embers, snow, neon_rain)
- Mặt đường liền mạch cuộn theo tốc độ thực tế
"""
from __future__ import annotations

import os
import random
from typing import Optional, Tuple

import pygame

import config.settings as gs
from config.maps import get_map_config
from src.core.paths import get_resource_path
from src.core.resources import load_image
from src.core.utils import get_gradient_bg

_bg_cache: dict = {}
_tile_cache: dict = {}
_haze_cache: dict = {}
_fg_tree_cache: dict = {}


def clear_world_cache() -> None:
    _bg_cache.clear()
    _tile_cache.clear()
    _haze_cache.clear()
    _fg_tree_cache.clear()


def _get_foreground_parallax_layer(map_id: str, w: int, h: int) -> pygame.Surface:
    """Layer 3 Parallax: pixel-art silhouettes (cây/đá/tàn tích) tạo chiều sâu trước tile."""
    key = (map_id, w, h)
    if key in _fg_tree_cache:
        return _fg_tree_cache[key]
    from src.entities.level_tiles import BIOME_TILE_PALETTES
    pal = BIOME_TILE_PALETTES.get(map_id, BIOME_TILE_PALETTES["valley"])
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    sil = (*pal["fill_dark"], 135)
    hi = (*pal["top"], 90)
    rng = random.Random(hash(map_id) & 0xFFFF)
    x = 24
    while x < w:
        tree_h = rng.randint(68, 128)
        trunk_w = rng.randint(14, 22)
        base_y = h - 92
        pygame.draw.rect(surf, sil, (x, base_y - tree_h // 2, trunk_w, tree_h // 2 + 12))
        cw = rng.randint(52, 84)
        ch = rng.randint(36, 54)
        cx = x + trunk_w // 2
        pygame.draw.rect(surf, sil, (cx - cw // 2, base_y - tree_h, cw, ch))
        pygame.draw.rect(surf, hi, (cx - cw // 2, base_y - tree_h, cw, 6))
        x += rng.randint(145, 225)
    _fg_tree_cache[key] = surf
    return surf


def _get_bg_image(index: int, w: int, h: int) -> Optional[pygame.Surface]:
    key = ("idx", index, w, h)
    if key not in _bg_cache:
        _bg_cache[key] = load_image(f"maps/valley/bg_{index}.png", (w, h))
    return _bg_cache[key]


def _get_map_layer_image(rel_path: Optional[str], w: int, h: int) -> Optional[pygame.Surface]:
    if not rel_path:
        return None
    key = ("path", rel_path, w, h)
    if key not in _bg_cache:
        _bg_cache[key] = load_image(rel_path, (w, h))
    return _bg_cache[key]


def _get_ground_tiles(w: int, h: int, tile_rel_path: str = "maps/valley/tile.png") -> list[pygame.Surface]:
    """Tải viên đường liền mạch cho từng bản đồ (cached theo đường dẫn & kích thước)."""
    key = (tile_rel_path, w, h)
    if key not in _tile_cache:
        path = str(get_resource_path("assets", "images", *tile_rel_path.split("/")))
        tiles: list[pygame.Surface] = []
        if os.path.exists(path):
            try:
                raw = pygame.image.load(path).convert_alpha()
                tiles.append(pygame.transform.scale(raw, (w, h)))
            except pygame.error:
                pass
        if not tiles and tile_rel_path != "maps/valley/tile.png":
            return _get_ground_tiles(w, h, "maps/valley/tile.png")
        _tile_cache[key] = tiles
    return _tile_cache[key]


def _get_horizon_haze(
    w: int,
    h: int,
    ground_y: int,
    color: Tuple[int, int, int] = (225, 232, 245),
    alpha_top: int = 32,
    alpha_bottom: int = 110,
) -> pygame.Surface:
    """Lớp sương khí quyển nhẹ giúp nhân vật, chướng ngại vật và vật phẩm nổi bật sắc nét."""
    key = (w, h, ground_y, color, alpha_top, alpha_bottom)
    if key not in _haze_cache:
        if len(_haze_cache) > 24:
            _haze_cache.clear()
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        band_top = max(0, ground_y - 260)
        for y in range(h):
            if y < band_top:
                alpha = alpha_top
            elif y <= ground_y:
                t_val = (y - band_top) / max(1, ground_y - band_top)
                alpha = int(alpha_top + (alpha_bottom - alpha_top) * t_val)
            else:
                alpha = 0
            if alpha > 0:
                pygame.draw.line(surf, (*color, alpha), (0, y), (w, y))
        _haze_cache[key] = surf
    return _haze_cache[key]


class WorldRenderer:
    """Vẽ cảnh quan 2 lớp parallax, thời tiết và mặt đường liền mạch cho từng MapConfig."""

    def __init__(self, width: int = gs.SCREEN_WIDTH, height: int = gs.SCREEN_HEIGHT, ground_y: int = gs.GROUND_Y) -> None:
        self.width = width
        self.height = height
        self.ground_y = ground_y
        self.ground_offset = 0.0
        self.bg_offset = 0.0
        self.mid_offset = 0.0

        rng = random.Random(314)
        self._weather_pool: list[list[float]] = [
            [
                rng.uniform(0.0, float(width)),
                rng.uniform(0.0, float(ground_y)),
                rng.uniform(0.7, 1.35),
                rng.uniform(2.0, 4.0),
            ]
            for _ in range(28)
        ]
        self._weather_time: float = 0.0

    def reset_scroll(self) -> None:
        self.ground_offset = 0.0
        self.bg_offset = 0.0
        self.mid_offset = 0.0

    def update(self, game_speed: float, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        step = dt * gs.REF_FPS
        self.ground_offset = (self.ground_offset + game_speed * step) % 360.0
        self.bg_offset = (self.bg_offset + game_speed * 0.16 * step) % float(self.width)
        self.mid_offset = (self.mid_offset + game_speed * 0.38 * step) % float(self.width)
        self._weather_time += dt

    def _draw_weather(self, screen: pygame.Surface, weather_type: str, color: Tuple[int, int, int]) -> None:
        if weather_type == "none":
            return
        dt_step = 1.0 / 60.0
        w, gy = float(self.width), float(self.ground_y)
        for p in self._weather_pool:
            spd = p[2]
            sz = max(2, int(p[3]))
            if weather_type == "sand":
                p[0] -= 340.0 * spd * dt_step
                p[1] += 28.0 * spd * dt_step
                if p[0] < -12:
                    p[0] = w + 8
                    p[1] = (p[1] + 97.0) % max(1.0, gy)
                pygame.draw.line(
                    screen, color, (int(p[0]), int(p[1])), (int(p[0] + 10 + sz * 2), int(p[1] - 1)), 2
                )
            elif weather_type == "embers":
                p[0] -= 95.0 * spd * dt_step
                p[1] -= 72.0 * spd * dt_step
                if p[1] < -8 or p[0] < -8:
                    p[0] = (p[0] + w + 137.0) % w
                    p[1] = gy - 4.0
                pygame.draw.circle(screen, color, (int(p[0]), int(p[1])), max(2, sz - 1))
            elif weather_type == "snow":
                p[0] -= 75.0 * spd * dt_step
                p[1] += 88.0 * spd * dt_step
                if p[1] > gy or p[0] < -8:
                    p[0] = (p[0] + w + 173.0) % w
                    p[1] = -4.0
                pygame.draw.circle(screen, color, (int(p[0]), int(p[1])), max(2, sz - 1))
            elif weather_type == "neon_rain":
                p[0] -= 65.0 * spd * dt_step
                p[1] += 420.0 * spd * dt_step
                if p[1] > gy or p[0] < -8:
                    p[0] = (p[0] + w + 191.0) % w
                    p[1] = -10.0
                pygame.draw.line(screen, color, (int(p[0]), int(p[1])), (int(p[0] + 3), int(p[1] - 14)), 2)
            elif weather_type == "void_sparks":
                p[0] -= 120.0 * spd * dt_step
                p[1] += (-55.0 if sz % 2 == 0 else 45.0) * spd * dt_step
                if p[0] < -8 or p[1] < -8 or p[1] > gy:
                    p[0] = w + 10.0
                    p[1] = (p[1] + 157.0) % max(1.0, gy)
                c = color if sz % 2 == 0 else (195, 105, 255)
                pygame.draw.circle(screen, c, (int(p[0]), int(p[1])), max(2, sz - 1))

    def draw_environment(
        self,
        screen: pygame.Surface,
        bg_index: int = 1,
        shake_offset: Tuple[int, int] = (0, 0),
        map_id: str = "valley",
    ) -> None:
        ox, oy = shake_offset
        cfg = get_map_config(map_id)

        if cfg.bg_far_path:
            far_img = _get_map_layer_image(cfg.bg_far_path, self.width, self.height)
            mid_img = _get_map_layer_image(cfg.bg_mid_path, self.width, self.height)
        else:
            far_img = _get_bg_image(bg_index, self.width, self.height)
            mid_img = None

        if far_img is not None:
            x1 = -int(self.bg_offset) + ox
            screen.blit(far_img, (x1, oy))
            screen.blit(far_img, (x1 + self.width, oy))
            if mid_img is not None:
                mx1 = -int(self.mid_offset) + ox
                screen.blit(mid_img, (mx1, oy))
                screen.blit(mid_img, (mx1 + self.width, oy))
            screen.blit(
                _get_horizon_haze(
                    self.width,
                    self.height,
                    self.ground_y,
                    color=cfg.haze_color,
                    alpha_top=cfg.haze_alpha_top,
                    alpha_bottom=cfg.haze_alpha_bottom,
                ),
                (0, 0),
            )
        else:
            screen.blit(get_gradient_bg(self.width, self.height, bg_index=bg_index), (ox, oy))

        self._draw_weather(screen, cfg.weather_type, cfg.weather_color)

        tile_top = self.ground_y - 20
        tile_h = (self.height - tile_top) + 12
        tile_w = 128
        tiles = _get_ground_tiles(tile_w, tile_h, tile_rel_path=cfg.tile_path)
        if tiles:
            tile = tiles[0]
            start_x = -int(self.ground_offset % tile_w) + ox
            x = start_x
            while x < self.width + tile_w:
                screen.blit(tile, (x, tile_top + oy))
                x += tile_w
            pygame.draw.line(
                screen, cfg.ground_line_color, (0, tile_top + 2 + oy), (self.width, tile_top + 2 + oy), 2
            )
        else:
            pygame.draw.rect(
                screen,
                cfg.fallback_ground_color,
                (0, self.ground_y + oy, self.width, self.height - self.ground_y),
            )
            pygame.draw.line(
                screen, cfg.ground_line_color, (0, self.ground_y + oy), (self.width, self.ground_y + oy), 3
            )

    def draw_environment_camera(
        self,
        screen: pygame.Surface,
        camera_x: float = 0.0,
        camera_y: float = 0.0,
        map_id: str = "valley",
        is_underground: bool = False,
    ) -> None:
        """Vẽ cảnh nền Parallax gắn trực tiếp với tọa độ Camera2D (đi trái/phải nền cuộn 2 chiều thực thụ)."""
        cfg = get_map_config(map_id)
        if is_underground:
            # Phòng Bí Mật Ngầm qua Ống Warp Pipe: nền hang đá tối sâu có ánh tinh thể nổi bật!
            screen.fill((14, 16, 34))
            par_x = int(camera_x * 0.25) % 96
            for gx in range(-par_x, self.width + 96, 96):
                pygame.draw.line(screen, (26, 30, 58), (gx, 0), (gx, self.height), 2)
            for gy in range(0, self.height, 96):
                pygame.draw.line(screen, (24, 28, 52), (0, gy), (self.width, gy), 1)
            accent = cfg.accent_color
            for idx in range(10):
                cx = int((idx * 168 - camera_x * 0.18) % (self.width + 120)) - 60
                cy = 120 + (idx % 4) * 135
                pygame.draw.polygon(
                    screen,
                    tuple(max(20, c // 3) for c in accent),
                    [(cx, cy - 16), (cx + 12, cy), (cx, cy + 16), (cx - 12, cy)],
                )
            return

        if cfg.bg_far_path:
            far_img = _get_map_layer_image(cfg.bg_far_path, self.width, self.height)
            mid_img = _get_map_layer_image(cfg.bg_mid_path, self.width, self.height)
        else:
            far_img = _get_bg_image(1, self.width, self.height)
            mid_img = None

        if far_img is not None:
            # 3-layer parallax: 0.10x distant mountains -> 0.28x mid hills -> 0.48x foreground trees + haze
            far_off = int(round(camera_x * 0.10)) % self.width
            x1 = -far_off
            screen.blit(far_img, (x1, 0))
            screen.blit(far_img, (x1 + self.width, 0))
            if mid_img is not None:
                mid_off = int(round(camera_x * 0.28)) % self.width
                mx1 = -mid_off
                screen.blit(mid_img, (mx1, 0))
                screen.blit(mid_img, (mx1 + self.width, 0))
            fg_layer = _get_foreground_parallax_layer(map_id, self.width, self.height)
            fg_off = int(round(camera_x * 0.48)) % self.width
            fx1 = -fg_off
            screen.blit(fg_layer, (fx1, 0))
            screen.blit(fg_layer, (fx1 + self.width, 0))
            screen.blit(
                _get_horizon_haze(
                    self.width,
                    self.height,
                    self.ground_y,
                    color=cfg.haze_color,
                    alpha_top=max(10, cfg.haze_alpha_top - 6),
                    alpha_bottom=max(24, cfg.haze_alpha_bottom - 24),
                ),
                (0, 0),
            )
        else:
            screen.blit(get_gradient_bg(self.width, self.height, bg_index=1), (0, 0))

        self._draw_weather(screen, cfg.weather_type, cfg.weather_color)
