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
from src.core.resources import get_enemy_sheet, load_image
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

    def blocks_frontal_attack(self, attacker_x: float) -> bool:
        """True nếu quái chặn đòn chém chính diện (vd: ShieldGuardEnemy)."""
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
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        frames = get_enemy_sheet(self.map_id, "walker", 2, self.width, self.height, flip_x=(self.facing > 0))
        if frames:
            if self.squashed_timer > 0.0:
                sq = pygame.transform.scale(frames[0], (self.width + 6, max(12, self.height // 3)))
                screen.blit(sq, (sx - 3, sy + self.height - sq.get_height()))
                return
            idx = int(self._anim * 6.5) % len(frames)
            screen.blit(frames[idx], (sx, sy))
            return
        body_col, _ = _BIOME_ENEMY_COLORS.get(self.map_id, _BIOME_ENEMY_COLORS["valley"])
        pygame.draw.ellipse(screen, body_col, (sx, sy, self.width, self.height))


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
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        if self.state in ("shell_idle", "shell_slide"):
            frames = get_enemy_sheet(self.map_id, "shell_idle", 2, self.width, self.height, flip_x=(self.facing > 0))
            if frames:
                idx = int(self._anim * (18.0 if self.state == "shell_slide" else 2.5)) % len(frames)
                screen.blit(frames[idx], (sx, sy))
                return
        frames = get_enemy_sheet(self.map_id, "shell", 2, self.width, self.height, flip_x=(self.facing > 0))
        if frames:
            idx = int(self._anim * 6.0) % len(frames)
            screen.blit(frames[idx], (sx, sy))
            return
        _, shell_col = _BIOME_ENEMY_COLORS.get(self.map_id, _BIOME_ENEMY_COLORS["valley"])
        pygame.draw.ellipse(screen, shell_col, (sx, sy, self.width, self.height))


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
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        frames = get_enemy_sheet(self.map_id, "spiky", 2, self.width, self.height, flip_x=(self.facing > 0))
        if frames:
            idx = int(self._anim * 6.0) % len(frames)
            screen.blit(frames[idx], (sx, sy))
            return
        pygame.draw.ellipse(screen, (196, 44, 68), (sx, sy, self.width, self.height))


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
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        frames = get_enemy_sheet(self.map_id, "shooter", 2, self.width, self.height, flip_x=(self.facing > 0))
        if frames:
            idx = 1 if self._fire_timer < 0.35 else 0
            screen.blit(frames[idx], (sx, sy))
            if self._fire_timer < 0.35:
                mx = sx + (self.width - 2 if self.facing > 0 else 2)
                pygame.draw.circle(screen, (255, 235, 95), (mx, sy + 16), 5)
            return
        pygame.draw.rect(screen, (52, 58, 86), (sx + 4, sy + 6, self.width - 8, self.height - 6), border_radius=6)


class ChargerEnemy(PlatformerEnemy):
    """Quái Húc Sừng (Triceratops Ram): thấy Dino ngang tầm sẽ cảnh báo '!' rồi lao húc cực nhanh!"""

    def __init__(self, x: float, y: float, map_id: str = "valley", speed: float = 88.0) -> None:
        super().__init__(x, y, width=52, height=40, map_id=map_id, speed=speed)
        self.kind = "charger"
        self.state = "patrol"  # "patrol" | "telegraph" | "charge" | "stunned"
        self.state_timer = 0.0
        self.charge_speed = 365.0

    def update(self, dt: float, tilemap: TileMap, player_pos: tuple[float, float] = (0.0, 0.0)) -> list[BossProjectile]:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._anim += dt
        if self.squashed_timer > 0.0:
            self.squashed_timer -= dt
            if self.squashed_timer <= 0.0:
                self.alive = False
            return []

        px, py = player_pos
        dx = px - (self.x + self.width * 0.5)
        dy = abs(py - (self.y + self.height * 0.5))

        if self.state == "patrol":
            self.smart_ledge = True
            self.vx = self.speed * self.facing
            self._move_with_tiles(tilemap, dt)
            if abs(dx) < 330.0 and dy < 72.0:
                self.facing = 1 if dx >= 0 else -1
                self.state = "telegraph"
                self.state_timer = 0.48
                self.vx = 0.0
        elif self.state == "telegraph":
            self.vx = 0.0
            self.state_timer -= dt
            self._move_with_tiles(tilemap, dt)
            if self.state_timer <= 0.0:
                self.state = "charge"
                self.state_timer = 1.15
                self.smart_ledge = False
                self.vx = self.charge_speed * self.facing
        elif self.state == "charge":
            self.state_timer -= dt
            hit_wall = self._move_with_tiles(tilemap, dt)
            if hit_wall:
                self.state = "stunned"
                self.state_timer = 1.15
                self.vx = 0.0
            elif self.state_timer <= 0.0:
                self.state = "patrol"
                self.smart_ledge = True
                self.vx = self.speed * self.facing
        elif self.state == "stunned":
            self.vx = 0.0
            self.state_timer -= dt
            self._move_with_tiles(tilemap, dt)
            if self.state_timer <= 0.0:
                self.state = "patrol"
                self.smart_ledge = True
                self.vx = self.speed * self.facing
        return []

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -30 or sx > gs.SCREEN_WIDTH + 30:
            return
        frames = get_enemy_sheet(self.map_id, "charger", 2, self.width, self.height, flip_x=(self.facing > 0))
        if frames:
            if self.squashed_timer > 0.0:
                sq = pygame.transform.scale(frames[0], (self.width + 8, max(12, self.height // 3)))
                screen.blit(sq, (sx - 4, sy + self.height - sq.get_height()))
                return
            rate = 14.0 if self.state == "charge" else (3.0 if self.state == "stunned" else 6.0)
            jx = int(math.sin(self._anim * 48.0) * 2) if self.state == "telegraph" else 0
            screen.blit(frames[int(self._anim * rate) % len(frames)], (sx + jx, sy))
        if self.state == "telegraph":
            cx = sx + self.width // 2
            pygame.draw.circle(screen, (255, 68, 78), (cx, sy - 14), 10)
            pygame.draw.rect(screen, (255, 250, 210), (cx - 2, sy - 20, 4, 8))
            pygame.draw.rect(screen, (255, 250, 210), (cx - 2, sy - 10, 4, 3))
        elif self.state == "stunned":
            cx = sx + self.width // 2
            for k in range(3):
                ang = self._anim * 6.0 + k * (math.tau / 3.0)
                pygame.draw.circle(screen, (255, 235, 95), (cx + int(math.cos(ang) * 16), sy - 8), 3)


class HopperEnemy(PlatformerEnemy):
    """Quái Nhảy Lò Xo (Spring Slime-Frog): bật nhảy vòng cung đều đặn, dẫm giữa không trung cực đã!"""

    def __init__(self, x: float, y: float, map_id: str = "valley", speed: float = 128.0) -> None:
        super().__init__(x, y, width=44, height=44, map_id=map_id, speed=speed)
        self.kind = "hopper"
        self._hop_cd = 0.75

    def update(self, dt: float, tilemap: TileMap, player_pos: tuple[float, float] = (0.0, 0.0)) -> list[BossProjectile]:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._anim += dt
        if self.squashed_timer > 0.0:
            self.squashed_timer -= dt
            if self.squashed_timer <= 0.0:
                self.alive = False
            return []

        if self.on_ground:
            self.vx = 0.0
            self._hop_cd -= dt
            if self._hop_cd <= 0.0:
                self._hop_cd = 1.05
                # Đôi khi xoay về hướng Dino nếu gần
                px = player_pos[0]
                if abs(px - self.x) < 420.0:
                    self.facing = 1 if px >= self.x else -1
                self.vy = -560.0
                self.vx = self.speed * self.facing
                self.on_ground = False
        self._move_with_tiles(tilemap, dt)
        return []

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        frames = get_enemy_sheet(self.map_id, "hopper", 2, self.width, self.height, flip_x=(self.facing > 0))
        if frames:
            if self.squashed_timer > 0.0:
                sq = pygame.transform.scale(frames[0], (self.width + 6, max(12, self.height // 3)))
                screen.blit(sq, (sx - 3, sy + self.height - sq.get_height()))
                return
            idx = 0 if self.on_ground else 1
            screen.blit(frames[idx], (sx, sy))


class ShieldGuardEnemy(PlatformerEnemy):
    """Kỵ Sĩ Khiên (Shield Guard): chặn đòn Kiếm trực diện! Phải dẫm từ trên đầu hoặc Dash vòng sau lưng."""

    def __init__(self, x: float, y: float, map_id: str = "valley", speed: float = 72.0) -> None:
        super().__init__(x, y, width=48, height=48, map_id=map_id, speed=speed)
        self.kind = "shield_guard"
        self.block_flash = 0.0

    def blocks_frontal_attack(self, attacker_x: float) -> bool:
        cx = self.x + self.width * 0.5
        from_front = (self.facing > 0 and attacker_x > cx) or (self.facing < 0 and attacker_x < cx)
        if from_front:
            self.block_flash = 0.25
        return from_front

    def update(self, dt: float, tilemap: TileMap, player_pos: tuple[float, float] = (0.0, 0.0)) -> list[BossProjectile]:
        if self.block_flash > 0.0:
            self.block_flash = max(0.0, self.block_flash - dt)
        return super().update(dt, tilemap, player_pos=player_pos)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -28 or sx > gs.SCREEN_WIDTH + 28:
            return
        frames = get_enemy_sheet(self.map_id, "shield_guard", 2, self.width, self.height, flip_x=(self.facing > 0))
        if frames:
            if self.squashed_timer > 0.0:
                sq = pygame.transform.scale(frames[0], (self.width + 6, max(12, self.height // 3)))
                screen.blit(sq, (sx - 3, sy + self.height - sq.get_height()))
                return
            img = frames[int(self._anim * 5.0) % len(frames)]
            screen.blit(img, (sx, sy))
            if self.block_flash > 0.0:
                sh_x = sx + self.width - 8 if self.facing > 0 else sx + 2
                pygame.draw.rect(screen, (140, 240, 255), (sh_x, sy + 8, 6, self.height - 16), border_radius=2)
