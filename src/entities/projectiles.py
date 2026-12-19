"""
Projectiles - Đạn của Hero (Active Skills & Phản công Boss) và Đạn sắc nét của 6 Boss (KHÔNG bóng bóng, hỗ trợ Parry!).
- Boss meteor luôn rơi xuống phía trước xa (x >= 680) rồi trượt dọc mặt đất như đá lửa để người chơi NHẢY vượt hoặc chém Kiếm phản đòn công bằng 100%!
"""
from __future__ import annotations

import math
import pygame

import config.settings as gs
from src.core.utils import get_cached_font


class HeroProjectile:
    """Đạn năng lượng sắc nét bắn ra từ Hero (Phi tiêu Ninja, Lõi Phản Công, Sao Băng Supernova, Đạn Phản Đòn)."""
    __slots__ = (
        "x", "y", "vx", "vy", "radius", "damage", "color", "kind",
        "alive", "pierce", "_angle", "world_space", "life",
    )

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
        world_space: bool = False,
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
        self.world_space = bool(world_space)
        self.life = 2.6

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
        self.life -= dt
        if self.world_space:
            if self.life <= 0.0 or self.y > 1600 or self.y < -300:
                self.alive = False
        elif self.x > gs.SCREEN_WIDTH + 120 or self.x < -120 or self.y > gs.SCREEN_HEIGHT + 120 or self.y < -120:
            self.alive = False

    def get_rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        cx, cy = int(self.x - ox), int(self.y - oy)
        if cx < -60 or cx > gs.SCREEN_WIDTH + 60:
            return
        r = self.radius
        d = -1 if self.vx < 0 else 1
        if self.kind == "shuriken":
            for k in range(4):
                ang = self._angle + k * (math.pi * 0.5)
                tx = cx + int(math.cos(ang) * (r + 5))
                ty = cy + int(math.sin(ang) * (r + 5))
                sx = cx + int(math.cos(ang + 0.5) * 6)
                sy = cy + int(math.sin(ang + 0.5) * 6)
                pygame.draw.polygon(screen, self.color, [(cx, cy), (tx, ty), (sx, sy)])
                pygame.draw.polygon(screen, (20, 14, 24), [(cx, cy), (tx, ty), (sx, sy)], 1)
            pygame.draw.rect(screen, (255, 245, 245), (cx - 3, cy - 3, 6, 6))
        elif self.kind == "supernova_meteor":
            pts = [(cx + d * r, cy), (cx, cy - r), (cx - d * (r + 10), cy - 4), (cx - d * (r + 10), cy + 4), (cx, cy + r)]
            pygame.draw.polygon(screen, (255, 165, 40), pts)
            pygame.draw.polygon(screen, (36, 18, 12), pts, 2)
            inner = [(cx + d * (r // 2), cy), (cx, cy - r // 2), (cx - d * (r // 2), cy), (cx, cy + r // 2)]
            pygame.draw.polygon(screen, (255, 248, 195), inner)
        else:
            pts = [
                (cx + d * (r + 8), cy),
                (cx - d * 2, cy - r + 2),
                (cx - d * (r + 6), cy - 4),
                (cx - d * (r + 6), cy + 4),
                (cx - d * 2, cy + r - 2),
            ]
            pygame.draw.polygon(screen, self.color, pts)
            pygame.draw.polygon(screen, (20, 16, 30), pts, 2)
            pygame.draw.polygon(
                screen,
                (255, 255, 245),
                [(cx + d * r, cy), (cx, cy - 5), (cx - d * 6, cy), (cx, cy + 5)],
            )


class BossProjectile:
    """
    Đạn & chiêu thức sắc nét của 6 Boss và Quái Pháo (hỗ trợ cả 2 hướng Trái/Phải & Camera world_space).
    """
    __slots__ = (
        "x", "y", "vx", "vy", "width", "height", "color", "kind",
        "parriable", "alive", "warn_timer", "_phase", "landed",
        "world_space", "life", "ground_y",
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
        world_space: bool = False,
        ground_y: int = gs.GROUND_Y,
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
        self.landed = False
        self.world_space = bool(world_space)
        self.life = 4.2
        self.ground_y = int(ground_y)

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._phase += dt
        self.life -= dt
        if self.warn_timer > 0.0:
            self.warn_timer = max(0.0, self.warn_timer - dt)
            return
        if self.kind == "laser_sweep":
            if self._phase > 1.32:
                self.alive = False
            return
        if self.kind == "meteor":
            if not self.landed:
                self.y += self.vy * dt
                if self.y + self.height >= self.ground_y:
                    self.y = float(self.ground_y - self.height)
                    self.vy = 0.0
                    self.landed = True
            else:
                self.x += self.vx * dt
                if self.world_space:
                    if self.life <= 0.0:
                        self.alive = False
                elif self.x + self.width < -60 or self.x > gs.SCREEN_WIDTH + 120:
                    self.alive = False
            return

        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.world_space:
            if self.life <= 0.0 or self.y > self.ground_y + 120:
                self.alive = False
        elif self.x + self.width < -60 or self.x > gs.SCREEN_WIDTH + 160 or self.y > self.ground_y + 20:
            self.alive = False

    def is_active_hazard(self) -> bool:
        return self.alive and self.warn_timer <= 0.0

    def get_rect(self) -> pygame.Rect:
        if not self.is_active_hazard():
            return pygame.Rect(-999, -999, 1, 1)
        return pygame.Rect(int(self.x + 5), int(self.y + 5), max(10, self.width - 10), max(10, self.height - 10))

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        x, y, w, h = int(self.x - ox), int(self.y - oy), self.width, self.height
        gy = int(self.ground_y - oy)

        if self.kind == "laser_sweep":
            cy = int(y + h * 0.5)
            lx = x
            lw = w
            if self.warn_timer > 0.0:
                if int(self._phase * 18) % 2 == 0:
                    pygame.draw.line(screen, (255, 65, 75), (lx, cy), (lx + lw, cy), 3)
                    pygame.draw.line(screen, (255, 225, 110), (lx, cy - 8), (lx + lw, cy - 8), 1)
                    pygame.draw.line(screen, (255, 225, 110), (lx, cy + 8), (lx + lw, cy + 8), 1)
                badge = pygame.Rect(max(24, lx + 24), cy - 13, 28, 26)
                pygame.draw.rect(screen, (230, 45, 65), badge, border_radius=5)
                pygame.draw.rect(screen, (255, 235, 140), badge, 2, border_radius=5)
                ex = get_cached_font("vn", 18, bold=True).render("!", True, (255, 255, 255))
                screen.blit(ex, ex.get_rect(center=badge.center))
            else:
                pygame.draw.rect(screen, (20, 12, 26), (lx, y - 2, lw, h + 4))
                pygame.draw.rect(screen, self.color, (lx, y, lw, h))
                pygame.draw.rect(screen, (255, 250, 240), (lx, cy - 4, lw, 8))
            return

        if x + w < -60 or x > gs.SCREEN_WIDTH + 60:
            return

        if self.warn_timer > 0.0:
            cx = int(x + w * 0.5)
            if int(self._phase * 16) % 2 == 0:
                for sy in range(50, gy - 12, 24):
                    pygame.draw.line(screen, (255, 85, 60), (cx, sy), (cx, min(gy - 12, sy + 12)), 2)
            pygame.draw.rect(screen, (255, 85, 55), (cx - 22, gy - 12, 44, 10), 2)
            ex = get_cached_font("vn", 18, bold=True).render("!", True, (255, 215, 75))
            screen.blit(ex, ex.get_rect(center=(cx, gy - 26)))
            return

        going_right = self.vx > 0.0
        if self.kind == "low_wave":
            if going_right:
                pts = [(x + w, y + h), (x + w - 8, y + 6), (x + w // 2, y), (x, y + h // 2), (x + 8, y + h)]
                inner = [(x + w - 10, y + h - 4), (x + w - 18, y + 12), (x + 16, y + h - 4)]
            else:
                pts = [(x, y + h), (x + 8, y + 6), (x + w // 2, y), (x + w, y + h // 2), (x + w - 8, y + h)]
                inner = [(x + 10, y + h - 4), (x + 18, y + 12), (x + w - 16, y + h - 4)]
            pygame.draw.polygon(screen, self.color, pts)
            pygame.draw.polygon(screen, (18, 12, 24), pts, 2)
            pygame.draw.polygon(screen, (255, 235, 130), inner)
        elif self.kind == "meteor":
            pts = [
                (x + w // 2, y),
                (x + w - 4, y + h // 3),
                (x + w, y + h - 6),
                (x + w - 10, y + h),
                (x + 8, y + h),
                (x, y + h - 10),
                (x + 6, y + h // 3),
            ]
            pygame.draw.polygon(screen, (52, 34, 48), pts)
            pygame.draw.polygon(screen, self.color, pts, 3)
            pygame.draw.line(screen, (255, 200, 65), (x + w // 2, y + 6), (x + w // 2 - 6, y + h - 8), 3)
            pygame.draw.line(screen, (255, 120, 45), (x + w // 2 - 2, y + h // 2), (x + w - 10, y + h // 2 + 6), 3)
        else:
            if going_right:
                pts = [(x + w, y + h // 2), (x + w - 16, y), (x, y + 4), (x + 10, y + h // 2), (x, y + h - 4), (x + w - 16, y + h)]
                inner = [(x + w - 8, y + h // 2), (x + w - 22, y + 7), (x + 14, y + h // 2), (x + w - 22, y + h - 7)]
            else:
                pts = [(x, y + h // 2), (x + 16, y), (x + w, y + 4), (x + w - 10, y + h // 2), (x + w, y + h - 4), (x + 16, y + h)]
                inner = [(x + 8, y + h // 2), (x + 22, y + 7), (x + w - 14, y + h // 2), (x + 22, y + h - 7)]
            pygame.draw.polygon(screen, self.color, pts)
            pygame.draw.polygon(screen, (18, 12, 26), pts, 2)
            pygame.draw.polygon(screen, (255, 245, 190), inner)

        if self.parriable:
            pygame.draw.line(screen, (255, 235, 95), (x - 4, y - 4), (x + 6, y - 4), 2)
            pygame.draw.line(screen, (255, 235, 95), (x - 4, y - 4), (x - 4, y + 6), 2)
            pygame.draw.line(screen, (255, 235, 95), (x + w + 4, y + h + 4), (x + w - 6, y + h + 4), 2)
            pygame.draw.line(screen, (255, 235, 95), (x + w + 4, y + h + 4), (x + w + 4, y + h - 6), 2)
