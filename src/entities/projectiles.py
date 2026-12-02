"""
Projectiles - Đạn của Hero (Active Skills & Phản công Boss) và Đạn của 6 Boss (hỗ trợ Phản đòn Parry!).
"""
from __future__ import annotations

import math
import pygame

import config.settings as gs


class HeroProjectile:
    """Đạn năng lượng bắn ra từ Hero (Phi tiêu Ninja, Lõi Phản Công, Sao Băng Supernova, Đạn Phản Đòn)."""
    __slots__ = ("x", "y", "vx", "vy", "radius", "damage", "color", "kind", "alive", "pierce", "_angle")

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float = 0.0,
        radius: int = 14,
        damage: int = 20,
        color: tuple[int, int, int] = (255, 220, 80),
        kind: str = "orb",
        pierce: bool = False,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.radius = int(radius)
        self.damage = int(damage)
        self.color = color
        self.kind = kind
        self.alive = True
        self.pierce = pierce
        self._angle = 0.0

    def update(self, dt: float, target_pos: tuple[float, float] | None = None) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        if target_pos is not None and self.kind in ("counter_orb", "parried_bolt"):
            tx, ty = target_pos
            dx, dy = tx - self.x, ty - self.y
            dist = max(1.0, math.hypot(dx, dy))
            spd = 860.0
            self.vx = (dx / dist) * spd
            self.vy = (dy / dist) * spd
        self.x += self.vx * dt
        self.y += self.vy * dt
        self._angle += dt * 16.0
        if self.x > gs.SCREEN_WIDTH + 120 or self.x < -120 or self.y > gs.SCREEN_HEIGHT + 120 or self.y < -120:
            self.alive = False

    def get_rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)

    def draw(self, screen: pygame.Surface) -> None:
        cx, cy = int(self.x), int(self.y)
        if self.kind == "shuriken":
            # Phi tiêu 4 cánh xoay nhanh
            for k in range(4):
                ang = self._angle + k * (math.pi * 0.5)
                tx = cx + int(math.cos(ang) * (self.radius + 4))
                ty = cy + int(math.sin(ang) * (self.radius + 4))
                pygame.draw.line(screen, self.color, (cx, cy), (tx, ty), 5)
            pygame.draw.circle(screen, (255, 240, 240), (cx, cy), 5)
        elif self.kind == "supernova_meteor":
            pygame.draw.circle(screen, (255, 165, 45), (cx, cy), self.radius + 5)
            pygame.draw.circle(screen, (255, 245, 175), (cx, cy), self.radius - 2)
        else:
            pygame.draw.circle(screen, self.color, (cx, cy), self.radius + 3, 2)
            pygame.draw.circle(screen, self.color, (cx, cy), self.radius)
            pygame.draw.circle(screen, (255, 255, 255), (cx, cy), max(3, self.radius // 2))


class BossProjectile:
    """Đạn & chiêu thức của Boss (có thể dùng Kiếm chém Phản Đòn khi parriable=True)."""
    __slots__ = (
        "x", "y", "vx", "vy", "width", "height", "color", "kind",
        "parriable", "alive", "warn_timer", "_phase",
    )

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float = 0.0,
        width: int = 44,
        height: int = 32,
        color: tuple[int, int, int] = (255, 85, 65),
        kind: str = "bolt",
        parriable: bool = True,
        warn_timer: float = 0.0,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.width = int(width)
        self.height = int(height)
        self.color = color
        self.kind = kind          # "low_wave" | "high_bolt" | "meteor" | "laser_sweep"
        self.parriable = parriable
        self.alive = True
        self.warn_timer = float(warn_timer)
        self._phase = 0.0

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._phase += dt
        if self.warn_timer > 0.0:
            self.warn_timer = max(0.0, self.warn_timer - dt)
            return
        if self.kind == "laser_sweep":
            # Tia laser tồn tại ngắn 0.45s sau khi hết cảnh báo
            if self._phase > 1.25:
                self.alive = False
            return
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x + self.width < -60 or self.y > gs.GROUND_Y + 20:
            self.alive = False

    def is_active_hazard(self) -> bool:
        return self.alive and self.warn_timer <= 0.0

    def get_rect(self) -> pygame.Rect:
        if not self.is_active_hazard():
            return pygame.Rect(-999, -999, 1, 1)
        return pygame.Rect(int(self.x + 4), int(self.y + 4), max(8, self.width - 8), max(8, self.height - 8))

    def draw(self, screen: pygame.Surface) -> None:
        if self.kind == "laser_sweep":
            cy = int(self.y + self.height * 0.5)
            if self.warn_timer > 0.0:
                if int(self._phase * 18) % 2 == 0:
                    pygame.draw.line(screen, (255, 70, 85), (0, cy), (gs.SCREEN_WIDTH - 140, cy), 3)
            else:
                pygame.draw.rect(screen, self.color, (0, int(self.y), gs.SCREEN_WIDTH - 140, self.height))
                pygame.draw.rect(screen, (255, 245, 255), (0, cy - 5, gs.SCREEN_WIDTH - 140, 10))
            return

        if self.warn_timer > 0.0:
            cx = int(self.x + self.width * 0.5)
            pygame.draw.ellipse(screen, (255, 80, 60), (cx - 26, gs.GROUND_Y - 14, 52, 14), 3)
            return

        r = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        if self.kind == "low_wave":
            pygame.draw.arc(screen, self.color, r.inflate(10, 14), 0.2, 2.9, 6)
            pygame.draw.ellipse(screen, (255, 230, 140), r.inflate(-8, -8))
        else:
            pygame.draw.ellipse(screen, self.color, r)
            pygame.draw.ellipse(screen, (255, 245, 200), r.inflate(-14, -10))
            if self.parriable:
                # Viền sáng vàng mỏng báo hiệu có thể dùng Kiếm (T) chém phản đòn!
                pygame.draw.ellipse(screen, (255, 235, 110), r.inflate(4, 4), 2)
