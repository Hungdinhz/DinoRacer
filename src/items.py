"""
Items - Vật phẩm thưởng & power-up:
Coin, Shield, SpeedItem, X2Item, SwordItem, MagnetItem, SlowMoItem, DoubleJumpItem, MysteryChestItem.
Chuẩn Delta-Time, kích thước cân đối với nhân vật, có hiệu ứng nhấp nhô mượt mà & bảng xác suất trọng số.
"""
from __future__ import annotations

import math
import random
import pygame

import config.settings as gs
from src.assets_loader import get_cached_font_item, get_item_sprite, get_sheet


class Item:
    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        self.x: float = float(x)
        self.y: float = 0.0
        self.base_y: float = 0.0
        self.ground_y: int = ground_y
        self.speed: float = float(speed)
        self.width: int = 0
        self.height: int = 0
        self.bonus_points: int = 0
        self.is_collected: bool = False
        self._bob_phase: float = (x * 0.02) % (2.0 * math.pi)

    def update(self, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self.x -= self.speed * (dt * gs.REF_FPS)
        self._bob_phase += dt * 4.5
        self.y = self.base_y + math.sin(self._bob_phase) * 4.0

    def draw(self, screen: pygame.Surface) -> None:
        raise NotImplementedError

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    def is_off_screen(self) -> bool:
        return (self.x + self.width) < -10


class Coin(Item):
    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, y_offset: float = 0.0) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.COIN_WIDTH
        self.height = gs.COIN_HEIGHT
        self.base_y = float(ground_y - self.height - 22 - y_offset)
        self.y = self.base_y
        self.bonus_points = 2
        self._font = get_cached_font_item("vn", 20, bold=True)
        self.current_frame = 0.0
        self.animation_fps = 10.0
        self.frames = get_sheet("items/Coin.png", 4, self.width, self.height)

    def update(self, dt: float = 1.0 / 60.0) -> None:
        super().update(dt)
        if self.frames:
            dt = max(0.0, min(dt, gs.MAX_DT))
            self.current_frame = (self.current_frame + dt * self.animation_fps) % len(self.frames)

    def draw(self, screen: pygame.Surface) -> None:
        if self.frames:
            screen.blit(self.frames[int(self.current_frame)], (int(self.x), int(self.y)))
        else:
            center = (int(self.x + self.width // 2), int(self.y + self.height // 2))
            pygame.draw.circle(screen, (255, 215, 0), center, self.width // 2)
            text = self._font.render("$", True, (150, 95, 10))
            screen.blit(text, text.get_rect(center=center))


class Shield(Item):
    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.ITEM_WIDTH
        self.height = gs.ITEM_HEIGHT
        self.base_y = float(ground_y - self.height - 14)
        self.y = self.base_y
        self.bonus_points = 5
        self._font = get_cached_font_item("vn", 20, bold=True)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = get_item_sprite("shield")
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            center = (int(self.x + self.width // 2), int(self.y + self.height // 2))
            pygame.draw.circle(screen, (0, 191, 255), center, self.width // 2)
            text = self._font.render("S", True, (25, 25, 112))
            screen.blit(text, text.get_rect(center=center))


class SpeedItem(Item):
    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.ITSPEED_WIDTH
        self.height = gs.ITSPEED_HEIGHT
        self.base_y = float(ground_y - self.height - 12)
        self.y = self.base_y
        self.bonus_points = 5
        self._font = get_cached_font_item("vn", 20, bold=True)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = get_item_sprite("speed")
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            center = (int(self.x + self.width // 2), int(self.y + self.height // 2))
            pygame.draw.circle(screen, (255, 85, 30), center, self.width // 2)
            text = self._font.render("F", True, (255, 255, 255))
            screen.blit(text, text.get_rect(center=center))


class X2Item(Item):
    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.X2COIN_WIDTH
        self.height = gs.X2COIN_HEIGHT
        self.base_y = float(ground_y - self.height - 12)
        self.y = self.base_y
        self.bonus_points = 5
        self._font = get_cached_font_item("vn", 20, bold=True)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = get_item_sprite("x2")
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            center = (int(self.x + self.width // 2), int(self.y + self.height // 2))
            pygame.draw.circle(screen, (150, 70, 235), center, self.width // 2)
            text = self._font.render("x2", True, (255, 255, 255))
            screen.blit(text, text.get_rect(center=center))


class SwordItem(Item):
    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.SWORD_ITEM_WIDTH
        self.height = gs.SWORD_ITEM_HEIGHT
        self.base_y = float(ground_y - self.height - 12)
        self.y = self.base_y
        self.bonus_points = 5
        self._font = get_cached_font_item("vn", 20, bold=True)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = get_item_sprite("sword")
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            center = (int(self.x + self.width // 2), int(self.y + self.height // 2))
            pygame.draw.circle(screen, (215, 225, 240), center, self.width // 2)
            text = self._font.render("K", True, (40, 50, 70))
            screen.blit(text, text.get_rect(center=center))


class MagnetItem(Item):
    """Nam Châm Xu: hút toàn bộ xu xung quanh về phía nhân vật trong 8 giây."""

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.MAGNET_ITEM_WIDTH
        self.height = gs.MAGNET_ITEM_HEIGHT
        self.base_y = float(ground_y - self.height - 14)
        self.y = self.base_y
        self.bonus_points = 5
        self._font = get_cached_font_item("vn", 20, bold=True)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = get_item_sprite("magnet")
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            center = (int(self.x + self.width // 2), int(self.y + self.height // 2))
            pygame.draw.circle(screen, (235, 65, 75), center, self.width // 2)
            text = self._font.render("M", True, (255, 235, 110))
            screen.blit(text, text.get_rect(center=center))


class SlowMoItem(Item):
    """Đồng Hồ Thời Gian: làm chậm thế giới 25% trong 5 giây để né mượt ở tốc độ cao."""

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.SLOWMO_ITEM_WIDTH
        self.height = gs.SLOWMO_ITEM_HEIGHT
        self.base_y = float(ground_y - self.height - 14)
        self.y = self.base_y
        self.bonus_points = 5
        self._font = get_cached_font_item("vn", 20, bold=True)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = get_item_sprite("slowmo")
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            center = (int(self.x + self.width // 2), int(self.y + self.height // 2))
            pygame.draw.circle(screen, (75, 210, 255), center, self.width // 2)
            text = self._font.render("T", True, (18, 30, 62))
            screen.blit(text, text.get_rect(center=center))


class DoubleJumpItem(Item):
    """Lông Vũ Nhảy Kép: cho phép nhảy thêm 1 lần giữa không trung trong 12 giây."""

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.DOUBLE_JUMP_ITEM_WIDTH
        self.height = gs.DOUBLE_JUMP_ITEM_HEIGHT
        self.base_y = float(ground_y - self.height - 16)
        self.y = self.base_y
        self.bonus_points = 5
        self._font = get_cached_font_item("vn", 18, bold=True)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = get_item_sprite("double_jump")
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            center = (int(self.x + self.width // 2), int(self.y + self.height // 2))
            pygame.draw.circle(screen, (115, 235, 255), center, self.width // 2)
            text = self._font.render("2J", True, (20, 48, 86))
            screen.blit(text, text.get_rect(center=center))


class MysteryChestItem(Item):
    """Rương Kho Báu Bí Ẩn (hiếm): trao ngẫu nhiên +15 Xu, +2 Kiếm hoặc Combo Khiên + Nam Châm."""

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        self.width = gs.CHEST_ITEM_WIDTH
        self.height = gs.CHEST_ITEM_HEIGHT
        self.base_y = float(ground_y - self.height - 12)
        self.y = self.base_y
        self.bonus_points = 10
        self._font = get_cached_font_item("vn", 22, bold=True)
        self.frames = get_sheet("items/Chest.png", 4, self.width, self.height)
        self.current_frame = 0.0

    def update(self, dt: float = 1.0 / 60.0) -> None:
        super().update(dt)
        if self.frames:
            self.current_frame = (self.current_frame + max(0.0, min(dt, gs.MAX_DT)) * 4.5) % len(self.frames)

    def draw(self, screen: pygame.Surface) -> None:
        cx = int(self.x + self.width * 0.5)
        cy = int(self.y + self.height * 0.5)
        pulse = int(math.sin(self._bob_phase * 1.4) * 3)
        pygame.draw.circle(screen, (255, 215, 75), (cx, cy), self.width // 2 + 5 + pulse, 2)
        if self.frames:
            screen.blit(self.frames[int(self.current_frame)], (int(self.x), int(self.y)))
        else:
            sprite = get_item_sprite("chest")
            if sprite is not None:
                screen.blit(sprite, (int(self.x), int(self.y)))
            else:
                pygame.draw.rect(screen, (210, 145, 40), self.get_rect(), border_radius=8)
                text = self._font.render("?", True, (255, 245, 190))
                screen.blit(text, text.get_rect(center=(cx, cy)))


POWERUP_CLASS_MAP = {
    "shield": Shield,
    "speed": SpeedItem,
    "x2": X2Item,
    "sword": SwordItem,
    "magnet": MagnetItem,
    "slowmo": SlowMoItem,
    "double_jump": DoubleJumpItem,
    "chest": MysteryChestItem,
}


def choose_weighted_powerup(rng=None) -> str:
    """Chọn loại power-up theo bảng trọng số cân bằng POWERUP_WEIGHTS."""
    r = rng if rng is not None else random
    keys = list(gs.POWERUP_WEIGHTS.keys())
    weights = [gs.POWERUP_WEIGHTS[k] for k in keys]
    total = sum(weights)
    pick = r.uniform(0.0, float(total))
    upto = 0.0
    for k, w in zip(keys, weights):
        upto += w
        if pick <= upto:
            return k
    return keys[0]


def create_powerup_by_kind(kind: str, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> Item:
    cls = POWERUP_CLASS_MAP.get(kind, Shield)
    return cls(x, speed, ground_y=ground_y)
