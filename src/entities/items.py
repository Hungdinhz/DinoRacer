"""
Items - 9 loại vật phẩm & power-up (chuẩn snake_case trong assets/images/items/):
Coin, Shield, SpeedItem, X2Item, SwordItem, MagnetItem, SlowMoItem, DoubleJumpItem, MysteryChestItem.
"""
from __future__ import annotations

import math
import random
import pygame

import config.settings as gs
from src.core.resources import get_item_sprite, get_sheet
from src.core.utils import get_cached_font


class Item:
    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        world_static: bool = False,
    ) -> None:
        self.x: float = float(x)
        self.y: float = 0.0
        self.base_y: float = 0.0
        self.ground_y: int = ground_y
        self.speed: float = float(speed)
        self.world_static: bool = bool(world_static)
        self.pop_vy: float = 0.0
        self.pop_target_y: float | None = None
        self.width: int = 0
        self.height: int = 0
        self.bonus_points: int = 0
        self.is_collected: bool = False
        self._bob_phase: float = (x * 0.02) % (2.0 * math.pi)

    def start_pop_out(self, target_y: float) -> None:
        """Hiệu ứng vật phẩm trồi nảy lên từ khối gạch ? kiểu Mario."""
        self.world_static = True
        self.pop_target_y = float(target_y)
        self.pop_vy = -260.0

    def update(self, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        if not self.world_static:
            self.x -= self.speed * (dt * gs.REF_FPS)
        if self.pop_target_y is not None:
            self.base_y += self.pop_vy * dt
            if self.base_y <= self.pop_target_y:
                self.base_y = self.pop_target_y
                self.pop_target_y = None
                self.pop_vy = 0.0
            self.y = self.base_y
            return
        self._bob_phase += dt * 4.5
        self.y = self.base_y + math.sin(self._bob_phase) * 4.0

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        raise NotImplementedError

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def is_off_screen(self) -> bool:
        if self.world_static:
            return False
        return (self.x + self.width) < -10


class Coin(Item):
    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        y_offset: float = 0.0,
        world_static: bool = False,
    ) -> None:
        super().__init__(x, speed, ground_y=ground_y, world_static=world_static)
        self.width = gs.COIN_WIDTH
        self.height = gs.COIN_HEIGHT
        self.base_y = float(ground_y - self.height - 22 - y_offset)
        self.y = self.base_y
        self.bonus_points = 2
        self._font = get_cached_font("vn", 20, bold=True)
        self.current_frame = 0.0
        self.animation_fps = 10.0
        self.frames = get_sheet("items/coin.png", 4, self.width, self.height)

    def update(self, dt: float = 1.0 / 60.0) -> None:
        super().update(dt)
        if self.frames:
            self.current_frame = (self.current_frame + max(0.0, min(dt, gs.MAX_DT)) * self.animation_fps) % len(self.frames)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -20 or sx > gs.SCREEN_WIDTH + 20:
            return
        if self.frames:
            screen.blit(self.frames[int(self.current_frame)], (sx, sy))
        else:
            center = (sx + self.width // 2, sy + self.height // 2)
            pygame.draw.circle(screen, (255, 215, 0), center, self.width // 2)
            text = self._font.render("$", True, (150, 95, 10))
            screen.blit(text, text.get_rect(center=center))


class _SimplePowerup(Item):
    _sprite_key: str = ""
    _fallback_color: tuple[int, int, int] = (200, 200, 200)
    _fallback_label: str = "?"
    _fallback_text_color: tuple[int, int, int] = (255, 255, 255)

    def __init__(
        self,
        x: float,
        speed: float,
        width: int,
        height: int,
        y_pad: int,
        ground_y: int = gs.GROUND_Y,
        world_static: bool = False,
    ) -> None:
        super().__init__(x, speed, ground_y=ground_y, world_static=world_static)
        self.width = width
        self.height = height
        self.base_y = float(ground_y - self.height - y_pad)
        self.y = self.base_y
        self.bonus_points = 5
        self._font = get_cached_font("vn", 20, bold=True)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -20 or sx > gs.SCREEN_WIDTH + 20:
            return
        sprite = get_item_sprite(self._sprite_key)
        if sprite is not None:
            screen.blit(sprite, (sx, sy))
        else:
            center = (sx + self.width // 2, sy + self.height // 2)
            pygame.draw.circle(screen, self._fallback_color, center, self.width // 2)
            text = self._font.render(self._fallback_label, True, self._fallback_text_color)
            screen.blit(text, text.get_rect(center=center))


class Shield(_SimplePowerup):
    _sprite_key = "shield"
    _fallback_color = (0, 191, 255)
    _fallback_label = "S"
    _fallback_text_color = (25, 25, 112)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, gs.ITEM_WIDTH, gs.ITEM_HEIGHT, 14, ground_y=ground_y)


class SpeedItem(_SimplePowerup):
    _sprite_key = "speed"
    _fallback_color = (255, 85, 30)
    _fallback_label = "F"

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, gs.ITSPEED_WIDTH, gs.ITSPEED_HEIGHT, 12, ground_y=ground_y)


class X2Item(_SimplePowerup):
    _sprite_key = "x2"
    _fallback_color = (150, 70, 235)
    _fallback_label = "x2"

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, gs.X2COIN_WIDTH, gs.X2COIN_HEIGHT, 12, ground_y=ground_y)


class SwordItem(_SimplePowerup):
    _sprite_key = "sword"
    _fallback_color = (215, 225, 240)
    _fallback_label = "K"
    _fallback_text_color = (40, 50, 70)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, gs.SWORD_ITEM_WIDTH, gs.SWORD_ITEM_HEIGHT, 12, ground_y=ground_y)


class MagnetItem(_SimplePowerup):
    _sprite_key = "magnet"
    _fallback_color = (235, 65, 75)
    _fallback_label = "M"
    _fallback_text_color = (255, 235, 110)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, gs.MAGNET_ITEM_WIDTH, gs.MAGNET_ITEM_HEIGHT, 14, ground_y=ground_y)


class SlowMoItem(_SimplePowerup):
    _sprite_key = "slowmo"
    _fallback_color = (75, 210, 255)
    _fallback_label = "T"
    _fallback_text_color = (18, 30, 62)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, gs.SLOWMO_ITEM_WIDTH, gs.SLOWMO_ITEM_HEIGHT, 14, ground_y=ground_y)


class DoubleJumpItem(_SimplePowerup):
    _sprite_key = "double_jump"
    _fallback_color = (115, 235, 255)
    _fallback_label = "2J"
    _fallback_text_color = (20, 48, 86)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, gs.DOUBLE_JUMP_ITEM_WIDTH, gs.DOUBLE_JUMP_ITEM_HEIGHT, 16, ground_y=ground_y)


class MysteryChestItem(Item):
    """Rương Kho Báu Bí Ẩn (hiếm): +15 Xu, +2 Kiếm hoặc Combo Khiên + Nam Châm."""

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.CHEST_ITEM_WIDTH
        self.height = gs.CHEST_ITEM_HEIGHT
        self.base_y = float(ground_y - self.height - 12)
        self.y = self.base_y
        self.bonus_points = 10
        self._font = get_cached_font("vn", 22, bold=True)
        self.frames = get_sheet("items/chest.png", 4, self.width, self.height)
        self.current_frame = 0.0

    def update(self, dt: float = 1.0 / 60.0) -> None:
        super().update(dt)
        if self.frames:
            self.current_frame = (self.current_frame + max(0.0, min(dt, gs.MAX_DT)) * 4.5) % len(self.frames)

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        cx = int(sx + self.width * 0.5)
        cy = int(sy + self.height * 0.5)
        pulse = int(math.sin(self._bob_phase * 1.4) * 3)
        pygame.draw.circle(screen, (255, 215, 75), (cx, cy), self.width // 2 + 5 + pulse, 2)
        if self.frames:
            screen.blit(self.frames[int(self.current_frame)], (sx, sy))
        else:
            sprite = get_item_sprite("chest")
            if sprite is not None:
                screen.blit(sprite, (sx, sy))
            else:
                pygame.draw.rect(screen, (210, 145, 40), pygame.Rect(sx, sy, self.width, self.height), border_radius=8)
                text = self._font.render("?", True, (255, 245, 190))
                screen.blit(text, text.get_rect(center=(cx, cy)))


class EnergyOrbItem(_SimplePowerup):
    """Lõi Năng Lượng: nạp ngay +38% thanh Kỹ Năng Chủ Động (Active Skill)."""
    _sprite_key = "energy_orb"
    _fallback_color = (95, 225, 255)
    _fallback_label = "E"
    _fallback_text_color = (22, 18, 56)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, y_pad: int = 24) -> None:
        super().__init__(x, speed, gs.ENERGY_ORB_WIDTH, gs.ENERGY_ORB_HEIGHT, y_pad, ground_y=ground_y)


class HeartItem(_SimplePowerup):
    """Trái Tim Hồi Máu (Story Mode): phục hồi +1 Tim HP."""
    _sprite_key = "heart"
    _fallback_color = (240, 62, 92)
    _fallback_label = "+"
    _fallback_text_color = (255, 255, 255)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, y_pad: int = 28) -> None:
        super().__init__(x, speed, gs.HEART_ITEM_WIDTH, gs.HEART_ITEM_HEIGHT, y_pad, ground_y=ground_y)


class FeverStarItem(_SimplePowerup):
    """Sao Bùng Nổ: nạp ngay +45% thanh FEVER Mode!"""
    _sprite_key = "fever_star"
    _fallback_color = (255, 215, 65)
    _fallback_label = "*"
    _fallback_text_color = (65, 34, 12)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, y_pad: int = 34) -> None:
        super().__init__(x, speed, gs.FEVER_STAR_WIDTH, gs.FEVER_STAR_HEIGHT, y_pad, ground_y=ground_y)


class CounterOrbItem(Item):
    """Lõi Phản Công (trận Đấu Boss): chạm vào sẽ phóng đạn truy đuổi gây sát thương lớn lên Boss!"""

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, y_offset: float = 18.0) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.COUNTER_ORB_WIDTH
        self.height = gs.COUNTER_ORB_HEIGHT
        self.base_y = float(ground_y - self.height - 22 - y_offset)
        self.y = self.base_y
        self.bonus_points = 10

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        cx, cy = int(sx + self.width * 0.5), int(sy + self.height * 0.5)
        pulse = int(math.sin(self._bob_phase * 2.0) * 3)
        r = self.width // 2 + 5 + pulse
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        pygame.draw.polygon(screen, (255, 195, 58), pts, 2)
        sp = get_item_sprite("energy_orb")
        if sp is not None:
            screen.blit(sp, (sx, sy))
        else:
            pygame.draw.polygon(screen, (255, 195, 65), pts)


class FossilRelicItem(Item):
    """Hóa Thạch Cổ Đại hiếm (18 mẫu, 3/Biome) ẩn trong Phòng Bí Mật và tuyến khám phá trên cao!"""

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        fossil_id: str = "valley_1",
        world_static: bool = True,
    ) -> None:
        super().__init__(x, speed, ground_y=ground_y, world_static=world_static)
        self.width = 44
        self.height = 44
        self.fossil_id = fossil_id
        self.base_y = float(ground_y - self.height - 20)
        self.y = self.base_y
        self.bonus_points = 35

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(round(self.x - ox)), int(round(self.y - oy))
        if sx + self.width < -24 or sx > gs.SCREEN_WIDTH + 24:
            return
        cx, cy = sx + self.width // 2, sy + self.height // 2
        glow_r = 24 + int(math.sin(self._bob_phase * 1.4) * 3)
        pygame.draw.circle(screen, (255, 198, 65), (cx, cy), glow_r, 2)
        sp = get_item_sprite("fossil")
        if sp is not None:
            screen.blit(sp, (sx, sy))
        else:
            pygame.draw.circle(screen, (242, 162, 42), (cx, cy), 18)


POWERUP_CLASS_MAP = {
    "shield": Shield,
    "speed": SpeedItem,
    "x2": X2Item,
    "sword": SwordItem,
    "magnet": MagnetItem,
    "slowmo": SlowMoItem,
    "double_jump": DoubleJumpItem,
    "chest": MysteryChestItem,
    "energy_orb": EnergyOrbItem,
    "heart": HeartItem,
    "fever_star": FeverStarItem,
    "counter_orb": CounterOrbItem,
    "fossil": FossilRelicItem,
}


def choose_weighted_powerup(rng=None) -> str:
    r = rng if rng is not None else random
    keys = list(gs.POWERUP_WEIGHTS.keys())
    weights = [gs.POWERUP_WEIGHTS[k] for k in keys]
    pick = r.uniform(0.0, float(sum(weights)))
    upto = 0.0
    for k, w in zip(keys, weights):
        upto += w
        if pick <= upto:
            return k
    return keys[0]


def create_powerup_by_kind(
    kind: str,
    x: float,
    speed: float,
    ground_y: int = gs.GROUND_Y,
    world_static: bool = False,
) -> Item:
    cls = POWERUP_CLASS_MAP.get(kind, Shield)
    it = cls(x, speed, ground_y=ground_y)
    it.world_static = bool(world_static)
    return it
