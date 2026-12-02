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
        r = self.radius
        if self.kind == "shuriken":
            # Phi tiêu 4 cánh thép sắc bén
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
            # Mũi sao băng kim cương sắc cạnh
            pts = [(cx + r, cy), (cx, cy - r), (cx - r - 10, cy - 4), (cx - r - 10, cy + 4), (cx, cy + r)]
            pygame.draw.polygon(screen, (255, 165, 40), pts)
            pygame.draw.polygon(screen, (36, 18, 12), pts, 2)
            inner = [(cx + r // 2, cy), (cx, cy - r // 2), (cx - r // 2, cy), (cx, cy + r // 2)]
            pygame.draw.polygon(screen, (255, 248, 195), inner)
        else:
            # Mũi tên năng lượng phản công sắc nét (thay hình tròn bóng)
            pts = [
                (cx + r + 8, cy),
                (cx - 2, cy - r + 2),
                (cx - r - 6, cy - 4),
                (cx - r - 6, cy + 4),
                (cx - 2, cy + r - 2),
            ]
            pygame.draw.polygon(screen, self.color, pts)
            pygame.draw.polygon(screen, (20, 16, 30), pts, 2)
            pygame.draw.polygon(
                screen,
                (255, 255, 245),
                [(cx + r, cy), (cx, cy - 5), (cx - 6, cy), (cx, cy + 5)],
            )


class BossProjectile:
    """
    Đạn & chiêu thức sắc nét của 6 Boss (hình khối góc cạnh dễ nhìn, KHÔNG bóng bóng):
    - 'low_wave': Lưỡi sóng xung kích mặt đất -> nhảy qua hoặc chém Kiếm phản đòn.
    - 'high_bolt': Mũi lao năng lượng tầm đầu -> cúi chui lọt hoặc chém Kiếm phản đòn.
    - 'meteor': Thiên thạch rơi thẳng xuống phía trước xa (x >= 680), chạm đất thành tảng đá lửa trượt dọc đường -> nhảy qua 100% công bằng!
    - 'laser_sweep': Tia laser ngang có cảnh báo đỏ rõ 0.85s -> nhảy (tầm thấp) hoặc cúi (tầm đầu).
    """
    __slots__ = (
        "x", "y", "vx", "vy", "width", "height", "color", "kind",
        "parriable", "alive", "warn_timer", "_phase", "landed",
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
        self.landed = False

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._phase += dt
        if self.warn_timer > 0.0:
            self.warn_timer = max(0.0, self.warn_timer - dt)
            return
        if self.kind == "laser_sweep":
            if self._phase > 1.32:
                self.alive = False
            return
        if self.kind == "meteor":
            if not self.landed:
                # Rơi thẳng đứng xuống điểm báo trước phía xa (không bay ngang vào đầu người chơi!)
                self.y += self.vy * dt
                if self.y + self.height >= gs.GROUND_Y:
                    self.y = float(gs.GROUND_Y - self.height)
                    self.vy = 0.0
                    self.landed = True
            else:
                # Sau khi đáp đất phía xa -> trượt ngang dọc đường để người chơi NHẢY qua công bằng!
                self.x += self.vx * dt
                if self.x + self.width < -60:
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
        return pygame.Rect(int(self.x + 5), int(self.y + 5), max(10, self.width - 10), max(10, self.height - 10))

    def draw(self, screen: pygame.Surface) -> None:
        if self.kind == "laser_sweep":
            cy = int(self.y + self.height * 0.5)
            if self.warn_timer > 0.0:
                if int(self._phase * 18) % 2 == 0:
                    pygame.draw.line(screen, (255, 65, 75), (0, cy), (gs.SCREEN_WIDTH - 140, cy), 3)
                    pygame.draw.line(screen, (255, 225, 110), (0, cy - 8), (gs.SCREEN_WIDTH - 140, cy - 8), 1)
                    pygame.draw.line(screen, (255, 225, 110), (0, cy + 8), (gs.SCREEN_WIDTH - 140, cy + 8), 1)
                badge = pygame.Rect(24, cy - 13, 28, 26)
                pygame.draw.rect(screen, (230, 45, 65), badge, border_radius=5)
                pygame.draw.rect(screen, (255, 235, 140), badge, 2, border_radius=5)
                ex = get_cached_font("vn", 18, bold=True).render("!", True, (255, 255, 255))
                screen.blit(ex, ex.get_rect(center=badge.center))
            else:
                pygame.draw.rect(screen, (20, 12, 26), (0, int(self.y - 2), gs.SCREEN_WIDTH - 140, self.height + 4))
                pygame.draw.rect(screen, self.color, (0, int(self.y), gs.SCREEN_WIDTH - 140, self.height))
                pygame.draw.rect(screen, (255, 250, 240), (0, cy - 4, gs.SCREEN_WIDTH - 140, 8))
            return

        if self.warn_timer > 0.0:
            # Cảnh báo thiên thạch rơi phía xa (đường gióng đứt nét + khung chữ X đỏ sắc nét)
            cx = int(self.x + self.width * 0.5)
            if int(self._phase * 16) % 2 == 0:
                for sy in range(50, gs.GROUND_Y - 12, 24):
                    pygame.draw.line(screen, (255, 85, 60), (cx, sy), (cx, min(gs.GROUND_Y - 12, sy + 12)), 2)
            pygame.draw.rect(screen, (255, 85, 55), (cx - 22, gs.GROUND_Y - 12, 44, 10), 2)
            ex = get_cached_font("vn", 18, bold=True).render("!", True, (255, 215, 75))
            screen.blit(ex, ex.get_rect(center=(cx, gs.GROUND_Y - 26)))
            return

        x, y, w, h = int(self.x), int(self.y), self.width, self.height
        if self.kind == "low_wave":
            # Lưỡi sóng xung kích hình vây sắc nhọn (hướng sang trái)
            pts = [
                (x, y + h),
                (x + 8, y + 6),
                (x + w // 2, y),
                (x + w, y + h // 2),
                (x + w - 8, y + h),
            ]
            pygame.draw.polygon(screen, self.color, pts)
            pygame.draw.polygon(screen, (18, 12, 24), pts, 2)
            inner = [(x + 10, y + h - 4), (x + 18, y + 12), (x + w - 16, y + h - 4)]
            pygame.draw.polygon(screen, (255, 235, 130), inner)
        elif self.kind == "meteor":
            # Thiên thạch đá góc cạnh có lõi nham thạch sắc nét (KHÔNG vẽ hình tròn trơn!)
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
            # Vết nứt lửa bên trong
            pygame.draw.line(screen, (255, 200, 65), (x + w // 2, y + 6), (x + w // 2 - 6, y + h - 8), 3)
            pygame.draw.line(screen, (255, 120, 45), (x + w // 2 - 2, y + h // 2), (x + w - 10, y + h // 2 + 6), 3)
        else:
            # Mũi lao năng lượng tầm đầu (chevron spear sắc nét)
            pts = [
                (x, y + h // 2),
                (x + 16, y),
                (x + w, y + 4),
                (x + w - 10, y + h // 2),
                (x + w, y + h - 4),
                (x + 16, y + h),
            ]
            pygame.draw.polygon(screen, self.color, pts)
            pygame.draw.polygon(screen, (18, 12, 26), pts, 2)
            pygame.draw.polygon(
                screen,
                (255, 245, 190),
                [(x + 8, y + h // 2), (x + 22, y + 7), (x + w - 14, y + h // 2), (x + 22, y + h - 7)],
            )

        # Khung chỉ báo góc vàng sắc nét khi có thể dùng Kiếm (T) phản đòn!
        if self.parriable:
            pygame.draw.line(screen, (255, 235, 95), (x - 4, y - 4), (x + 6, y - 4), 2)
            pygame.draw.line(screen, (255, 235, 95), (x - 4, y - 4), (x - 4, y + 6), 2)
            pygame.draw.line(screen, (255, 235, 95), (x + w + 4, y + h + 4), (x + w - 6, y + h + 4), 2)
            pygame.draw.line(screen, (255, 235, 95), (x + w + 4, y + h + 4), (x + w + 4, y + h - 6), 2)
