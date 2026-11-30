"""
Items - Vật phẩm thưởng & power-up (Coin, Shield, SpeedItem, X2Item, SwordItem).
Chuẩn Delta-Time, kích thước cân đối với Dino, có hiệu ứng nhấp nhô mượt mà.
"""
from __future__ import annotations

import math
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
