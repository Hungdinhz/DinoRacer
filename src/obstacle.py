"""
Class Chướng ngại vật - Cactus (cây/đá/bụi dưới đất) và Bird (chim bay).
Chuẩn hóa Delta-Time, animation tách khỏi draw(), cache pixel-mask và hỗ trợ ground_y linh hoạt.
"""
from __future__ import annotations

import random
import pygame

import config.settings as gs
from src.assets_loader import get_surface_mask, load_image, play_sound

_BIRD_FRAME_SEC = 0.085  # giây mỗi frame vỗ cánh
_OBSTACLE_SPRITES = [
    "willows/1.png",
    "willows/2.png",
    "willows/3.png",
    "trees/1.png",
    "trees/2.png",
    "trees/3.png",
    "stones/1.png",
    "stones/2.png",
    "stones/3.png",
    "stones/4.png",
    "stones/5.png",
]

_obstacle_cache: dict = {}
_OBSTACLE_CACHE_MAX_SIZE = 64
_bird_cache: dict = {}


def clear_obstacle_cache() -> None:
    _obstacle_cache.clear()
    _bird_cache.clear()


def _get_obstacle_sprite(filename: str, w: int, h: int):
    key = (filename, w, h)
    if key not in _obstacle_cache:
        if len(_obstacle_cache) >= _OBSTACLE_CACHE_MAX_SIZE:
            _obstacle_cache.clear()
        _obstacle_cache[key] = load_image(filename, (w, h))
    return _obstacle_cache[key]


def _get_bird_frames(w: int, h: int) -> list[pygame.Surface]:
    key = (w, h)
    if key not in _bird_cache:
        frames = []
        for i in range(1, 8):
            img = load_image(f"bird/{i}.png", (w, h))
            if img is not None:
                frames.append(img)
        _bird_cache[key] = frames
    return _bird_cache[key]


class Obstacle:
    """Base class với __slots__ đầy đủ tối ưu bộ nhớ."""
    __slots__ = ("x", "y", "width", "height", "speed", "passed")

    def __init__(self, x: float, speed: float) -> None:
        self.x: float = float(x)
        self.y: float = 0.0
        self.width: int = 0
        self.height: int = 0
        self.speed: float = float(speed)
        self.passed: bool = False

    def update(self, dt: float = 1.0 / 60.0) -> None:
        step = max(0.0, min(dt, gs.MAX_DT)) * gs.REF_FPS
        self.x -= self.speed * step

    def draw(self, screen: pygame.Surface) -> None:
        raise NotImplementedError

    def get_rect(self) -> pygame.Rect:
        raise NotImplementedError

    def get_mask_info(self):
        return None, int(self.x), int(self.y)

    def is_off_screen(self) -> bool:
        return (self.x + self.width) < -10


class Cactus(Obstacle):
    """Chướng ngại vật dưới đất (cây, đá, bụi liễu)."""
    __slots__ = ("is_large", "image_path")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, scale_factor: float = 1.45) -> None:
        super().__init__(x, speed)
        self.is_large = random.choice([True, False])
        base_h = gs.CACTUS_HEIGHT_LARGE if self.is_large else gs.CACTUS_HEIGHT_SMALL
        self.width = int(gs.CACTUS_WIDTH * scale_factor)
        self.height = int(base_h * scale_factor)
        self.y = float(ground_y - self.height)
        self.image_path = random.choice(_OBSTACLE_SPRITES)

    def get_rect(self) -> pygame.Rect:
        rect = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        return rect.inflate(-10, -8)

    def get_mask_info(self):
        sprite = _get_obstacle_sprite(self.image_path, self.width, self.height)
        if sprite is not None:
            return get_surface_mask(sprite), int(self.x), int(self.y)
        return None, int(self.x), int(self.y)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = _get_obstacle_sprite(self.image_path, self.width, self.height)
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            pygame.draw.rect(screen, (0, 150, 50), self.get_rect(), border_radius=5)


class Bird(Obstacle):
    """Chim bay với animation đập cánh cập nhật đúng trong update(dt)."""
    __slots__ = ("anim_frame", "anim_timer", "_sound_played", "_silent")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, scale_factor: float = 1.75, silent: bool = False) -> None:
        super().__init__(x, speed)
        self.width = int(gs.BIRD_WIDTH * scale_factor)
        self.height = int(gs.BIRD_HEIGHT * scale_factor)
        # Độ cao bay hợp lý để có thể cúi tránh hoặc nhảy qua
        self.y = float(random.choice([ground_y - 145, ground_y - 105]))
        self.anim_frame = 0
        self.anim_timer = 0.0
        self._silent = silent
        self._sound_played = False

    def update(self, dt: float = 1.0 / 60.0) -> None:
        super().update(dt)
        dt = max(0.0, min(dt, gs.MAX_DT))
        frames = _get_bird_frames(self.width, self.height)
        if frames:
            self.anim_timer += dt
            while self.anim_timer >= _BIRD_FRAME_SEC:
                self.anim_timer -= _BIRD_FRAME_SEC
                self.anim_frame = (self.anim_frame + 1) % len(frames)

        # Chỉ phát tiếng chim 1 lần khi chim vừa bay vào màn hình
        if not self._silent and not self._sound_played and self.x <= gs.SCREEN_WIDTH:
            self._sound_played = True
            play_sound("bird", volume=0.25)

    def get_rect(self) -> pygame.Rect:
        collide_rect = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        return collide_rect.inflate(-56, -46)

    def get_mask_info(self):
        frames = _get_bird_frames(self.width, self.height)
        if frames and self.anim_frame < len(frames):
            return get_surface_mask(frames[self.anim_frame]), int(self.x), int(self.y)
        return None, int(self.x), int(self.y)

    def draw(self, screen: pygame.Surface) -> None:
        frames = _get_bird_frames(self.width, self.height)
        if frames and self.anim_frame < len(frames):
            screen.blit(frames[self.anim_frame], (int(self.x), int(self.y)))
        else:
            pygame.draw.ellipse(screen, gs.BIRD_COLOR, (int(self.x), int(self.y), self.width, self.height))


def create_obstacle(x: float, speed: float, ground_y: int = gs.GROUND_Y, silent: bool = False) -> Obstacle:
    if random.random() < 0.7:
        return Cactus(x, speed, ground_y=ground_y)
    return Bird(x, speed, ground_y=ground_y, silent=silent)
