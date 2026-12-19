"""
Particles & FloatingText - Hệ thống hạt hiệu ứng nhẹ (không cấp phát Surface mỗi frame).
"""
from __future__ import annotations

import math
import random
import pygame

from src.core.utils import get_cached_font


class Particle:
    """Hạt nổ khi nhặt vật phẩm, vỡ khiên, chém kiếm hoặc va chạm."""
    __slots__ = ("x", "y", "vx", "vy", "color", "life", "max_life", "radius")

    def __init__(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int],
        speed_scale: float = 1.0,
        radius: float = 4.5,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        angle = random.uniform(0.0, 2.0 * math.pi)
        spd = random.uniform(80.0, 260.0) * speed_scale
        self.vx = math.cos(angle) * spd
        self.vy = math.sin(angle) * spd - 60.0
        self.color = color
        self.max_life = random.uniform(0.28, 0.55)
        self.life = self.max_life
        self.radius = radius

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 420.0 * dt
        self.life -= dt
        return self.life > 0.0

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        ratio = max(0.0, self.life / self.max_life)
        r = max(1, int(self.radius * ratio))
        pygame.draw.circle(screen, self.color, (int(self.x - ox), int(self.y - oy)), r)


class BrickDebrisParticle:
    """Mảnh gạch vỡ văng xoay theo quỹ đạo parabol khi đập vỡ gạch Brick kiểu Mario."""
    __slots__ = ("x", "y", "vx", "vy", "color", "life", "max_life", "size")

    def __init__(self, x: float, y: float, vx: float, vy: float, color: tuple[int, int, int]) -> None:
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.color = color
        self.max_life = 0.65
        self.life = self.max_life
        self.size = 12

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 1450.0 * dt
        self.life -= dt
        return self.life > 0.0

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sz = max(4, int(self.size * max(0.3, self.life / self.max_life)))
        r = pygame.Rect(int(self.x - ox - sz // 2), int(self.y - oy - sz // 2), sz, sz)
        pygame.draw.rect(screen, self.color, r, border_radius=2)
        pygame.draw.rect(screen, (20, 14, 24), r, 1, border_radius=2)


class DustParticle:
    """Hạt bụi chân / vệt chạy (tô màu theo skin trail hoặc bụi mặt đất của map)."""
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "radius", "color")

    def __init__(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int] = (215, 200, 175),
        vx_dir: float = -1.0,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.vx = random.uniform(30.0, 110.0) * vx_dir
        self.vy = random.uniform(-45.0, -10.0)
        self.max_life = random.uniform(0.18, 0.34)
        self.life = self.max_life
        self.radius = random.uniform(3.0, 6.0)
        self.color = color

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0.0

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        ratio = max(0.0, self.life / self.max_life)
        r = max(1, int(self.radius * ratio))
        pygame.draw.circle(screen, self.color, (int(self.x - ox), int(self.y - oy)), r)


class FloatingText:
    """Chữ nổi thông báo phần thưởng (mở Rương, Nhảy Kép, Làm Chậm...)."""
    __slots__ = ("x", "y", "text", "color", "life", "max_life")

    def __init__(self, x: float, y: float, text: str, color: tuple[int, int, int] = (255, 230, 90)) -> None:
        self.x = float(x)
        self.y = float(y)
        self.text = text
        self.color = color
        self.max_life = 1.25
        self.life = self.max_life

    def update(self, dt: float) -> bool:
        self.y -= 52.0 * dt
        self.life -= dt
        return self.life > 0.0

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        font = get_cached_font("vn", 20, bold=True)
        sh = font.render(self.text, True, (15, 16, 28))
        surf = font.render(self.text, True, self.color)
        screen.blit(sh, (int(self.x - ox) + 2, int(self.y - oy) + 2))
        screen.blit(surf, (int(self.x - ox), int(self.y - oy)))
