"""
Level Tiles & Interactive Mario World Objects (TileMap 48px, Question/Brick Blocks,
Moving & Crumbling Platforms, Warp Pipes, Checkpoints, Goal Flagpole & 3 Star Coins).
100% Pure Python + Pygame với cache surface theo Biome (0 cấp phát nặng trong vòng lặp).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import IntEnum
from typing import Optional

import pygame

import config.settings as gs
from config.maps import get_map_config
from src.core.resources import load_image
from src.core.utils import get_cached_font


class TileType(IntEnum):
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


SOLID_TILES: frozenset[int] = frozenset({
    int(TileType.SOLID),
    int(TileType.ICE),
    int(TileType.CONVEYOR_R),
    int(TileType.CONVEYOR_L),
    int(TileType.BRICK),
    int(TileType.QUESTION),
    int(TileType.QUESTION_MULTI),
    int(TileType.USED_BLOCK),
})

DAMAGING_TILES: frozenset[int] = frozenset({
    int(TileType.SPIKES),
    int(TileType.LAVA),
})


# Bảng màu địa hình sắc nét cho 6 Biome
BIOME_TILE_PALETTES: dict[str, dict[str, tuple[int, int, int]]] = {
    "valley": {
        "fill": (96, 68, 48),
        "fill_dark": (70, 48, 34),
        "top": (82, 188, 78),
        "top_hi": (145, 232, 112),
        "brick": (182, 92, 54),
        "brick_hi": (218, 128, 78),
        "bridge": (162, 108, 56),
        "ladder": (196, 146, 82),
        "pipe": (54, 186, 82),
        "pipe_hi": (128, 236, 138),
    },
    "desert": {
        "fill": (184, 132, 68),
        "fill_dark": (146, 98, 46),
        "top": (244, 202, 112),
        "top_hi": (255, 232, 165),
        "brick": (208, 148, 74),
        "brick_hi": (242, 188, 108),
        "bridge": (176, 120, 62),
        "ladder": (215, 168, 92),
        "pipe": (196, 142, 48),
        "pipe_hi": (248, 212, 115),
    },
    "volcano": {
        "fill": (58, 38, 44),
        "fill_dark": (38, 24, 30),
        "top": (232, 92, 42),
        "top_hi": (255, 178, 72),
        "brick": (122, 52, 48),
        "brick_hi": (188, 86, 58),
        "bridge": (94, 58, 62),
        "ladder": (175, 112, 82),
        "pipe": (175, 58, 44),
        "pipe_hi": (248, 124, 68),
    },
    "glacier": {
        "fill": (96, 142, 178),
        "fill_dark": (68, 108, 145),
        "top": (202, 242, 255),
        "top_hi": (242, 252, 255),
        "brick": (118, 178, 215),
        "brick_hi": (182, 232, 255),
        "bridge": (148, 214, 242),
        "ladder": (185, 228, 248),
        "pipe": (64, 175, 218),
        "pipe_hi": (152, 234, 255),
    },
    "cyber": {
        "fill": (32, 28, 66),
        "fill_dark": (20, 18, 46),
        "top": (75, 238, 255),
        "top_hi": (195, 252, 255),
        "brick": (78, 52, 142),
        "brick_hi": (156, 98, 245),
        "bridge": (58, 188, 225),
        "ladder": (92, 238, 255),
        "pipe": (148, 68, 232),
        "pipe_hi": (212, 145, 255),
    },
    "void_core": {
        "fill": (34, 20, 56),
        "fill_dark": (22, 12, 38),
        "top": (248, 192, 68),
        "top_hi": (255, 235, 145),
        "brick": (96, 48, 136),
        "brick_hi": (186, 102, 245),
        "bridge": (145, 86, 202),
        "ladder": (245, 198, 86),
        "pipe": (196, 138, 42),
        "pipe_hi": (255, 222, 118),
    },
}

_tile_surf_cache: dict[tuple, pygame.Surface] = {}
_biome_atlas_cache: dict[tuple[str, int], pygame.Surface] = {}


def clear_tile_cache() -> None:
    _tile_surf_cache.clear()
    _biome_atlas_cache.clear()


def get_biome_tile_atlas(map_id: str, ts: int = gs.TILE_SIZE) -> pygame.Surface:
    """Pre-bake 1 Biome Tile Atlas surface (13 tile slots x 2 air-above rows) for optimal 60FPS blitting."""
    key = (map_id, int(ts))
    atlas = _biome_atlas_cache.get(key)
    if atlas is not None:
        return atlas
    atlas = pygame.Surface((ts * 13, ts * 2), pygame.SRCALPHA)
    for ttype in range(1, 13):
        atlas.blit(_get_cached_tile_surface(map_id, ttype, False, ts), (ttype * ts, 0))
        atlas.blit(_get_cached_tile_surface(map_id, ttype, True, ts), (ttype * ts, ts))
    _biome_atlas_cache[key] = atlas
    return atlas


def _get_palette(map_id: str) -> dict[str, tuple[int, int, int]]:
    return BIOME_TILE_PALETTES.get(map_id, BIOME_TILE_PALETTES["valley"])


def _get_cached_tile_surface(map_id: str, tile_type: int, has_air_above: bool, ts: int) -> pygame.Surface:
    key = (map_id, int(tile_type), bool(has_air_above), ts)
    cached = _tile_surf_cache.get(key)
    if cached is not None:
        return cached
    if len(_tile_surf_cache) > 256:
        _tile_surf_cache.clear()

    pal = _get_palette(map_id)
    surf = pygame.Surface((ts, ts), pygame.SRCALPHA)
    ink = (18, 14, 28)

    if tile_type == TileType.SOLID:
        # Cố gắng ghép tile gốc làm kết cấu nền rồi vẽ lớp mặt trên sắc nét
        cfg = get_map_config(map_id)
        raw_tile = load_image(cfg.tile_path, (ts, ts))
        if raw_tile is not None and not has_air_above:
            surf.blit(raw_tile, (0, 0))
            tint = pygame.Surface((ts, ts), pygame.SRCALPHA)
            tint.fill((*pal["fill_dark"], 110))
            surf.blit(tint, (0, 0))
        else:
            pygame.draw.rect(surf, pal["fill"], (0, 0, ts, ts))
            # Họa tiết đá/gạch ngầm tinh tế
            pygame.draw.rect(surf, pal["fill_dark"], (4, 14, ts // 2 - 6, 12), border_radius=2)
            pygame.draw.rect(surf, pal["fill_dark"], (ts // 2 + 2, 28, ts // 2 - 6, 12), border_radius=2)
        if has_air_above:
            cap_h = 11
            pygame.draw.rect(surf, pal["top"], (0, 0, ts, cap_h))
            pygame.draw.rect(surf, pal["top_hi"], (0, 0, ts, 4))
            pygame.draw.line(surf, ink, (0, cap_h), (ts, cap_h), 2)
            pygame.draw.line(surf, ink, (0, 0), (ts, 0), 2)
        else:
            pygame.draw.rect(surf, pal["fill_dark"], (0, 0, ts, ts), 1)

    elif tile_type == TileType.ICE:
        pygame.draw.rect(surf, (132, 212, 245), (0, 0, ts, ts))
        pygame.draw.rect(surf, (215, 248, 255), (0, 0, ts, 9))
        pygame.draw.line(surf, (255, 255, 255), (6, 16), (20, 6), 3)
        pygame.draw.line(surf, (255, 255, 255), (22, 34), (40, 16), 2)
        pygame.draw.rect(surf, (42, 96, 138), (0, 0, ts, ts), 2)

    elif tile_type in (TileType.CONVEYOR_R, TileType.CONVEYOR_L):
        pygame.draw.rect(surf, (36, 40, 72), (0, 0, ts, ts))
        pygame.draw.rect(surf, (75, 232, 255), (0, 0, ts, 7))
        pygame.draw.rect(surf, (18, 20, 38), (0, 0, ts, ts), 2)
        d = 1 if tile_type == TileType.CONVEYOR_R else -1
        cy = ts // 2 + 2
        for cx in (14, 34):
            pts = [(cx - 5 * d, cy - 6), (cx + 5 * d, cy), (cx - 5 * d, cy + 6)]
            pygame.draw.lines(surf, (255, 218, 72), False, pts, 3)

    elif tile_type == TileType.ONE_WAY:
        # Bệ gỗ/kim loại 1 chiều mảnh sắc nét ở phía trên ô
        bar_h = 16
        pygame.draw.rect(surf, pal["bridge"], (0, 0, ts, bar_h), border_radius=4)
        pygame.draw.rect(surf, pal["top_hi"], (2, 2, ts - 4, 4), border_radius=2)
        pygame.draw.rect(surf, ink, (0, 0, ts, bar_h), 2, border_radius=4)
        for bx in (10, ts - 10):
            pygame.draw.circle(surf, pal["fill_dark"], (bx, 9), 2)

    elif tile_type == TileType.LADDER:
        col = pal["ladder"]
        hi = pal["top_hi"]
        # 2 thanh dọc + 4 bậc ngang
        pygame.draw.rect(surf, col, (7, 0, 6, ts))
        pygame.draw.rect(surf, col, (ts - 13, 0, 6, ts))
        pygame.draw.rect(surf, ink, (7, 0, 6, ts), 1)
        pygame.draw.rect(surf, ink, (ts - 13, 0, 6, ts), 1)
        for ry in (6, 18, 30, 42):
            pygame.draw.rect(surf, hi, (11, ry, ts - 22, 5), border_radius=2)
            pygame.draw.rect(surf, ink, (11, ry, ts - 22, 5), 1, border_radius=2)

    elif tile_type == TileType.BRICK:
        pygame.draw.rect(surf, pal["brick"], (0, 0, ts, ts), border_radius=3)
        pygame.draw.rect(surf, pal["brick_hi"], (2, 2, ts - 4, 5))
        # Đường mạch vữa gạch cổ điển
        pygame.draw.line(surf, ink, (0, ts // 2), (ts, ts // 2), 2)
        pygame.draw.line(surf, ink, (ts // 2, 0), (ts // 2, ts // 2), 2)
        pygame.draw.line(surf, ink, (ts // 4, ts // 2), (ts // 4, ts), 2)
        pygame.draw.line(surf, ink, (3 * ts // 4, ts // 2), (3 * ts // 4, ts), 2)
        pygame.draw.rect(surf, ink, (0, 0, ts, ts), 2, border_radius=3)

    elif tile_type in (TileType.QUESTION, TileType.QUESTION_MULTI):
        # Khối Hổ Phách Cổ Tự theo Biome (Ancient Amber Relic Cube — bản sắc riêng của DinoRacer, không dùng dấu '?' Mario!)
        is_royal = (tile_type == TileType.QUESTION_MULTI)
        biome_amber: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] = {
            "valley": ((236, 152, 34), (255, 224, 118), (118, 62, 18)),
            "desert": ((242, 168, 42), (255, 236, 138), (138, 72, 20)),
            "volcano": ((238, 86, 36), (255, 198, 82), (112, 28, 18)),
            "glacier": ((76, 194, 242), (218, 248, 255), (34, 96, 146)),
            "cyber": ((52, 214, 245), (195, 252, 255), (42, 46, 128)),
            "void_core": ((178, 82, 242), (255, 222, 108), (74, 26, 118)),
        }
        base, hi, rim = biome_amber.get(map_id, biome_amber["valley"])
        if is_royal:
            base = (255, 142, 36)
            hi = (255, 242, 146)
            rim = (138, 52, 14)

        # Khung đá cổ chạm khắc vát góc chứa lõi hổ phách tinh thể
        pygame.draw.rect(surf, rim, (0, 0, ts, ts), border_radius=7)
        pygame.draw.rect(surf, base, (3, 3, ts - 6, ts - 6), border_radius=5)
        # Bề mặt pha lê đa giác sáng phía trên
        pygame.draw.polygon(surf, hi, [(5, 5), (ts - 5, 5), (ts - 10, 12), (10, 12)])
        # Viền nứt tinh thể góc
        for cx_c, cy_c in ((6, 6), (ts - 6, 6), (6, ts - 6), (ts - 6, ts - 6)):
            pygame.draw.rect(surf, hi, (cx_c - 2, cy_c - 2, 4, 4))

        # Cổ tự (Biome Rune Emblem) phát sáng giữa khối hổ phách
        cx, cy = ts // 2, ts // 2
        rune_dk = (48, 22, 14)
        rune_hi = (255, 250, 224)
        if is_royal:
            # Tinh thể 3 đỉnh Hoàng Kim
            pts = [(cx, cy - 11), (cx + 11, cy), (cx, cy + 11), (cx - 11, cy)]
            pygame.draw.polygon(surf, rune_dk, [(x + 1, y + 1) for x, y in pts])
            pygame.draw.polygon(surf, rune_hi, pts)
            pygame.draw.polygon(surf, base, [(cx, cy - 5), (cx + 5, cy), (cx, cy + 5), (cx - 5, cy)])
        elif map_id == "valley":
            # Móng vuốt khủng long 3 vạch cổ đại
            for ox_c, h_c in ((-7, 13), (0, 17), (7, 13)):
                pygame.draw.rect(surf, rune_dk, (cx + ox_c - 1, cy - h_c // 2 + 1, 4, h_c))
                pygame.draw.rect(surf, rune_hi, (cx + ox_c - 2, cy - h_c // 2, 4, h_c))
        elif map_id == "desert":
            # Bọ hung mặt trời sa mạc
            pygame.draw.circle(surf, rune_dk, (cx + 1, cy + 1), 9)
            pygame.draw.circle(surf, rune_hi, (cx, cy), 8)
            pygame.draw.circle(surf, base, (cx, cy), 4)
            pygame.draw.line(surf, rune_hi, (cx - 12, cy), (cx + 12, cy), 3)
        elif map_id == "volcano":
            # Cổ tự ngọn lửa lõi magma
            pts = [(cx, cy - 12), (cx + 9, cy + 3), (cx + 4, cy + 11), (cx - 4, cy + 11), (cx - 9, cy + 3)]
            pygame.draw.polygon(surf, rune_dk, [(x + 1, y + 1) for x, y in pts])
            pygame.draw.polygon(surf, rune_hi, pts)
            pygame.draw.polygon(surf, base, [(cx, cy - 3), (cx + 4, cy + 7), (cx - 4, cy + 7)])
        elif map_id == "glacier":
            # Bông tinh thể băng 6 nhánh
            pygame.draw.line(surf, rune_hi, (cx, cy - 11), (cx, cy + 11), 3)
            pygame.draw.line(surf, rune_hi, (cx - 10, cy - 6), (cx + 10, cy + 6), 3)
            pygame.draw.line(surf, rune_hi, (cx - 10, cy + 6), (cx + 10, cy - 6), 3)
            pygame.draw.circle(surf, rune_dk, (cx, cy), 3)
        elif map_id == "cyber":
            # Vi mạch lục giác neon
            pts = [(cx - 8, cy - 5), (cx, cy - 10), (cx + 8, cy - 5), (cx + 8, cy + 5), (cx, cy + 10), (cx - 8, cy + 5)]
            pygame.draw.polygon(surf, rune_hi, pts, 3)
            pygame.draw.rect(surf, rune_hi, (cx - 3, cy - 3, 6, 6))
        else:  # void_core
            # Con mắt thời không hư không
            pygame.draw.polygon(surf, rune_hi, [(cx - 12, cy), (cx, cy - 8), (cx + 12, cy), (cx, cy + 8)])
            pygame.draw.circle(surf, rune_dk, (cx, cy), 4)
            pygame.draw.circle(surf, hi, (cx, cy), 2)

        pygame.draw.rect(surf, ink, (0, 0, ts, ts), 2, border_radius=7)

    elif tile_type == TileType.USED_BLOCK:
        # Đá cổ vật đã khai mở (nứt phong hóa theo Biome, không còn đinh tán Mario)
        stone = tuple(max(38, min(140, (c + 86) // 2)) for c in pal["fill_dark"])
        stone_hi = tuple(min(175, c + 24) for c in stone)
        pygame.draw.rect(surf, stone, (0, 0, ts, ts), border_radius=6)
        pygame.draw.rect(surf, stone_hi, (3, 3, ts - 6, 6), border_radius=2)
        # Vết nứt cổ vật đã mở ở giữa
        pygame.draw.lines(surf, ink, False, [(10, 14), (20, 24), (28, 22), (38, 34)], 2)
        pygame.draw.line(surf, ink, (24, 24), (16, 36), 2)
        pygame.draw.rect(surf, ink, (0, 0, ts, ts), 2, border_radius=6)

    elif tile_type == TileType.SPIKES:
        # 3 mũi gai thép sắc bén nằm nửa dưới ô
        w3 = ts // 3
        for i in range(3):
            x0 = i * w3
            pts = [(x0 + 1, ts), (x0 + w3 // 2, ts // 2 - 4), (x0 + w3 - 1, ts)]
            pygame.draw.polygon(surf, (215, 224, 238), pts)
            pygame.draw.polygon(surf, (255, 78, 92), [(x0 + w3 // 2, ts // 2 - 4), (x0 + w3 // 2 - 3, ts // 2 + 6), (x0 + w3 // 2 + 3, ts // 2 + 6)])
            pygame.draw.polygon(surf, ink, pts, 2)

    elif tile_type == TileType.LAVA:
        pygame.draw.rect(surf, (238, 66, 22), (0, 6, ts, ts - 6))
        pygame.draw.rect(surf, (255, 198, 62), (0, 6, ts, 9))
        pygame.draw.line(surf, (255, 245, 165), (4, 9), (ts - 4, 9), 2)

    _tile_surf_cache[key] = surf
    return surf


@dataclass
class InteractiveBlock:
    """Khối gạch động (? hoặc Brick) hỗ trợ nảy lò xo khi húc đầu và sinh phần thưởng."""
    col: int
    row: int
    tile_type: int
    reward: str = "coin"      # "coin" | "powerup" | "shield" | "sword" | "double_jump" | "heart" | "energy_orb" | "fever_star"
    hits_left: int = 1
    bump_offset: float = 0.0
    bump_vel: float = 0.0

    def update(self, dt: float) -> None:
        if self.bump_offset < 0.0 or self.bump_vel != 0.0:
            self.bump_vel += 950.0 * dt
            self.bump_offset += self.bump_vel * dt
            if self.bump_offset >= 0.0:
                self.bump_offset = 0.0
                self.bump_vel = 0.0

    def trigger_bump(self, strong: bool = False) -> tuple[Optional[str], bool]:
        """Trả về (reward_kind_or_None, shattered_brick).
        Quy tắc chuẩn Mario:
        - BRICK: nhân vật nhỏ (không FEVER) chỉ nảy/rung gạch, KHÔNG vỡ!
                 nhân vật to (colossal_mode) hoặc FEVER/Ground Pound thì phá vỡ gạch!
        - QUESTION / QUESTION_MULTI: nảy lên, nhả vật phẩm/xu, hóa xám USED_BLOCK khi hết lượt.
        """
        if self.tile_type == TileType.BRICK:
            if strong:
                return ("coin" if self.reward == "coin_hidden" else None), True
            self.bump_vel = -180.0
            self.bump_offset = -3.0
            if self.reward == "coin_hidden" and self.hits_left > 0:
                self.hits_left -= 1
                self.reward = "none"
                return "coin", False
            return None, False

        if self.tile_type in (TileType.QUESTION, TileType.QUESTION_MULTI):
            if self.hits_left <= 0:
                return None, False
            self.hits_left -= 1
            self.bump_vel = -210.0
            self.bump_offset = -3.0
            reward = self.reward
            if self.hits_left <= 0:
                self.tile_type = int(TileType.USED_BLOCK)
            return reward, False
        return None, False


class TileMap:
    """Lưới bản đồ TileMap chuẩn 48px truy vấn O(1) cho va chạm & vẽ tối ưu theo khung Camera."""

    def __init__(self, cols: int, rows: int, map_id: str = "valley", tile_size: int = gs.TILE_SIZE) -> None:
        self.cols: int = int(cols)
        self.rows: int = int(rows)
        self.tile_size: int = int(tile_size)
        self.map_id: str = map_id
        self.grid: list[list[int]] = [[int(TileType.EMPTY)] * self.cols for _ in range(self.rows)]
        self.blocks: dict[tuple[int, int], InteractiveBlock] = {}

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
        return int(TileType.EMPTY)

    def set_tile(self, col: int, row: int, tile_type: int, reward: str = "coin", hits: int = 1) -> None:
        if not self.in_bounds(col, row):
            return
        t_val = int(tile_type)
        self.grid[row][col] = t_val
        if t_val in (TileType.BRICK, TileType.QUESTION, TileType.QUESTION_MULTI):
            h = 5 if t_val == TileType.QUESTION_MULTI else max(1, int(hits))
            self.blocks[(col, row)] = InteractiveBlock(col, row, t_val, reward=reward, hits_left=h)
        elif (col, row) in self.blocks:
            del self.blocks[(col, row)]

    def is_solid(self, col: int, row: int) -> bool:
        return self.get_tile(col, row) in SOLID_TILES

    def tile_rect(self, col: int, row: int) -> pygame.Rect:
        ts = self.tile_size
        return pygame.Rect(col * ts, row * ts, ts, ts)

    def query_solid_tiles(self, rect: pygame.Rect) -> list[tuple[int, int, int, pygame.Rect]]:
        ts = self.tile_size
        c0 = max(0, rect.left // ts)
        c1 = min(self.cols - 1, (rect.right - 1) // ts)
        r0 = max(0, rect.top // ts)
        r1 = min(self.rows - 1, (rect.bottom - 1) // ts)
        out: list[tuple[int, int, int, pygame.Rect]] = []
        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            for c in range(c0, c1 + 1):
                tt = row_data[c]
                if tt in SOLID_TILES:
                    out.append((c, r, tt, pygame.Rect(c * ts, r * ts, ts, ts)))
        return out

    def query_oneway_tiles(self, rect: pygame.Rect) -> list[tuple[int, int, pygame.Rect]]:
        ts = self.tile_size
        c0 = max(0, rect.left // ts)
        c1 = min(self.cols - 1, (rect.right - 1) // ts)
        r0 = max(0, rect.top // ts)
        r1 = min(self.rows - 1, (rect.bottom - 1) // ts)
        out: list[tuple[int, int, pygame.Rect]] = []
        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            for c in range(c0, c1 + 1):
                tt = row_data[c]
                if tt == TileType.ONE_WAY:
                    out.append((c, r, pygame.Rect(c * ts, r * ts, ts, 16)))
                elif tt == TileType.LADDER and self.get_tile(c, r - 1) != TileType.LADDER:
                    # Đỉnh thang đóng vai trò bệ đứng 1 chiều để bước ra mượt mà!
                    out.append((c, r, pygame.Rect(c * ts, r * ts, ts, 12)))
        return out

    def is_overlapping_ladder(self, rect: pygame.Rect) -> tuple[bool, float]:
        """Trả về (có chạm thang hay không, tọa độ X tâm thang gần nhất)."""
        ts = self.tile_size
        c0 = max(0, rect.left // ts)
        c1 = min(self.cols - 1, (rect.right - 1) // ts)
        r0 = max(0, rect.top // ts)
        r1 = min(self.rows - 1, (rect.bottom - 1) // ts)
        best_cx = 0.0
        best_dist = 999999.0
        found = False
        rcx = rect.centerx
        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            for c in range(c0, c1 + 1):
                if row_data[c] == TileType.LADDER:
                    cx = c * ts + ts * 0.5
                    dist = abs(cx - rcx)
                    if dist < best_dist:
                        best_dist = dist
                        best_cx = cx
                        found = True
        return found, best_cx

    def query_damaging_tiles(self, rect: pygame.Rect) -> list[tuple[int, int, int, pygame.Rect]]:
        ts = self.tile_size
        c0 = max(0, rect.left // ts)
        c1 = min(self.cols - 1, (rect.right - 1) // ts)
        r0 = max(0, rect.top // ts)
        r1 = min(self.rows - 1, (rect.bottom - 1) // ts)
        out: list[tuple[int, int, int, pygame.Rect]] = []
        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            for c in range(c0, c1 + 1):
                tt = row_data[c]
                if tt == TileType.SPIKES:
                    sr = pygame.Rect(c * ts + 6, r * ts + ts // 2, ts - 12, ts // 2)
                    if rect.colliderect(sr):
                        out.append((c, r, tt, sr))
                elif tt == TileType.LAVA:
                    lr = pygame.Rect(c * ts + 2, r * ts + 10, ts - 4, ts - 10)
                    if rect.colliderect(lr):
                        out.append((c, r, tt, lr))
        return out

    def bump_block(self, col: int, row: int, strong: bool = False) -> tuple[Optional[str], bool]:
        """Xử lý húc đầu từ dưới lên hoặc Đập Đất / Chém Kiếm lên gạch."""
        blk = self.blocks.get((col, row))
        if blk is None:
            return None, False
        reward, shattered = blk.trigger_bump(strong=strong)
        if shattered:
            self.grid[row][col] = int(TileType.EMPTY)
            del self.blocks[(col, row)]
        else:
            self.grid[row][col] = int(blk.tile_type)
        return reward, shattered

    def smash_brick_at(self, col: int, row: int) -> bool:
        """Phá vỡ gạch nứt ngay lập tức (dùng cho Ground Pound, Kiếm, Colossal Slime, FEVER)."""
        if self.get_tile(col, row) != TileType.BRICK:
            return False
        self.grid[row][col] = int(TileType.EMPTY)
        self.blocks.pop((col, row), None)
        return True

    def extend_columns(self, extra_cols: int) -> int:
        """Mở rộng thêm cột sang bên phải (dùng cho Endless Platformer streaming)."""
        old_cols = self.cols
        for r in range(self.rows):
            self.grid[r].extend([int(TileType.EMPTY)] * extra_cols)
        self.cols += extra_cols
        return old_cols

    def update(self, dt: float) -> None:
        for blk in self.blocks.values():
            blk.update(dt)

    def draw(
        self,
        screen: pygame.Surface,
        cam_x: float,
        cam_y: float,
        view_w: int = gs.SCREEN_WIDTH,
        view_h: int = gs.SCREEN_HEIGHT,
        time_sec: float = 0.0,
    ) -> None:
        ts = self.tile_size
        c0 = max(0, int(cam_x // ts) - 1)
        c1 = min(self.cols - 1, int((cam_x + view_w) // ts) + 1)
        r0 = max(0, int(cam_y // ts) - 1)
        r1 = min(self.rows - 1, int((cam_y + view_h) // ts) + 1)
        icx, icy = int(round(cam_x)), int(round(cam_y))
        atlas = get_biome_tile_atlas(self.map_id, ts)
        pal = _get_palette(self.map_id)

        for r in range(r0, r1 + 1):
            row_data = self.grid[r]
            sy_base = r * ts - icy
            for c in range(c0, c1 + 1):
                tt = row_data[c]
                if tt == TileType.EMPTY:
                    continue
                sx = c * ts - icx
                sy = sy_base
                blk = self.blocks.get((c, r))
                if blk is not None and blk.bump_offset != 0.0:
                    sy += int(round(blk.bump_offset))

                has_air_above = (r == 0) or (self.grid[r - 1][c] not in SOLID_TILES)
                atlas_y = ts if has_air_above else 0
                screen.blit(atlas, (sx, sy), (tt * ts, atlas_y, ts, ts))

                # Animated swaying grass blades on exposed top SOLID tiles
                if tt == TileType.SOLID and has_air_above:
                    sway = int(round(math.sin(time_sec * 3.4 + c * 0.9) * 2.0))
                    for gx in (8, 24, 38):
                        pygame.draw.line(screen, pal["top_hi"], (sx + gx, sy), (sx + gx + sway, sy - 4), 2)

                # Hiệu ứng ánh sáng nhịp thở pha lê Hổ Phách hoặc sóng dung nham
                if tt in (TileType.QUESTION, TileType.QUESTION_MULTI):
                    phase = (int(time_sec * 5.0) + c) % 6
                    if phase in (0, 1):
                        glow_col = (255, 248, 192) if tt == TileType.QUESTION_MULTI else (255, 242, 168)
                        pygame.draw.rect(screen, glow_col, (sx + 2, sy + 2, ts - 4, ts - 4), 2, border_radius=6)
                elif tt == TileType.LAVA:
                    wave = int(round(math.sin(time_sec * 6.0 + c * 1.1) * 3))
                    pygame.draw.circle(screen, (255, 232, 110), (sx + ts // 2, sy + 10 + wave), 4)


class MovingPlatform:
    """Bệ di chuyển ngang / dọc mượt mà, kéo theo nhân vật đứng bên trên (không bị trượt)."""

    def __init__(
        self,
        start_x: float,
        start_y: float,
        end_x: float,
        end_y: float,
        width: int = 144,
        height: int = 24,
        speed: float = 115.0,
        one_way: bool = True,
        map_id: str = "valley",
    ) -> None:
        self.start_x = float(start_x)
        self.start_y = float(start_y)
        self.end_x = float(end_x)
        self.end_y = float(end_y)
        self.x = self.start_x
        self.y = self.start_y
        self.width = int(width)
        self.height = int(height)
        self.speed = float(speed)
        self.one_way = bool(one_way)
        self.map_id = map_id
        self.dx: float = 0.0
        self.dy: float = 0.0
        self._phase: float = 0.0
        dist = math.hypot(self.end_x - self.start_x, self.end_y - self.start_y)
        self._omega: float = (self.speed / max(16.0, dist)) * math.pi

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        prev_x, prev_y = self.x, self.y
        self._phase += dt * self._omega
        t = 0.5 - 0.5 * math.cos(self._phase)
        self.x = self.start_x + (self.end_x - self.start_x) * t
        self.y = self.start_y + (self.end_y - self.start_y) * t
        self.dx = self.x - prev_x
        self.dy = self.y - prev_y

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        r = pygame.Rect(int(self.x - ox), int(self.y - oy), self.width, self.height)
        if r.right < -20 or r.left > gs.SCREEN_WIDTH + 20:
            return
        pal = _get_palette(self.map_id)
        # Vẽ đường ray mờ nối điểm đầu & cuối để người chơi đọc quỹ đạo tức thì!
        sx, sy = int(self.start_x + self.width * 0.5 - ox), int(self.start_y + self.height * 0.5 - oy)
        ex, ey = int(self.end_x + self.width * 0.5 - ox), int(self.end_y + self.height * 0.5 - oy)
        pygame.draw.line(screen, pal["fill_dark"], (sx, sy), (ex, ey), 2)
        pygame.draw.circle(screen, pal["top"], (sx, sy), 4)
        pygame.draw.circle(screen, pal["top"], (ex, ey), 4)

        pygame.draw.rect(screen, pal["bridge"], r, border_radius=6)
        pygame.draw.rect(screen, pal["top_hi"], (r.x + 3, r.y + 2, r.width - 6, 5), border_radius=3)
        pygame.draw.rect(screen, (18, 16, 28), r, 2, border_radius=6)


class CrumblingPlatform:
    """Cầu sập kiểu Mario: rung lắc 0.55s sau khi dẫm lên rồi rơi sụp và tự hồi phục sau 3.5s."""

    def __init__(self, x: float, y: float, width: int = 96, height: int = 24, map_id: str = "volcano") -> None:
        self.origin_x = float(x)
        self.origin_y = float(y)
        self.x = self.origin_x
        self.y = self.origin_y
        self.width = int(width)
        self.height = int(height)
        self.map_id = map_id
        self.state: str = "idle"  # "idle" | "shaking" | "falling" | "respawning"
        self.timer: float = 0.0
        self.vy: float = 0.0

    def is_solid_now(self) -> bool:
        return self.state in ("idle", "shaking")

    def trigger_step(self) -> None:
        if self.state == "idle":
            self.state = "shaking"
            self.timer = 0.55

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        if self.state == "shaking":
            self.timer -= dt
            if self.timer <= 0.0:
                self.state = "falling"
                self.vy = 40.0
                self.timer = 0.75
        elif self.state == "falling":
            self.vy += 1200.0 * dt
            self.y += self.vy * dt
            self.timer -= dt
            if self.timer <= 0.0:
                self.state = "respawning"
                self.timer = 3.2
        elif self.state == "respawning":
            self.timer -= dt
            if self.timer <= 0.0:
                self.x = self.origin_x
                self.y = self.origin_y
                self.vy = 0.0
                self.state = "idle"

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        if self.state == "respawning":
            return
        ox, oy = camera_offset
        jx = int(math.sin(self.timer * 55.0) * 3) if self.state == "shaking" else 0
        r = pygame.Rect(int(self.x - ox) + jx, int(self.y - oy), self.width, self.height)
        if r.right < -20 or r.left > gs.SCREEN_WIDTH + 20:
            return
        pal = _get_palette(self.map_id)
        col = (245, 118, 62) if self.state == "shaking" else pal["brick"]
        pygame.draw.rect(screen, col, r, border_radius=5)
        pygame.draw.line(screen, (24, 18, 28), (r.x + r.width // 3, r.y), (r.x + r.width // 3 + 6, r.bottom), 2)
        pygame.draw.line(screen, (24, 18, 28), (r.x + 2 * r.width // 3, r.y), (r.x + 2 * r.width // 3 - 5, r.bottom), 2)
        pygame.draw.rect(screen, (18, 14, 26), r, 2, border_radius=5)


class WarpPipe:
    """Ống dịch chuyển bí mật kiểu Mario dẫn vào Phòng Kho Báu ngầm hoặc quay lại màn chính!"""

    def __init__(
        self,
        x: float,
        y: float,
        width: int = 96,
        height: int = 96,
        pipe_id: str = "pipe_in",
        target_room: str = "bonus",
        exit_x: float = 0.0,
        exit_y: float = 0.0,
        interactive: bool = True,
        map_id: str = "valley",
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.width = int(width)
        self.height = int(height)
        self.pipe_id = pipe_id
        self.target_room = target_room
        self.exit_x = float(exit_x)
        self.exit_y = float(exit_y)
        self.interactive = bool(interactive)
        self.map_id = map_id

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def can_enter(self, dino_rect: pygame.Rect) -> bool:
        """True nếu nhân vật đang đứng vững chính giữa miệng ống."""
        if not self.interactive:
            return False
        top_zone = pygame.Rect(int(self.x + 12), int(self.y - 12), self.width - 24, 18)
        return dino_rect.colliderect(top_zone) and abs(dino_rect.bottom - self.y) <= 10

    def draw(
        self,
        screen: pygame.Surface,
        camera_offset: tuple[int, int] = (0, 0),
        show_prompt: bool = False,
        prompt_text: str = "[↓]",
    ) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -20 or sx > gs.SCREEN_WIDTH + 20:
            return
        pal = _get_palette(self.map_id)
        body_col = pal["pipe"]
        hi_col = pal["pipe_hi"]
        dark_col = tuple(max(10, c - 45) for c in body_col)
        ink = (18, 16, 26)

        lip_h = 26
        # Thân ống hẹp hơn miệng ống 10px mỗi bên
        body_r = pygame.Rect(sx + 8, sy + lip_h - 2, self.width - 16, self.height - lip_h + 2)
        pygame.draw.rect(screen, body_col, body_r)
        pygame.draw.rect(screen, hi_col, (body_r.x + 8, body_r.y, 12, body_r.height))
        pygame.draw.rect(screen, dark_col, (body_r.right - 14, body_r.y, 14, body_r.height))
        pygame.draw.rect(screen, ink, body_r, 2)

        # Miệng ống phía trên
        lip_r = pygame.Rect(sx, sy, self.width, lip_h)
        pygame.draw.rect(screen, body_col, lip_r, border_radius=4)
        pygame.draw.rect(screen, hi_col, (lip_r.x + 8, lip_r.y + 3, 14, lip_h - 6))
        pygame.draw.rect(screen, dark_col, (lip_r.right - 16, lip_r.y + 2, 14, lip_h - 4))
        pygame.draw.rect(screen, ink, lip_r, 2, border_radius=4)

        if show_prompt:
            f = get_cached_font("vn", 16, bold=True)
            tag = f.render(prompt_text, True, (255, 240, 120))
            bg = pygame.Rect(0, 0, tag.get_width() + 14, 24)
            bg.center = (sx + self.width // 2, sy - 20)
            pygame.draw.rect(screen, (20, 26, 48), bg, border_radius=6)
            pygame.draw.rect(screen, (255, 220, 85), bg, 2, border_radius=6)
            screen.blit(tag, tag.get_rect(center=bg.center))


class CheckpointFlag:
    """Cờ Checkpoint giữa màn: chạm qua để lưu vị trí hồi sinh an toàn!"""

    def __init__(self, x: float, ground_y: float) -> None:
        self.x = float(x)
        self.ground_y = float(ground_y)
        self.height = 110
        self.activated: bool = False
        self._anim: float = 0.0

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 16), int(self.ground_y - self.height), 48, self.height)

    def update(self, dt: float) -> None:
        self._anim += dt

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx = int(self.x - ox)
        gy = int(self.ground_y - oy)
        if sx < -60 or sx > gs.SCREEN_WIDTH + 60:
            return
        top_y = gy - self.height
        # Đế cột + thân cột
        pygame.draw.rect(screen, (62, 68, 92), (sx - 12, gy - 12, 24, 12), border_radius=3)
        pygame.draw.rect(screen, (230, 236, 250), (sx - 3, top_y, 6, self.height - 10))
        pygame.draw.circle(screen, (255, 215, 70), (sx, top_y), 6)
        # Lá cờ đổi từ đỏ nhạt sang xanh ngọc sáng khi đã kích hoạt!
        col = (72, 242, 152) if self.activated else (232, 72, 92)
        wave = int(math.sin(self._anim * 8.0) * 4) if self.activated else 0
        flag_y = top_y + (8 if self.activated else 42)
        pts = [(sx + 3, flag_y), (sx + 42, flag_y + 12 + wave), (sx + 3, flag_y + 26)]
        pygame.draw.polygon(screen, col, pts)
        pygame.draw.polygon(screen, (20, 18, 30), pts, 2)


class GoalFlagpole:
    """Cột Cờ Về Đích kiểu Mario: nhảy bám càng cao thưởng điểm & xu càng lớn!"""

    def __init__(self, x: float, ground_y: float, height: int = 288) -> None:
        self.x = float(x)
        self.ground_y = float(ground_y)
        self.height = int(height)
        self.reached: bool = False
        self.crossed: bool = False  # Tương thích tên thuộc tính cũ
        self.bonus_ratio: float = 0.0
        self.flag_y: float = float(ground_y - height + 18)
        self._anim: float = 0.0

    def get_pole_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - 14), int(self.ground_y - self.height), 28, self.height)

    def trigger_grab(self, dino_center_y: float) -> float:
        """Tính tỷ lệ chiều cao bám cờ (0.0 đáy -> 1.0 đỉnh cột cờ!)."""
        if self.reached:
            return self.bonus_ratio
        self.reached = True
        top_y = self.ground_y - self.height
        raw = (self.ground_y - dino_center_y) / max(1.0, float(self.height))
        self.bonus_ratio = max(0.15, min(1.0, raw))
        return self.bonus_ratio

    def update(self, dt: float) -> None:
        self._anim += dt
        if self.reached and not self.crossed:
            target = self.ground_y - 44
            self.flag_y = min(target, self.flag_y + 380.0 * dt)
            if self.flag_y >= target - 1.0:
                self.crossed = True

    def draw(
        self,
        screen: pygame.Surface,
        camera_offset: tuple[int, int] = (0, 0),
        locked_reason: str = "",
    ) -> None:
        ox, oy = camera_offset
        sx = int(self.x - ox)
        gy = int(self.ground_y - oy)
        if sx < -160 or sx > gs.SCREEN_WIDTH + 160:
            return
        top_y = gy - self.height

        # Đế đá + Cột cờ cao
        pygame.draw.rect(screen, (92, 98, 122), (sx - 20, gy - 20, 40, 20), border_radius=4)
        pygame.draw.rect(screen, (20, 18, 30), (sx - 20, gy - 20, 40, 20), 2, border_radius=4)
        pygame.draw.rect(screen, (235, 242, 255), (sx - 4, top_y, 8, self.height - 18))
        pygame.draw.rect(screen, (24, 22, 34), (sx - 4, top_y, 8, self.height - 18), 2)
        # Quả cầu vàng đỉnh cột cờ (đỏ nếu đang bị phong ấn chưa đủ nhiệm vụ!)
        orb_col = (245, 72, 86) if locked_reason else (255, 218, 62)
        pygame.draw.circle(screen, orb_col, (sx, top_y), 12)
        pygame.draw.circle(screen, (255, 252, 210), (sx - 3, top_y - 3), 4)
        pygame.draw.circle(screen, (24, 18, 28), (sx, top_y), 12, 2)

        # Lá cờ kẻ ô trắng-vàng-đỏ nổi bật (xám tối khi đang khóa nhiệm vụ)
        fy = int(self.flag_y - oy)
        wave = int(math.sin(self._anim * 6.5) * 4)
        pts = [(sx + 4, fy), (sx + 66, fy + 16 + wave), (sx + 4, fy + 38)]
        flag_main = (118, 102, 132) if locked_reason else (248, 62, 78)
        flag_inner = (176, 158, 192) if locked_reason else (255, 224, 72)
        pygame.draw.polygon(screen, flag_main, pts)
        pygame.draw.polygon(screen, flag_inner, [(sx + 8, fy + 8), (sx + 44, fy + 17 + wave // 2), (sx + 8, fy + 29)])
        pygame.draw.polygon(screen, (20, 16, 28), pts, 2)

        # Vòng phong ấn nhiệm vụ khi chưa đủ chỉ tiêu màn chơi
        if locked_reason:
            pulse = int(math.sin(self._anim * 8.0) * 3)
            seal_r = pygame.Rect(sx - 28 - pulse // 2, gy - 140, 56 + pulse, 120)
            pygame.draw.rect(screen, (255, 86, 98), seal_r, 3, border_radius=10)
            f_lock = get_cached_font("vn", 15, bold=True)
            lt = f_lock.render(locked_reason, True, (255, 232, 130))
            bg = pygame.Rect(0, 0, lt.get_width() + 18, 28)
            bg.center = (sx, top_y - 26)
            pygame.draw.rect(screen, (36, 16, 28), bg, border_radius=8)
            pygame.draw.rect(screen, (255, 88, 102), bg, 2, border_radius=8)
            screen.blit(lt, lt.get_rect(center=bg.center))

        # Cổng lâu đài mini sau cột cờ tạo cảm giác về đích chuẩn Mario!
        cx = sx + 74
        fort = pygame.Rect(cx, gy - 118, 92, 118)
        pygame.draw.rect(screen, (66, 72, 102), fort, border_radius=4)
        pygame.draw.rect(screen, (22, 20, 34), fort, 2, border_radius=4)
        for bx in range(cx, cx + 88, 22):
            pygame.draw.rect(screen, (88, 96, 132), (bx, gy - 134, 14, 18))
            pygame.draw.rect(screen, (22, 20, 34), (bx, gy - 134, 14, 18), 2)
        door = pygame.Rect(cx + 26, gy - 58, 40, 58)
        pygame.draw.rect(screen, (18, 16, 28), door, border_top_left_radius=20, border_top_right_radius=20)
        pygame.draw.rect(screen, (255, 215, 75), door, 2, border_top_left_radius=20, border_top_right_radius=20)


class StarCoin:
    """Đồng Xu Ngôi Sao lớn (3 xu ẩn/thử thách mỗi màn kiểu New Super Mario Bros!)."""

    def __init__(self, x: float, y: float, index: int = 0) -> None:
        self.x = float(x)
        self.base_y = float(y)
        self.y = float(y)
        self.index = int(index)
        self.radius = 22
        self.collected = False
        self._phase = index * 1.4

    def get_rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)

    def update(self, dt: float) -> None:
        self._phase += dt * 4.5
        self.y = self.base_y + math.sin(self._phase) * 5.0

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        if self.collected:
            return
        ox, oy = camera_offset
        cx, cy = int(self.x - ox), int(self.y - oy)
        if cx < -40 or cx > gs.SCREEN_WIDTH + 40:
            return
        r = self.radius
        spin_w = max(8, int(abs(math.cos(self._phase * 0.65)) * r))
        oval = pygame.Rect(cx - spin_w, cy - r, spin_w * 2, r * 2)
        pygame.draw.ellipse(screen, (255, 206, 48), oval)
        pygame.draw.ellipse(screen, (255, 246, 158), oval.inflate(-6, -6))
        pygame.draw.ellipse(screen, (48, 28, 10), oval, 2)
        if spin_w > 12:
            # Ngôi sao 5 cánh gọn giữa xu
            pts = []
            for k in range(10):
                ang = -math.pi * 0.5 + k * math.pi / 5.0
                rad = 10 if k % 2 == 0 else 4.5
                pts.append((cx + int(math.cos(ang) * rad * (spin_w / r)), cy + int(math.sin(ang) * rad)))
            pygame.draw.polygon(screen, (255, 148, 28), pts)
