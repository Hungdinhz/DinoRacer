"""
Biome Hazards - Cơ chế địa hình & bẫy tương tác độc quyền cho từng Bản Đồ (6 Biomes):
- Valley: BouncePad (Nấm lò xo bật siêu cao)
- Desert: QuicksandZone (Hố cát lún kéo tụt tốc) + WindGustController (Bão cát đổi nhịp gió)
- Volcano: FallingMeteor (Thiên thạch rơi có hồng tâm cảnh báo) + ElevatedPlatform & LavaPit (Cầu đá trên nham thạch)
- Glacier: FallingIcicle (Nhũ băng rơi có cảnh báo) + IceBoostPad (Đường trượt băng tăng tốc)
- Cyber: LowGravityZone (Trường trọng lực thấp) + TimedLaserGrid (Tia laser bật/tắt) + ElevatedPlatform (Đường ray 2 tầng)
- Void Core: VoidPortal (Cổng dịch chuyển lên tầng không gian) + Thiên thạch & Laser Hư Không
"""
from __future__ import annotations

import math
import random
import pygame

import config.settings as gs
from src.core.resources import get_hazard_sprite
from src.core.utils import get_cached_font


class BiomeHazard:
    """Base class cho mọi cơ chế tương tác bản đồ."""
    __slots__ = ("x", "y", "width", "height", "speed", "ground_y", "kind", "triggered", "damaging", "_timer")

    def __init__(self, x: float, y: float, w: int, h: int, speed: float, ground_y: int, kind: str) -> None:
        self.x = float(x)
        self.y = float(y)
        self.width = int(w)
        self.height = int(h)
        self.speed = float(speed)
        self.ground_y = int(ground_y)
        self.kind = kind
        self.triggered = False
        self.damaging = False
        self._timer = 0.0

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self.x -= self.speed * (dt * gs.REF_FPS)
        self._timer += dt

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def is_off_screen(self) -> bool:
        return (self.x + self.width) < -60

    def draw(self, screen: pygame.Surface) -> None:
        raise NotImplementedError


class BouncePad(BiomeHazard):
    """Nấm lò xo (Valley): dẫm lên bật vọt siêu cao ăn chuỗi xu trên trời."""
    __slots__ = ("_bounce_anim",)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, ground_y - 42, 74, 42, speed, ground_y, "bounce_pad")
        self._bounce_anim = 0.0

    def update(self, dt: float) -> None:
        super().update(dt)
        if self._bounce_anim > 0.0:
            self._bounce_anim = max(0.0, self._bounce_anim - dt)

    def trigger_bounce(self) -> None:
        self.triggered = True
        self._bounce_anim = 0.25

    def draw(self, screen: pygame.Surface) -> None:
        sp = get_hazard_sprite("bounce_pad", (self.width, self.height))
        squash = int(8 * (self._bounce_anim / 0.25)) if self._bounce_anim > 0 else 0
        if sp is not None:
            if squash > 0:
                img = pygame.transform.scale(sp, (self.width + squash, max(16, self.height - squash)))
                screen.blit(img, (int(self.x - squash // 2), int(self.y + squash)))
            else:
                screen.blit(sp, (int(self.x), int(self.y)))
        else:
            pygame.draw.rect(screen, (235, 65, 78), self.get_rect(), border_radius=12)


class QuicksandZone(BiomeHazard):
    """Hố cát lún (Desert): chạy qua bị giảm tốc mạnh và khó nhảy nếu không nhảy vượt."""
    __slots__ = ()

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, ground_y - 18, 165, 22, speed, ground_y, "quicksand")

    def draw(self, screen: pygame.Surface) -> None:
        sp = get_hazard_sprite("quicksand", (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (int(self.x), int(self.y)))
        else:
            pygame.draw.rect(screen, (182, 118, 46), self.get_rect(), border_radius=8)
        # Hạt cát xoáy nhẹ phía trên báo hiệu nguy hiểm
        for i in range(3):
            px = int(self.x + 28 + i * 52 + math.sin(self._timer * 6 + i) * 8)
            py = int(self.y - 3 - abs(math.sin(self._timer * 5 + i)) * 5)
            pygame.draw.circle(screen, (245, 200, 115), (px, py), 3)


class ElevatedPlatform(BiomeHazard):
    """Bệ đá nổi (Volcano) / Đường ray trên cao (Cyber) cho phép đáp & chạy tầng 2."""
    __slots__ = ("theme",)

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        elevation: int = 122,
        width: int = 220,
        theme: str = "lava",
    ) -> None:
        super().__init__(x, ground_y - elevation, width, 26, speed, ground_y, "platform")
        self.theme = theme

    def draw(self, screen: pygame.Surface) -> None:
        key = "platform_cyber" if self.theme == "cyber" else "platform_lava"
        sp = get_hazard_sprite(key, (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (int(self.x), int(self.y)))
        else:
            col = (75, 245, 255) if self.theme == "cyber" else (255, 130, 45)
            pygame.draw.rect(screen, (40, 32, 56), self.get_rect(), border_radius=6)
            pygame.draw.rect(screen, col, self.get_rect(), 2, border_radius=6)


class LavaPit(BiomeHazard):
    """Hố dung nham sôi (Volcano) nằm dưới cầu đá nổi -> gây sát thương nếu rơi xuống."""
    __slots__ = ()

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, width: int = 160) -> None:
        super().__init__(x, ground_y - 16, width, 24, speed, ground_y, "lava_pit")
        self.damaging = True

    def get_rect(self) -> pygame.Rect:
        # Thu gọn nhẹ mép trái/phải để nhảy qua cực công bằng
        return pygame.Rect(int(self.x + 18), int(self.y + 4), max(24, self.width - 36), self.height)

    def draw(self, screen: pygame.Surface) -> None:
        r = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        pygame.draw.rect(screen, (245, 78, 24), r, border_radius=6)
        glow_h = 5 + int(math.sin(self._timer * 9.0) * 2)
        pygame.draw.rect(screen, (255, 215, 75), (r.x + 6, r.y + 2, r.width - 12, glow_h), border_radius=4)


class FallingHazard(BiomeHazard):
    """Thiên thạch lửa (Volcano/Void) hoặc Nhũ băng (Glacier) rơi xuống PHÍA TRƯỚC XA (x >= 560),
    đáp đất thành tảng đá/gai băng dễ nhảy qua — KHÔNG BAO GIỜ rơi thẳng vào đầu Dino!"""
    __slots__ = ("variant", "warn_timer", "falling", "landed", "fall_vy", "landed_timer")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, variant: str = "meteor") -> None:
        w, h = (48, 48) if variant == "meteor" else (42, 56)
        super().__init__(max(float(x), float(gs.SCREEN_WIDTH - 40)), -h - 10, w, h, speed, ground_y, f"falling_{variant}")
        self.variant = variant
        self.warn_timer = 0.55
        self.falling = False
        self.landed = False
        self.fall_vy = 1120.0 if variant == "meteor" else 1180.0
        self.landed_timer = 0.0
        self.damaging = False

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._timer += dt
        if self.warn_timer > 0.0:
            # Cảnh báo khi đang ở xa bên phải (x >= 720) -> người chơi thấy cực rõ điểm rơi
            self.x -= self.speed * 0.55 * (dt * gs.REF_FPS)
            self.warn_timer = max(0.0, self.warn_timer - dt)
            if self.warn_timer <= 0.0:
                self.falling = True
                self.damaging = True
                self.y = 48.0
        elif self.falling:
            # Rơi rất nhanh ở xa phía trước để đáp đất tại x >= 560, không rơi trúng đầu Dino
            self.x -= self.speed * 0.45 * (dt * gs.REF_FPS)
            self.y += self.fall_vy * dt
            if self.y + self.height >= self.ground_y:
                self.y = float(self.ground_y - self.height)
                self.falling = False
                self.landed = True
                self.landed_timer = 4.0
        elif self.landed:
            # Đã đáp đất -> trượt theo tốc độ mặt đất bình thường để người chơi nhảy qua công bằng!
            self.x -= self.speed * (dt * gs.REF_FPS)
            self.landed_timer = max(0.0, self.landed_timer - dt)

    def get_rect(self) -> pygame.Rect:
        if not self.damaging:
            return pygame.Rect(-999, -999, 1, 1)
        return pygame.Rect(int(self.x + 8), int(self.y + 8), max(16, self.width - 16), max(16, self.height - 14))

    def draw(self, screen: pygame.Surface) -> None:
        if self.warn_timer > 0.0:
            col = (255, 85, 45) if self.variant == "meteor" else (95, 225, 255)
            cx = int(self.x + self.width * 0.5)
            if int(self._timer * 14) % 2 == 0:
                for sy in range(54, self.ground_y - 12, 24):
                    pygame.draw.line(screen, col, (cx, sy), (cx, min(self.ground_y - 12, sy + 12)), 2)
            pygame.draw.rect(screen, col, (cx - 22, self.ground_y - 12, 44, 10), 2)
            warn = get_cached_font("vn", 18, bold=True).render("!", True, col)
            screen.blit(warn, warn.get_rect(center=(cx, self.ground_y - 26)))
            return

        sp_name = "meteor" if self.variant == "meteor" else "icicle"
        sp = get_hazard_sprite(sp_name, (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (int(self.x), int(self.y)))
        else:
            col = (255, 110, 40) if self.variant == "meteor" else (120, 225, 255)
            pygame.draw.rect(screen, col, (int(self.x), int(self.y), self.width, self.height), border_radius=4)


class IceBoostPad(BiomeHazard):
    """Bệ trượt băng tăng tốc (Glacier): trượt qua phóng vút 1.2s kèm giáp băng."""
    __slots__ = ()

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, ground_y - 22, 110, 22, speed, ground_y, "ice_boost")

    def draw(self, screen: pygame.Surface) -> None:
        sp = get_hazard_sprite("ice_boost", (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (int(self.x), int(self.y)))
        else:
            pygame.draw.rect(screen, (95, 225, 255), self.get_rect(), border_radius=6)


class LowGravityZone(BiomeHazard):
    """Vùng trọng lực thấp (Cyber): bước vào nhảy bổng không trọng lực 0.58x cực kỳ khác biệt."""
    __slots__ = ()

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, ground_y - 250, 240, 250, speed, ground_y, "low_gravity_zone")

    def draw(self, screen: pygame.Surface) -> None:
        r = self.get_rect()
        # Vẽ cột ánh sáng năng lượng nhẹ + mũi tên hướng lên (0 cấp phát surface nặng)
        pygame.draw.rect(screen, (90, 225, 255), (r.x, r.y + 10, r.width, r.height - 10), 2, border_radius=12)
        for i in range(3):
            ax = r.x + 48 + i * 72
            ay = int(r.bottom - 24 - ((self._timer * 90 + i * 70) % (r.height - 40)))
            pygame.draw.polygon(screen, (145, 245, 255), [(ax, ay - 10), (ax - 8, ay + 4), (ax + 8, ay + 4)], 2)
        lbl = get_cached_font("vn", 14, bold=True).render("LOW-G", True, (145, 245, 255))
        screen.blit(lbl, lbl.get_rect(center=(r.centerx, r.y + 24)))


class TimedLaserGrid(BiomeHazard):
    """Cổng Laser Quét Bật/Tắt theo nhịp (Cyber / Void): cảnh báo rõ trước khi bật tia gây sát thương."""
    __slots__ = ("beam_active", "beam_warning")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, ground_y - 98, 42, 98, speed, ground_y, "timed_laser")
        self.beam_active = False
        self.beam_warning = False
        self._timer = (x * 0.005) % 2.4

    def update(self, dt: float) -> None:
        super().update(dt)
        cycle = self._timer % 2.4
        self.beam_active = cycle < 1.05
        self.beam_warning = 1.95 <= cycle < 2.4
        self.damaging = self.beam_active

    def get_rect(self) -> pygame.Rect:
        if not self.beam_active:
            return pygame.Rect(-999, -999, 1, 1)
        return pygame.Rect(int(self.x + 12), int(self.y + 10), 18, self.height - 16)

    def draw(self, screen: pygame.Surface) -> None:
        # Đế phát laser trên & dưới
        pygame.draw.rect(screen, (58, 68, 108), (int(self.x + 6), int(self.ground_y - 12), 30, 12), border_radius=4)
        pygame.draw.rect(screen, (58, 68, 108), (int(self.x + 6), int(self.y), 30, 10), border_radius=4)
        cx = int(self.x + 21)
        if self.beam_active:
            pygame.draw.line(screen, (255, 55, 175), (cx, int(self.y + 10)), (cx, int(self.ground_y - 12)), 10)
            pygame.draw.line(screen, (255, 235, 250), (cx, int(self.y + 10)), (cx, int(self.ground_y - 12)), 4)
        elif self.beam_warning:
            if int(self._timer * 18) % 2 == 0:
                pygame.draw.line(screen, (255, 185, 80), (cx, int(self.y + 10)), (cx, int(self.ground_y - 12)), 2)


class VoidPortal(BiomeHazard):
    """Cổng Dịch Chuyển Không Gian (Void Core): bước vào dịch chuyển tức thời lên tầng cao kèm 0.45s bất tử."""
    __slots__ = ()

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, ground_y - 96, 56, 92, speed, ground_y, "void_portal")

    def draw(self, screen: pygame.Surface) -> None:
        sp = get_hazard_sprite("void_portal", (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (int(self.x), int(self.y)))
        else:
            pygame.draw.rect(screen, (185, 85, 255), self.get_rect(), 3)
        # Khung thoi sắc nét nhấp nháy nhẹ (KHÔNG vẽ hình oval bóng)
        pulse = int(math.sin(self._timer * 7) * 3)
        cx = int(self.x + self.width * 0.5)
        cy = int(self.y + self.height * 0.5)
        rx = self.width // 2 + 3 + pulse
        ry = self.height // 2 + 3 + pulse
        pts = [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]
        pygame.draw.polygon(screen, (255, 212, 82), pts, 2)


class WindGustController:
    """Điều khiển cơn bão cát định kỳ ở bản đồ Sa Mạc (đổi tốc độ ±14% kèm cảnh báo trực quan)."""
    __slots__ = ("active_timer", "cooldown", "direction", "speed_mult")

    def __init__(self) -> None:
        self.active_timer = 0.0
        self.cooldown = 6.5
        self.direction = 1  # +1: gió xuôi đẩy nhanh | -1: gió ngược cản tốc
        self.speed_mult = 1.0

    def reset(self) -> None:
        self.active_timer = 0.0
        self.cooldown = 6.5
        self.speed_mult = 1.0

    def update(self, dt: float, enabled: bool) -> None:
        if not enabled:
            self.active_timer = 0.0
            self.speed_mult = 1.0
            return
        dt = max(0.0, min(dt, gs.MAX_DT))
        if self.active_timer > 0.0:
            self.active_timer = max(0.0, self.active_timer - dt)
            self.speed_mult = 1.14 if self.direction > 0 else 0.88
            if self.active_timer <= 0.0:
                self.cooldown = 8.0
                self.speed_mult = 1.0
        else:
            self.cooldown -= dt
            if self.cooldown <= 0.0:
                self.direction = 1 if random.random() < 0.55 else -1
                self.active_timer = 3.6
                self.speed_mult = 1.14 if self.direction > 0 else 0.88

    def draw(self, screen: pygame.Surface) -> None:
        if self.active_timer <= 0.0:
            return
        col = (255, 210, 120) if self.direction > 0 else (245, 155, 95)
        arrow = ">>>" if self.direction > 0 else "<<<"
        txt = get_cached_font("vn", 18, bold=True).render(f"{arrow} WIND {arrow}", True, col)
        screen.blit(txt, txt.get_rect(center=(screen.get_width() // 2, 118)))


def spawn_biome_hazard(
    map_id: str,
    spawn_x: float,
    speed: float,
    ground_y: int = gs.GROUND_Y,
    rng=None,
) -> tuple[list[BiomeHazard], list[tuple[float, float]]]:
    """
    Sinh 1 cơ chế địa hình/bẫy đặc trưng của map + danh sách tọa độ (x, y_offset) của chuỗi Xu thưởng đi kèm.
    """
    from config.maps import get_map_config

    r = rng if rng is not None else random
    cfg = get_map_config(map_id)
    if not cfg.hazard_kinds:
        return [], []

    kind = r.choice(cfg.hazard_kinds)
    hazards: list[BiomeHazard] = []
    coins: list[tuple[float, float]] = []

    if kind == "bounce_pad":
        hazards.append(BouncePad(spawn_x, speed, ground_y=ground_y))
        for i in range(4):
            coins.append((spawn_x + 70 + i * 52, 130.0 + math.sin(i * 0.9) * 35.0))
    elif kind == "quicksand":
        hazards.append(QuicksandZone(spawn_x, speed, ground_y=ground_y))
        for i in range(3):
            coins.append((spawn_x + 35 + i * 48, 88.0))
    elif kind == "wind_gust":
        # Gió điều khiển riêng bởi WindGustController -> chèn thêm hố cát nhỏ
        hazards.append(QuicksandZone(spawn_x, speed, ground_y=ground_y))
    elif kind == "falling_meteor":
        hazards.append(FallingHazard(spawn_x, speed, ground_y=ground_y, variant="meteor"))
    elif kind == "lava_platform":
        plat = ElevatedPlatform(spawn_x, speed, ground_y=ground_y, elevation=116, width=230, theme="lava")
        pit = LavaPit(spawn_x + 36, speed, ground_y=ground_y, width=160)
        hazards.extend([plat, pit])
        for i in range(4):
            coins.append((spawn_x + 28 + i * 52, 138.0))
    elif kind == "falling_icicle":
        hazards.append(FallingHazard(spawn_x, speed, ground_y=ground_y, variant="icicle"))
    elif kind == "ice_boost":
        hazards.append(IceBoostPad(spawn_x, speed, ground_y=ground_y))
        for i in range(3):
            coins.append((spawn_x + 120 + i * 54, 18.0))
    elif kind == "low_gravity_zone":
        hazards.append(LowGravityZone(spawn_x, speed, ground_y=ground_y))
        for i in range(4):
            coins.append((spawn_x + 40 + i * 52, 140.0))
    elif kind == "timed_laser":
        hazards.append(TimedLaserGrid(spawn_x, speed, ground_y=ground_y))
    elif kind == "cyber_rail":
        plat = ElevatedPlatform(spawn_x, speed, ground_y=ground_y, elevation=126, width=250, theme="cyber")
        hazards.append(plat)
        for i in range(4):
            coins.append((spawn_x + 32 + i * 56, 148.0))
    elif kind == "void_portal":
        hazards.append(VoidPortal(spawn_x, speed, ground_y=ground_y))
        plat = ElevatedPlatform(spawn_x + 140, speed, ground_y=ground_y, elevation=142, width=240, theme="cyber")
        hazards.append(plat)
        for i in range(4):
            coins.append((spawn_x + 170 + i * 52, 168.0))

    return hazards, coins
