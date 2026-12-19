"""
Mario-Style Platformer Enemies - 5 dòng quái vật sống động theo 6 Biome:
1. WalkerEnemy (Goomba / Red Patrol): đi tuần, quay đầu ở tường/mép vực, dẫm bẹp + nảy lên!
2. ShellEnemy (Koopa Troopa): dẫm lần 1 rụt vào mai -> chạm/dẫm lần 2 đá mai trượt 620 px/s húc đổ chuỗi quái!
3. FlyerEnemy (Paratroopa / Biome Aerial): dùng sprite bay theo Biome, bay tuần tra hình sin, dẫm giữa không trung!
4. SpikyEnemy (Spiny / Crystal Golem): gai sắc trên lưng -> miễn nhiễm dẫm thường, hạ bằng Kiếm / Mai trượt / Skill!
5. ShooterEnemy (Turret): đứng gác bắn đạn chậm có viền vàng Parry được bằng Kiếm (T)!
"""
from __future__ import annotations

import math
from typing import Optional

import pygame

import config.settings as gs
from config.maps import get_map_config
from src.core.resources import load_image
from src.entities.level_tiles import TileMap
from src.entities.projectiles import BossProjectile

_aerial_frames_cache: dict[tuple[str, int, int], list[pygame.Surface]] = {}


def _outline_sprite(sprite: pygame.Surface, lift: int = 20) -> pygame.Surface:
    w, h = sprite.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    mask = pygame.mask.from_surface(sprite)
    dark = mask.to_surface(setcolor=(14, 10, 22, 245), unsetcolor=(0, 0, 0, 0))
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        out.blit(dark, (ox, oy))
    bright = sprite.copy()
    if lift > 0:
        bright.fill((lift, lift, lift, 0), special_flags=pygame.BLEND_RGBA_ADD)
    out.blit(bright, (0, 0))
    return out


def _get_aerial_frames(map_id: str, w: int, h: int) -> list[pygame.Surface]:
    key = (map_id, w, h)
    if key not in _aerial_frames_cache:
        cfg = get_map_config(map_id)
        frames: list[pygame.Surface] = []
        for path in cfg.aerial_frames:
            img = load_image(path, (w, h))
            if img is not None:
                frames.append(_outline_sprite(img, lift=24))
        if not frames and map_id != "valley":
            return _get_aerial_frames("valley", w, h)
        _aerial_frames_cache[key] = frames
    return _aerial_frames_cache[key]

_BIOME_ENEMY_COLORS: dict[str, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    "valley": ((188, 98, 56), (72, 186, 86)),
    "desert": ((222, 152, 58), (204, 114, 48)),
    "volcano": ((215, 68, 42), (142, 48, 56)),
    "glacier": ((76, 174, 224), (138, 226, 255)),
    "cyber": ((178, 72, 238), (68, 232, 255)),
    "void_core": ((236, 178, 52), (168, 74, 232)),
}


class PlatformerEnemy:
    """Base class quái vật 2D Platformer có trọng lực, va chạm TileMap và phản hồi Stomp / Shell / Kiếm."""

    def __init__(
        self,
        x: float,
        y: float,
        width: int = 42,
        height: int = 40,
        map_id: str = "valley",
        speed: float = 95.0,
        facing: int = -1,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.width = int(width)
        self.height = int(height)
        self.map_id = map_id
        self.speed = float(speed)
        self.facing = -1 if facing < 0 else 1
        self.vx = self.speed * self.facing
        self.vy = 0.0
        self.alive = True
        self.squashed_timer = 0.0
        self.stompable = True
        self.is_aerial = False
        self.on_ground = False
        self.kind = "walker"
        self._anim = 0.0
        self.smart_ledge = True
        self.shell_combo_kills = 0

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def is_hazardous(self) -> bool:
        return self.alive and self.squashed_timer <= 0.0

    def is_sliding_shell(self) -> bool:
        return False

    def on_stomped(self, strong: bool = False) -> tuple[bool, int]:
        """Xử lý khi Dino nhảy dẫm lên đầu. Trả về (killed_or_disabled, score_bonus)."""
        if not self.stompable and not strong:
            return False, 0
        self.squashed_timer = 0.30
        self.vx = 0.0
        self.vy = 0.0
        return True, 12

    def on_killed_by_attack(self) -> int:
        """Bị hạ bởi Kiếm, Active Skill, FEVER hoặc Mai rùa trượt."""
        self.alive = False
        return 15

    def _move_with_tiles(self, tilemap: TileMap, dt: float) -> bool:
        """Di chuyển X/Y có va chạm tường & sàn. Trả về True nếu vừa đụng tường quay đầu."""
        hit_wall = False
        # Trục X
        self.x += self.vx * dt
        rect = self.get_rect()
        for _, _, _, trect in tilemap.query_solid_tiles(rect):
            if self.vx > 0:
                self.x = float(trect.left - self.width)
                self.facing = -1
                self.vx = -abs(self.vx)
                hit_wall = True
            elif self.vx < 0:
                self.x = float(trect.right)
                self.facing = 1
                self.vx = abs(self.vx)
                hit_wall = True
            rect = self.get_rect()

        # Giữ trong biên trái/phải map
        if self.x < 4.0:
            self.x = 4.0
            self.facing = 1
            self.vx = abs(self.vx)
            hit_wall = True
        elif self.x + self.width > tilemap.pixel_width - 4:
            self.x = float(tilemap.pixel_width - 4 - self.width)
            self.facing = -1
            self.vx = -abs(self.vx)
            hit_wall = True

        # Trục Y + trọng lực
        prev_bottom = self.y + self.height
        self.vy = min(gs.PLAT_MAX_FALL_SPEED, self.vy + gs.PLAT_GRAVITY * dt)
        self.y += self.vy * dt
        self.on_ground = False
        rect = self.get_rect()
        for _, _, _, trect in tilemap.query_solid_tiles(rect):
            if self.vy >= 0.0:
                self.y = float(trect.top - self.height)
                self.vy = 0.0
                self.on_ground = True
            else:
                self.y = float(trect.bottom)
                self.vy = 0.0
            rect = self.get_rect()

        if not self.on_ground and self.vy >= 0.0:
            for _, _, orect in tilemap.query_oneway_tiles(rect):
                if prev_bottom <= orect.top + 10:
                    self.y = float(orect.top - self.height)
                    self.vy = 0.0
                    self.on_ground = True
                    break

        # Quay đầu ở mép vực để không tự nhảy xuống hố vô duyên (trừ khi đang trượt mai!)
        if self.on_ground and self.smart_ledge and not self.is_sliding_shell() and abs(self.vx) > 5.0:
            ts = tilemap.tile_size
            probe_x = int(self.x + self.width + 4) if self.facing > 0 else int(self.x - 4)
            probe_col = probe_x // ts
            probe_row = int(self.y + self.height + 6) // ts
            has_floor = tilemap.is_solid(probe_col, probe_row) or (
                tilemap.get_tile(probe_col, probe_row) == 2  # ONE_WAY
            )
            if not has_floor:
                self.facing *= -1
                self.vx = abs(self.vx) * self.facing

        if self.y > tilemap.pixel_height + 160:
            self.alive = False
        return hit_wall

    def update(self, dt: float, tilemap: TileMap, player_pos: tuple[float, float] = (0.0, 0.0)) -> list[BossProjectile]:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._anim += dt
        if self.squashed_timer > 0.0:
            self.squashed_timer -= dt
            if self.squashed_timer <= 0.0:
                self.alive = False
            return []
        self._move_with_tiles(tilemap, dt)
        return []

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        raise NotImplementedError


class WalkerEnemy(PlatformerEnemy):
    """Quái đi tuần cổ điển kiểu Goomba — biểu cảm sinh động, dẫm bẹp + nảy lên cực đã."""

    def __init__(self, x: float, y: float, map_id: str = "valley", speed: float = 98.0, smart_ledge: bool = True) -> None:
        super().__init__(x, y, width=42, height=38, map_id=map_id, speed=speed)
        self.kind = "walker"
        self.smart_ledge = smart_ledge

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        body_col, accent = _BIOME_ENEMY_COLORS.get(self.map_id, _BIOME_ENEMY_COLORS["valley"])
        ink = (20, 14, 28)

        if self.squashed_timer > 0.0:
            r = pygame.Rect(sx - 4, sy + self.height - 14, self.width + 8, 14)
            pygame.draw.ellipse(screen, body_col, r)
            pygame.draw.ellipse(screen, ink, r, 2)
            return

        step_bob = int(abs(math.sin(self._anim * 10.0)) * 3)
        # Chân bước lạch bạch
        leg_off = int(math.sin(self._anim * 12.0) * 4)
        pygame.draw.ellipse(screen, (52, 34, 42), (sx + 6 + leg_off, sy + self.height - 10, 12, 10))
        pygame.draw.ellipse(screen, (52, 34, 42), (sx + self.width - 18 - leg_off, sy + self.height - 10, 12, 10))

        # Thân mũ nấm / bọ sắc nét
        body_r = pygame.Rect(sx + 2, sy + 2 - step_bob, self.width - 4, self.height - 8)
        pygame.draw.ellipse(screen, body_col, body_r)
        pygame.draw.ellipse(screen, accent, (body_r.x + 6, body_r.y + 4, body_r.width - 12, 10))
        pygame.draw.ellipse(screen, ink, body_r, 2)

        # Đôi mắt cau có hướng theo chiều đi
        eye_shift = 4 if self.facing > 0 else -4
        cx = sx + self.width // 2 + eye_shift
        ey = sy + 16 - step_bob
        for ex in (cx - 7, cx + 5):
            pygame.draw.rect(screen, (255, 255, 255), (ex - 3, ey - 4, 7, 9), border_radius=2)
            pygame.draw.rect(screen, ink, (ex - 1 + (1 if self.facing > 0 else -1), ey - 1, 3, 5))
        # Lông mày sắc cạnh
        pygame.draw.line(screen, ink, (cx - 11, ey - 6), (cx - 2, ey - 3), 2)
        pygame.draw.line(screen, ink, (cx + 10, ey - 6), (cx + 1, ey - 3), 2)


class ShellEnemy(PlatformerEnemy):
    """Quái Mai Rùa kiểu Koopa Troopa: Dẫm -> rụt vào mai -> Đá trượt 620 px/s húc sạch hàng quái!"""

    def __init__(self, x: float, y: float, map_id: str = "valley", speed: float = 92.0) -> None:
        super().__init__(x, y, width=44, height=46, map_id=map_id, speed=speed)
        self.kind = "shell"
        self.state = "walk"  # "walk" | "shell_idle" | "shell_slide"
        self.shell_recover_timer = 0.0
        self.kick_grace_timer = 0.0

    def is_hazardous(self) -> bool:
        if not self.alive or self.squashed_timer > 0.0:
            return False
        if self.state == "shell_idle":
            return False
        if self.state == "shell_slide" and self.kick_grace_timer > 0.0:
            return False
        return True

    def is_sliding_shell(self) -> bool:
        return self.alive and self.state == "shell_slide"

    def kick(self, direction: int) -> None:
        """Đá mai rùa trượt tốc độ cao theo hướng chỉ định (+1 hoặc -1)."""
        d = 1 if direction >= 0 else -1
        self.state = "shell_slide"
        self.facing = d
        self.vx = 620.0 * d
        self.smart_ledge = False
        self.kick_grace_timer = 0.16
        self.shell_combo_kills = 0

    def on_stomped(self, strong: bool = False) -> tuple[bool, int]:
        if strong:
            self.alive = False
            return True, 20
        if self.state == "walk":
            self.state = "shell_idle"
            self.vx = 0.0
            self.y += 12.0
            self.height = 34
            self.shell_recover_timer = 5.5
            return True, 12
        if self.state == "shell_idle":
            self.kick(self.facing)
            return True, 10
        # Đang trượt -> dẫm lên dừng mai lại!
        self.state = "shell_idle"
        self.vx = 0.0
        self.shell_recover_timer = 5.0
        return True, 8

    def update(self, dt: float, tilemap: TileMap, player_pos: tuple[float, float] = (0.0, 0.0)) -> list[BossProjectile]:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._anim += dt
        if self.kick_grace_timer > 0.0:
            self.kick_grace_timer = max(0.0, self.kick_grace_timer - dt)
        if self.state == "shell_idle":
            self.shell_recover_timer -= dt
            if self.shell_recover_timer <= 0.0:
                self.state = "walk"
                self.y -= 12.0
                self.height = 46
                self.vx = self.speed * self.facing
                self.smart_ledge = True
        self._move_with_tiles(tilemap, dt)
        return []

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        _, shell_col = _BIOME_ENEMY_COLORS.get(self.map_id, _BIOME_ENEMY_COLORS["valley"])
        ink = (18, 14, 28)

        if self.state in ("shell_idle", "shell_slide"):
            sh_r = pygame.Rect(sx + 2, sy + 2, self.width - 4, self.height - 2)
            pygame.draw.ellipse(screen, shell_col, sh_r)
            pygame.draw.ellipse(screen, (255, 245, 210), (sh_r.x + 4, sh_r.bottom - 10, sh_r.width - 8, 8))
            stripe_off = int((self._anim * 36) % 12) if self.state == "shell_slide" else 0
            pygame.draw.line(screen, (255, 250, 235), (sh_r.x + 8 + stripe_off % 8, sh_r.y + 8), (sh_r.right - 8, sh_r.y + 8), 3)
            pygame.draw.ellipse(screen, ink, sh_r, 2)
            return

        bob = int(abs(math.sin(self._anim * 9.0)) * 3)
        # Mai lưng
        shell_r = pygame.Rect(sx + (4 if self.facing > 0 else 10), sy + 12 - bob, 30, 28)
        pygame.draw.ellipse(screen, shell_col, shell_r)
        pygame.draw.ellipse(screen, (255, 245, 200), shell_r.inflate(-10, -14), 2)
        pygame.draw.ellipse(screen, ink, shell_r, 2)

        # Đầu hướng theo facing
        hx = sx + (28 if self.facing > 0 else 2)
        head_r = pygame.Rect(hx, sy + 2 - bob, 16, 18)
        pygame.draw.ellipse(screen, (255, 218, 92), head_r)
        pygame.draw.ellipse(screen, ink, head_r, 2)
        ex = head_r.centerx + (3 if self.facing > 0 else -3)
        pygame.draw.circle(screen, (255, 255, 255), (ex, head_r.y + 7), 4)
        pygame.draw.circle(screen, ink, (ex + self.facing, head_r.y + 7), 2)
        # Chân
        pygame.draw.rect(screen, (245, 168, 52), (sx + 10, sy + self.height - 9, 10, 9), border_radius=3)
        pygame.draw.rect(screen, (245, 168, 52), (sx + 24, sy + self.height - 9, 10, 9), border_radius=3)


class FlyerEnemy(PlatformerEnemy):
    """Quái bay tuần tra (dùng sprite aerial của từng Biome): Dẫm đầu giữa không trung để nhảy nối tiếp!"""

    def __init__(
        self,
        x: float,
        y: float,
        map_id: str = "valley",
        patrol_range: float = 160.0,
        amplitude: float = 28.0,
        speed: float = 105.0,
    ) -> None:
        super().__init__(x, y, width=62, height=44, map_id=map_id, speed=speed)
        self.kind = "flyer"
        self.is_aerial = True
        self.origin_x = float(x)
        self.origin_y = float(y)
        self.patrol_range = float(patrol_range)
        self.amplitude = float(amplitude)
        self._frame_idx = 0
        self._frame_timer = 0.0

    def update(self, dt: float, tilemap: TileMap, player_pos: tuple[float, float] = (0.0, 0.0)) -> list[BossProjectile]:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._anim += dt
        if self.squashed_timer > 0.0:
            self.squashed_timer -= dt
            self.y += 280.0 * dt
            if self.squashed_timer <= 0.0:
                self.alive = False
            return []

        self.x += self.vx * dt
        if self.x < self.origin_x - self.patrol_range:
            self.x = self.origin_x - self.patrol_range
            self.facing = 1
            self.vx = abs(self.speed)
        elif self.x > self.origin_x + self.patrol_range:
            self.x = self.origin_x + self.patrol_range
            self.facing = -1
            self.vx = -abs(self.speed)
        self.y = self.origin_y + math.sin(self._anim * 3.4) * self.amplitude

        frames = _get_aerial_frames(self.map_id, self.width, self.height)
        if frames:
            self._frame_timer += dt
            if self._frame_timer >= 0.09:
                self._frame_timer = 0.0
                self._frame_idx = (self._frame_idx + 1) % len(frames)
        return []

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -30 or sx > gs.SCREEN_WIDTH + 30:
            return
        frames = _get_aerial_frames(self.map_id, self.width, self.height)
        if frames:
            img = frames[self._frame_idx % len(frames)]
            if self.facing > 0:
                img = pygame.transform.flip(img, True, False)
            if self.squashed_timer > 0.0:
                img = pygame.transform.flip(img, False, True)
            screen.blit(img, (sx, sy))
        else:
            pygame.draw.ellipse(screen, (120, 175, 255), (sx, sy, self.width, self.height))


class SpikyEnemy(PlatformerEnemy):
    """Quái Gai kiểu Spiny: Có gai nhọn trên đầu -> KHÔNG dẫm thường được (dùng Kiếm, Mai trượt hoặc Skill!)."""

    def __init__(self, x: float, y: float, map_id: str = "valley", speed: float = 82.0) -> None:
        super().__init__(x, y, width=44, height=40, map_id=map_id, speed=speed)
        self.kind = "spiky"
        self.stompable = False

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        ink = (18, 12, 26)
        cfg = get_map_config(self.map_id)
        # 3 gai sắc cảnh báo trên lưng
        for i in range(3):
            bx = sx + 6 + i * 12
            pts = [(bx, sy + 14), (bx + 5, sy - 4), (bx + 10, sy + 14)]
            pygame.draw.polygon(screen, (255, 240, 240), pts)
            pygame.draw.polygon(screen, (245, 58, 78), [(bx + 2, sy + 8), (bx + 5, sy - 3), (bx + 8, sy + 8)])
            pygame.draw.polygon(screen, ink, pts, 2)
        body = pygame.Rect(sx + 2, sy + 12, self.width - 4, self.height - 12)
        pygame.draw.rect(screen, (196, 44, 68), body, border_radius=10)
        pygame.draw.rect(screen, cfg.accent_color, (body.x + 6, body.y + 4, body.width - 12, 6), border_radius=3)
        pygame.draw.rect(screen, ink, body, 2, border_radius=10)
        ex = sx + (self.width - 12 if self.facing > 0 else 10)
        pygame.draw.circle(screen, (255, 232, 85), (ex, sy + 24), 4)
        pygame.draw.circle(screen, ink, (ex + self.facing, sy + 24), 2)


class ShooterEnemy(PlatformerEnemy):
    """Trụ pháo gác đường: đứng canh trên bệ và bắn mũi đạn chậm Parry được bằng Kiếm (T)!"""

    def __init__(self, x: float, y: float, map_id: str = "valley", fire_interval: float = 2.6) -> None:
        super().__init__(x, y, width=44, height=48, map_id=map_id, speed=0.0)
        self.kind = "shooter"
        self.vx = 0.0
        self.fire_interval = float(fire_interval)
        self._fire_timer = 1.4

    def update(self, dt: float, tilemap: TileMap, player_pos: tuple[float, float] = (0.0, 0.0)) -> list[BossProjectile]:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._anim += dt
        if self.squashed_timer > 0.0:
            self.squashed_timer -= dt
            if self.squashed_timer <= 0.0:
                self.alive = False
            return []
        self._move_with_tiles(tilemap, dt)
        self.vx = 0.0
        px, py = player_pos
        dist_x = px - (self.x + self.width * 0.5)
        self.facing = 1 if dist_x >= 0 else -1
        if abs(dist_x) <= 680.0 and abs(py - self.y) <= 280.0:
            self._fire_timer -= dt
            if self._fire_timer <= 0.0:
                self._fire_timer = self.fire_interval
                col = get_map_config(self.map_id).accent_color
                bx = self.x + (self.width + 4 if self.facing > 0 else -38)
                return [
                    BossProjectile(
                        bx,
                        self.y + 12,
                        vx=320.0 * self.facing,
                        vy=0.0,
                        width=38,
                        height=24,
                        color=col,
                        kind="high_bolt",
                        parriable=True,
                        world_space=True,
                    )
                ]
        return []

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        ink = (18, 16, 28)
        col = get_map_config(self.map_id).accent_color
        # Thân trụ đá / robot pháo
        body = pygame.Rect(sx + 4, sy + 6, self.width - 8, self.height - 6)
        pygame.draw.rect(screen, (52, 58, 86), body, border_radius=8)
        pygame.draw.rect(screen, col, (body.x + 4, body.y + 4, body.width - 8, 8), border_radius=3)
        pygame.draw.rect(screen, ink, body, 2, border_radius=8)
        # Nòng pháo quay về phía Dino
        barrel_x = sx + self.width - 6 if self.facing > 0 else sx - 8
        pygame.draw.rect(screen, (28, 32, 52), (barrel_x, sy + 16, 14, 14), border_radius=3)
        pygame.draw.rect(screen, (255, 220, 85), (barrel_x, sy + 16, 14, 14), 2, border_radius=3)
        # Mắt cảm biến đỏ
        pygame.draw.circle(screen, (255, 78, 92), (sx + self.width // 2 + self.facing * 4, sy + 23), 5)
