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
from src.core.resources import get_hazard_sprite, get_sheet
from src.core.utils import get_cached_font


class BiomeHazard:
    """Base class cho mọi cơ chế tương tác bản đồ (hỗ trợ cả Runner & Mario Platformer world_static)."""
    __slots__ = ("x", "y", "width", "height", "speed", "ground_y", "kind", "triggered", "damaging", "_timer", "world_static")

    def __init__(
        self,
        x: float,
        y: float,
        w: int,
        h: int,
        speed: float,
        ground_y: int,
        kind: str,
        world_static: bool = False,
    ) -> None:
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
        self.world_static = bool(world_static)

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        if not self.world_static:
            self.x -= self.speed * (dt * gs.REF_FPS)
        self._timer += dt

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def is_off_screen(self) -> bool:
        if self.world_static:
            return False
        return (self.x + self.width) < -60

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        raise NotImplementedError


class BouncePad(BiomeHazard):
    """Nấm lò xo (Valley): dẫm lên bật vọt siêu cao ăn chuỗi xu trên trời."""
    __slots__ = ("_bounce_anim",)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, world_static: bool = False) -> None:
        super().__init__(x, ground_y - 42, 74, 42, speed, ground_y, "bounce_pad", world_static=world_static)
        self._bounce_anim = 0.0

    def update(self, dt: float) -> None:
        super().update(dt)
        if self._bounce_anim > 0.0:
            self._bounce_anim = max(0.0, self._bounce_anim - dt)
            if self._bounce_anim <= 0.0 and self.world_static:
                self.triggered = False

    def trigger_bounce(self) -> None:
        self.triggered = True
        self._bounce_anim = 0.25

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -20 or sx > gs.SCREEN_WIDTH + 20:
            return
        sp = get_hazard_sprite("bounce_pad", (self.width, self.height))
        squash = int(8 * (self._bounce_anim / 0.25)) if self._bounce_anim > 0 else 0
        if sp is not None:
            if squash > 0:
                img = pygame.transform.scale(sp, (self.width + squash, max(16, self.height - squash)))
                screen.blit(img, (sx - squash // 2, sy + squash))
            else:
                screen.blit(sp, (sx, sy))
        else:
            pygame.draw.rect(screen, (235, 65, 78), pygame.Rect(sx, sy, self.width, self.height), border_radius=12)


class QuicksandZone(BiomeHazard):
    """Hố cát lún (Desert): chạy qua bị giảm tốc mạnh và khó nhảy nếu không nhảy vượt."""
    __slots__ = ()

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, world_static: bool = False) -> None:
        super().__init__(x, ground_y - 18, 165, 22, speed, ground_y, "quicksand", world_static=world_static)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -20 or sx > gs.SCREEN_WIDTH + 20:
            return
        sp = get_hazard_sprite("quicksand", (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (sx, sy))
        else:
            pygame.draw.rect(screen, (182, 118, 46), pygame.Rect(sx, sy, self.width, self.height), border_radius=8)
        for i in range(3):
            px = int(sx + 28 + i * 52 + math.sin(self._timer * 6 + i) * 8)
            py = int(sy - 3 - abs(math.sin(self._timer * 5 + i)) * 5)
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
        world_static: bool = False,
    ) -> None:
        super().__init__(x, ground_y - elevation, width, 26, speed, ground_y, "platform", world_static=world_static)
        self.theme = theme

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -20 or sx > gs.SCREEN_WIDTH + 20:
            return
        key = "platform_cyber" if self.theme == "cyber" else "platform_lava"
        sp = get_hazard_sprite(key, (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (sx, sy))
        else:
            col = (75, 245, 255) if self.theme == "cyber" else (255, 130, 45)
            r = pygame.Rect(sx, sy, self.width, self.height)
            pygame.draw.rect(screen, (40, 32, 56), r, border_radius=6)
            pygame.draw.rect(screen, col, r, 2, border_radius=6)


class LavaPit(BiomeHazard):
    """Hố dung nham sôi (Volcano) nằm dưới cầu đá nổi -> gây sát thương nếu rơi xuống."""
    __slots__ = ()

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        width: int = 160,
        world_static: bool = False,
    ) -> None:
        super().__init__(x, ground_y - 16, width, 24, speed, ground_y, "lava_pit", world_static=world_static)
        self.damaging = True

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x + 18), int(self.y + 4), max(24, self.width - 36), self.height)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        r = pygame.Rect(int(self.x - ox), int(self.y - oy), self.width, self.height)
        if r.right < -20 or r.left > gs.SCREEN_WIDTH + 20:
            return
        pygame.draw.rect(screen, (245, 78, 24), r, border_radius=6)
        glow_h = 5 + int(math.sin(self._timer * 9.0) * 2)
        pygame.draw.rect(screen, (255, 215, 75), (r.x + 6, r.y + 2, r.width - 12, glow_h), border_radius=4)


class FallingHazard(BiomeHazard):
    """Thiên thạch lửa (Volcano/Void) hoặc Nhũ băng (Glacier).
    - Runner: rơi xuống phía trước xa (x >= 560).
    - Platformer (world_static=True): treo trên trần, rung cảnh báo khi Dino tới gần rồi rơi xuống & hồi phục!"""
    __slots__ = ("variant", "warn_timer", "falling", "landed", "fall_vy", "landed_timer", "origin_y", "armed")

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        variant: str = "meteor",
        world_static: bool = False,
        ceil_y: float = 48.0,
    ) -> None:
        w, h = (48, 48) if variant == "meteor" else (42, 56)
        init_x = float(x) if world_static else max(float(x), float(gs.SCREEN_WIDTH - 40))
        init_y = float(ceil_y) if world_static else float(-h - 10)
        super().__init__(init_x, init_y, w, h, speed, ground_y, f"falling_{variant}", world_static=world_static)
        self.variant = variant
        self.origin_y = float(ceil_y)
        self.armed = bool(world_static)
        self.warn_timer = 0.0 if world_static else 0.55
        self.falling = False
        self.landed = False
        self.fall_vy = 780.0 if world_static else (1120.0 if variant == "meteor" else 1180.0)
        self.landed_timer = 0.0
        self.damaging = False

    def trigger_proximity(self, player_x: float) -> None:
        if self.world_static and self.armed and abs(player_x - (self.x + self.width * 0.5)) <= 135.0:
            self.armed = False
            self.warn_timer = 0.45

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._timer += dt
        if self.world_static:
            if self.armed:
                return
            if self.warn_timer > 0.0:
                self.warn_timer = max(0.0, self.warn_timer - dt)
                if self.warn_timer <= 0.0:
                    self.falling = True
                    self.damaging = True
            elif self.falling:
                self.y += self.fall_vy * dt
                if self.y + self.height >= self.ground_y:
                    self.y = float(self.ground_y - self.height)
                    self.falling = False
                    self.landed = True
                    self.damaging = False
                    self.landed_timer = 2.6
            elif self.landed:
                self.landed_timer -= dt
                if self.landed_timer <= 0.0:
                    self.y = self.origin_y
                    self.landed = False
                    self.armed = True
            return

        if self.warn_timer > 0.0:
            self.x -= self.speed * 0.55 * (dt * gs.REF_FPS)
            self.warn_timer = max(0.0, self.warn_timer - dt)
            if self.warn_timer <= 0.0:
                self.falling = True
                self.damaging = True
                self.y = 48.0
        elif self.falling:
            self.x -= self.speed * 0.45 * (dt * gs.REF_FPS)
            self.y += self.fall_vy * dt
            if self.y + self.height >= self.ground_y:
                self.y = float(self.ground_y - self.height)
                self.falling = False
                self.landed = True
                self.landed_timer = 4.0
        elif self.landed:
            self.x -= self.speed * (dt * gs.REF_FPS)
            self.landed_timer = max(0.0, self.landed_timer - dt)

    def get_rect(self) -> pygame.Rect:
        if not self.damaging:
            return pygame.Rect(-999, -999, 1, 1)
        return pygame.Rect(int(self.x + 8), int(self.y + 8), max(16, self.width - 16), max(16, self.height - 14))

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -30 or sx > gs.SCREEN_WIDTH + 30:
            return
        if self.warn_timer > 0.0 and not self.world_static:
            col = (255, 85, 45) if self.variant == "meteor" else (95, 225, 255)
            cx = int(sx + self.width * 0.5)
            gy = int(self.ground_y - oy)
            if int(self._timer * 14) % 2 == 0:
                for ly in range(54, gy - 12, 24):
                    pygame.draw.line(screen, col, (cx, ly), (cx, min(gy - 12, ly + 12)), 2)
            pygame.draw.rect(screen, col, (cx - 22, gy - 12, 44, 10), 2)
            warn = get_cached_font("vn", 18, bold=True).render("!", True, col)
            screen.blit(warn, warn.get_rect(center=(cx, gy - 26)))
            return

        if self.world_static and self.landed:
            return
        jx = int(math.sin(self._timer * 50.0) * 3) if (self.world_static and self.warn_timer > 0.0) else 0
        sp_name = "meteor" if self.variant == "meteor" else "icicle"
        sp = get_hazard_sprite(sp_name, (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (sx + jx, sy))
        else:
            col = (255, 110, 40) if self.variant == "meteor" else (120, 225, 255)
            pygame.draw.rect(screen, col, (sx + jx, sy, self.width, self.height), border_radius=4)


class IceBoostPad(BiomeHazard):
    """Bệ trượt băng tăng tốc (Glacier): trượt qua phóng vút 1.2s kèm giáp băng."""
    __slots__ = ()

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, world_static: bool = False) -> None:
        super().__init__(x, ground_y - 22, 110, 22, speed, ground_y, "ice_boost", world_static=world_static)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -20 or sx > gs.SCREEN_WIDTH + 20:
            return
        sp = get_hazard_sprite("ice_boost", (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (sx, sy))
        else:
            pygame.draw.rect(screen, (95, 225, 255), pygame.Rect(sx, sy, self.width, self.height), border_radius=6)


class LowGravityZone(BiomeHazard):
    """Vùng trọng lực thấp (Cyber): bước vào nhảy bổng không trọng lực 0.58x cực kỳ khác biệt."""
    __slots__ = ()

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        width: int = 240,
        height: int = 250,
        world_static: bool = False,
    ) -> None:
        super().__init__(x, ground_y - height, width, height, speed, ground_y, "low_gravity_zone", world_static=world_static)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        r = pygame.Rect(int(self.x - ox), int(self.y - oy), self.width, self.height)
        if r.right < -20 or r.left > gs.SCREEN_WIDTH + 20:
            return
        pygame.draw.rect(screen, (90, 225, 255), (r.x, r.y + 10, r.width, r.height - 10), 2, border_radius=12)
        for i in range(max(2, self.width // 80)):
            ax = r.x + 42 + i * 72
            if ax > r.right - 16:
                break
            ay = int(r.bottom - 24 - ((self._timer * 90 + i * 70) % max(40, r.height - 40)))
            pygame.draw.polygon(screen, (145, 245, 255), [(ax, ay - 10), (ax - 8, ay + 4), (ax + 8, ay + 4)], 2)
        lbl = get_cached_font("vn", 14, bold=True).render("LOW-G", True, (145, 245, 255))
        screen.blit(lbl, lbl.get_rect(center=(r.centerx, r.y + 24)))


class TimedLaserGrid(BiomeHazard):
    """Cổng Laser Quét Bật/Tắt theo nhịp (Cyber / Void): cảnh báo rõ trước khi bật tia gây sát thương."""
    __slots__ = ("beam_active", "beam_warning")

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        height: int = 98,
        world_static: bool = False,
    ) -> None:
        super().__init__(x, ground_y - height, 42, height, speed, ground_y, "timed_laser", world_static=world_static)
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

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        gy = int(self.ground_y - oy)
        if sx + self.width < -20 or sx > gs.SCREEN_WIDTH + 20:
            return
        pygame.draw.rect(screen, (58, 68, 108), (sx + 6, gy - 12, 30, 12), border_radius=4)
        pygame.draw.rect(screen, (58, 68, 108), (sx + 6, sy, 30, 10), border_radius=4)
        cx = sx + 21
        if self.beam_active:
            pygame.draw.line(screen, (255, 55, 175), (cx, sy + 10), (cx, gy - 12), 10)
            pygame.draw.line(screen, (255, 235, 250), (cx, sy + 10), (cx, gy - 12), 4)
        elif self.beam_warning:
            if int(self._timer * 18) % 2 == 0:
                pygame.draw.line(screen, (255, 185, 80), (cx, sy + 10), (cx, gy - 12), 2)


class VoidPortal(BiomeHazard):
    """Cổng Dịch Chuyển Không Gian (Void Core): bước vào dịch chuyển tức thời lên tầng cao / đảo đích!"""
    __slots__ = ("target_pos", "cooldown")

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        world_static: bool = False,
        target_pos: tuple[float, float] | None = None,
    ) -> None:
        super().__init__(x, ground_y - 96, 56, 92, speed, ground_y, "void_portal", world_static=world_static)
        self.target_pos = target_pos
        self.cooldown = 0.0

    def update(self, dt: float) -> None:
        super().update(dt)
        if self.cooldown > 0.0:
            self.cooldown = max(0.0, self.cooldown - dt)
            if self.cooldown <= 0.0 and self.world_static:
                self.triggered = False

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        sp = get_hazard_sprite("void_portal", (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (sx, sy))
        else:
            pygame.draw.rect(screen, (185, 85, 255), pygame.Rect(sx, sy, self.width, self.height), 3)
        pulse = int(math.sin(self._timer * 7) * 3)
        cx = int(sx + self.width * 0.5)
        cy = int(sy + self.height * 0.5)
        rx = self.width // 2 + 3 + pulse
        ry = self.height // 2 + 3 + pulse
        pts = [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]
        pygame.draw.polygon(screen, (255, 212, 82), pts, 2)


class LavaGeyser(BiomeHazard):
    """Cột phun dung nham / hơi nóng theo chu kỳ: sủi bọt cảnh báo 0.8s -> phun cao 3 ô 1.2s -> nghỉ 1.6s."""
    __slots__ = ("column_height", "erupting", "warning", "phase_offset", "variant")

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        column_height: int = 156,
        variant: str = "lava",
        world_static: bool = True,
    ) -> None:
        super().__init__(x, ground_y - 44, 48, 44, speed, ground_y, "lava_geyser", world_static=world_static)
        self.column_height = int(column_height)
        self.variant = variant
        self.erupting = False
        self.warning = False
        self.phase_offset = (x * 0.007) % 3.6
        self._timer = self.phase_offset

    def update(self, dt: float) -> None:
        super().update(dt)
        cycle = self._timer % 3.6
        self.warning = 1.6 <= cycle < 2.4
        self.erupting = cycle >= 2.4
        self.damaging = self.erupting

    def get_rect(self) -> pygame.Rect:
        if not self.erupting:
            return pygame.Rect(-999, -999, 1, 1)
        return pygame.Rect(int(self.x + 8), int(self.ground_y - self.column_height), self.width - 16, self.column_height - 6)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        gy = int(round(self.ground_y - oy))
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        sp = get_hazard_sprite("lava_geyser", (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (sx, sy))
        else:
            pygame.draw.rect(screen, (92, 52, 58), (sx + 4, sy + 18, self.width - 8, 26), border_radius=4)

        col_main = (255, 102, 32) if self.variant == "lava" else (92, 224, 255)
        col_core = (255, 232, 110) if self.variant == "lava" else (228, 252, 255)
        if self.warning:
            # Sủi bọt cảnh báo rõ ràng
            for k in range(3):
                by = sy + 12 - int(((self._timer * 48 + k * 11) % 24))
                bx = sx + 12 + k * 12 + int(math.sin(self._timer * 14 + k) * 3)
                pygame.draw.circle(screen, col_core, (bx, by), 4)
        elif self.erupting:
            wob = int(math.sin(self._timer * 24.0) * 3)
            col_r = pygame.Rect(sx + 8 + wob // 2, gy - self.column_height, self.width - 16, self.column_height - 14)
            pygame.draw.rect(screen, col_main, col_r, border_radius=8)
            pygame.draw.rect(screen, col_core, col_r.inflate(-12, -8), border_radius=6)
            pygame.draw.circle(screen, col_core, (col_r.centerx, col_r.top + 6), 12)


class SawBlade(BiomeHazard):
    """Lưỡi cưa đĩa gai tuần tra qua lại theo ray ngang hoặc dọc."""
    __slots__ = ("origin_x", "origin_y", "travel_x", "travel_y", "move_speed", "_phase")

    def __init__(
        self,
        x: float,
        y: float,
        ground_y: int = gs.GROUND_Y,
        travel_x: float = 160.0,
        travel_y: float = 0.0,
        move_speed: float = 135.0,
        world_static: bool = True,
    ) -> None:
        super().__init__(x, y, 48, 48, 0.0, ground_y, "saw_blade", world_static=world_static)
        self.origin_x = float(x)
        self.origin_y = float(y)
        self.travel_x = float(travel_x)
        self.travel_y = float(travel_y)
        self.move_speed = float(move_speed)
        self._phase = (x * 0.01) % math.tau
        self.damaging = True

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._timer += dt
        dist = max(24.0, math.hypot(self.travel_x, self.travel_y))
        self._phase += dt * (self.move_speed / dist) * math.pi
        t = 0.5 - 0.5 * math.cos(self._phase)
        self.x = self.origin_x + self.travel_x * t
        self.y = self.origin_y + self.travel_y * t

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x + 8), int(self.y + 8), self.width - 16, self.height - 16)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -60 or sx > gs.SCREEN_WIDTH + 60:
            return
        # Đường ray tuần tra
        p0 = (int(round(self.origin_x + 24 - ox)), int(round(self.origin_y + 24 - oy)))
        p1 = (int(round(self.origin_x + self.travel_x + 24 - ox)), int(round(self.origin_y + self.travel_y + 24 - oy)))
        pygame.draw.line(screen, (64, 72, 104), p0, p1, 4)
        pygame.draw.circle(screen, (118, 134, 178), p0, 4)
        pygame.draw.circle(screen, (118, 134, 178), p1, 4)

        frames = get_sheet("hazards/saw_blade.png", 2, self.width, self.height)
        if frames:
            screen.blit(frames[int(self._timer * 18.0) % len(frames)], (sx, sy))
        else:
            pygame.draw.circle(screen, (215, 224, 240), (sx + 24, sy + 24), 20)


class CrusherPillar(BiomeHazard):
    """Cột đá/băng cổ đại giáng mạnh xuống sàn rồi từ từ kéo lên (có vệt bóng cảnh báo trên sàn)."""
    __slots__ = ("top_y", "bottom_y", "state", "state_timer")

    def __init__(
        self,
        x: float,
        top_y: float,
        ground_y: int = gs.GROUND_Y,
        world_static: bool = True,
    ) -> None:
        super().__init__(x, top_y, 52, 68, 0.0, ground_y, "crusher_pillar", world_static=world_static)
        self.top_y = float(top_y)
        self.bottom_y = float(ground_y - self.height)
        self.state = "wait_top"  # wait_top -> warn -> slam -> rest -> rise
        self.state_timer = 0.9 + ((x * 0.003) % 0.8)
        self.damaging = False

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._timer += dt
        if self.state == "wait_top":
            self.damaging = False
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "warn"
                self.state_timer = 0.55
        elif self.state == "warn":
            self.damaging = False
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "slam"
                self.damaging = True
        elif self.state == "slam":
            self.damaging = True
            self.y += 720.0 * dt
            if self.y >= self.bottom_y:
                self.y = self.bottom_y
                self.state = "rest"
                self.state_timer = 0.75
        elif self.state == "rest":
            self.damaging = True
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "rise"
                self.damaging = False
        elif self.state == "rise":
            self.damaging = False
            self.y -= 175.0 * dt
            if self.y <= self.top_y:
                self.y = self.top_y
                self.state = "wait_top"
                self.state_timer = 1.25

    def get_rect(self) -> pygame.Rect:
        if not self.damaging:
            return pygame.Rect(-999, -999, 1, 1)
        return pygame.Rect(int(self.x + 5), int(self.y + 8), self.width - 10, self.height - 8)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        gy = int(round(self.ground_y - oy))
        if sx + self.width < -30 or sx > gs.SCREEN_WIDTH + 30:
            return
        # Bóng cảnh báo trên sàn khi sắp giáng xuống
        if self.state in ("warn", "slam"):
            col = (255, 78, 86) if self.state == "slam" else (255, 208, 72)
            pygame.draw.rect(screen, col, (sx + 6, gy - 6, self.width - 12, 6), border_radius=3)
        # Xích treo phía trên
        pygame.draw.line(screen, (92, 98, 128), (sx + self.width // 2, int(round(self.top_y - oy))), (sx + self.width // 2, sy), 4)
        jx = int(math.sin(self._timer * 50.0) * 3) if self.state == "warn" else 0
        sp = get_hazard_sprite("crusher_pillar", (self.width, self.height))
        if sp is not None:
            screen.blit(sp, (sx + jx, sy))
        else:
            pygame.draw.rect(screen, (96, 84, 112), (sx + jx, sy, self.width, self.height), border_radius=4)


class WindTunnelZone(BiomeHazard):
    """Luồng gió đẩy thẳng lên cao (updraft): bước vào nâng Dino bay bổng lên tầng cao bí mật!"""
    __slots__ = ("lift_vy",)

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        width: int = 72,
        height: int = 240,
        lift_vy: float = -480.0,
        world_static: bool = True,
    ) -> None:
        super().__init__(x, ground_y - height, width, height, speed, ground_y, "wind_tunnel", world_static=world_static)
        self.lift_vy = float(lift_vy)
        self.damaging = False

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        gy = int(round(self.ground_y - oy))
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        # Cửa gió ở đáy
        vent = get_hazard_sprite("wind_tunnel", (self.width, 32))
        if vent is not None:
            screen.blit(vent, (sx, gy - 28))
        # Dòng khí bay xoáy lên trên
        for i in range(4):
            off = (self._timer * 180.0 + i * (self.height / 4.0)) % max(40.0, float(self.height - 24))
            wy = int(gy - 24 - off)
            wx = sx + 14 + (i % 3) * 18 + int(math.sin(self._timer * 6.0 + i) * 5)
            pygame.draw.line(screen, (185, 245, 255), (wx, wy), (wx, wy - 20), 2)
            pygame.draw.polygon(screen, (132, 232, 255), [(wx, wy - 24), (wx - 5, wy - 16), (wx + 5, wy - 16)])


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
