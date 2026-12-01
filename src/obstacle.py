"""
Class Chướng ngại vật - Cactus (cây/đá/bụi dưới đất) và Bird (chim bay).
- Độ cao chim được đo chuẩn theo pixel-mask: cúi luôn chui lọt an toàn (>= 12px khoảng hở).
- Tăng độ nổi bật vượt trội trên nền tối: viền sáng 2px (silhouette rim), nâng sáng nhẹ,
  bóng tiếp xúc mặt đất và cảnh báo '!' bên mép phải khi chim sắp bay vào.
"""
from __future__ import annotations

import random
import pygame

import config.settings as gs
from src.assets_loader import get_surface_mask, load_image, play_sound
from src.utils import get_cached_font

_BIRD_FRAME_SEC = 0.085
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


def _enhance_visibility(sprite: pygame.Surface, rim_color: tuple[int, int, int], lift: int = 26) -> pygame.Surface:
    """
    Thêm viền sáng mảnh 2px quanh silhouette và nâng sáng nhẹ để vật cản cực dễ nhận diện
    trên mọi nền tối/rừng núi (chỉ chạy 1 lần lúc cache, 0 chi phí mỗi frame).
    """
    w, h = sprite.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)

    # Tạo silhouette mask màu sáng
    mask = pygame.mask.from_surface(sprite)
    outline_surf = mask.to_surface(setcolor=(*rim_color, 210), unsetcolor=(0, 0, 0, 0))
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        out.blit(outline_surf, (ox, oy))

    # Nâng sáng nhẹ bề mặt vật cản để tách hẳn khỏi hậu cảnh tối
    bright = sprite.copy()
    if lift > 0:
        bright.fill((lift, lift, lift, 0), special_flags=pygame.BLEND_RGBA_ADD)
    out.blit(bright, (0, 0))
    return out


def _get_obstacle_sprite(filename: str, w: int, h: int):
    key = (filename, w, h)
    if key not in _obstacle_cache:
        if len(_obstacle_cache) >= _OBSTACLE_CACHE_MAX_SIZE:
            _obstacle_cache.clear()
        img = load_image(filename, (w, h))
        if img is not None:
            img = _enhance_visibility(img, rim_color=(255, 228, 155), lift=34)
        _obstacle_cache[key] = img
    return _obstacle_cache[key]


def _get_bird_frames(w: int, h: int) -> list[pygame.Surface]:
    key = (w, h)
    if key not in _bird_cache:
        frames = []
        for i in range(1, 8):
            img = load_image(f"bird/{i}.png", (w, h))
            if img is not None:
                img = _enhance_visibility(img, rim_color=(255, 215, 95), lift=28)
                frames.append(img)
        _bird_cache[key] = frames
    return _bird_cache[key]


class Obstacle:
    """Base class với __slots__ đầy đủ tối ưu bộ nhớ."""
    __slots__ = ("x", "y", "width", "height", "speed", "passed", "ground_y")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y) -> None:
        self.x: float = float(x)
        self.y: float = 0.0
        self.width: int = 0
        self.height: int = 0
        self.speed: float = float(speed)
        self.passed: bool = False
        self.ground_y: int = ground_y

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
    """Chướng ngại vật dưới đất (cây, đá, bụi liễu) có viền sáng + bóng mặt đất."""
    __slots__ = ("is_large", "image_path")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, scale_factor: float = 1.45, rng=None) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        r = rng if rng is not None else random
        self.is_large = r.choice([True, False])
        base_h = gs.CACTUS_HEIGHT_LARGE if self.is_large else gs.CACTUS_HEIGHT_SMALL
        self.width = int(gs.CACTUS_WIDTH * scale_factor)
        self.height = int(base_h * scale_factor)
        self.y = float(ground_y - self.height)
        self.image_path = r.choice(_OBSTACLE_SPRITES)

    def get_rect(self) -> pygame.Rect:
        rect = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        return rect.inflate(-10, -8)

    def get_mask_info(self):
        sprite = _get_obstacle_sprite(self.image_path, self.width, self.height)
        if sprite is not None:
            return get_surface_mask(sprite), int(self.x), int(self.y)
        return None, int(self.x), int(self.y)

    def draw(self, screen: pygame.Surface) -> None:
        # Bóng tiếp xúc mặt đất giúp phân biệt vật cản ngay lập tức
        shadow_rect = pygame.Rect(int(self.x + 6), int(self.ground_y - 10), max(16, self.width - 12), 12)
        pygame.draw.ellipse(screen, (20, 18, 28), shadow_rect)

        sprite = _get_obstacle_sprite(self.image_path, self.width, self.height)
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            pygame.draw.rect(screen, (255, 195, 70), self.get_rect(), border_radius=5)


class Bird(Obstacle):
    """
    Chim bay với độ cao đã căn chuẩn theo pixel-mask:
    - Mức thấp (ground_y - 106): bụng chim dừng ở ground_y - 60 -> chạm Dino đứng (đỉnh ground_y - 67),
      nhưng ĐẢM BẢO chui lọt khi Dino cúi (đỉnh ground_y - 44 -> hở an toàn 16px!).
    - Mức cao (ground_y - 140): chạm Dino nếu nhảy sớm, an toàn khi chạy/cúi.
    """
    __slots__ = ("anim_frame", "anim_timer", "_sound_played", "_silent")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, scale_factor: float = 1.75, silent: bool = False, rng=None) -> None:
        super().__init__(x, speed, ground_y=ground_y)
        r = rng if rng is not None else random
        self.width = int(gs.BIRD_WIDTH * scale_factor)
        self.height = int(gs.BIRD_HEIGHT * scale_factor)
        self.y = float(r.choice([ground_y - 140, ground_y - 106]))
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

        if not self._silent and not self._sound_played and self.x <= gs.SCREEN_WIDTH:
            self._sound_played = True
            play_sound("bird", volume=0.25)

    def get_rect(self) -> pygame.Rect:
        # Khớp với vùng pixel thật của chim (opaque y: 7..46 trên khung 122x78)
        return pygame.Rect(int(self.x + 22), int(self.y + 8), max(20, self.width - 44), max(16, int(self.height * 0.48)))

    def get_mask_info(self):
        frames = _get_bird_frames(self.width, self.height)
        if frames and self.anim_frame < len(frames):
            return get_surface_mask(frames[self.anim_frame]), int(self.x), int(self.y)
        return None, int(self.x), int(self.y)

    def draw(self, screen: pygame.Surface) -> None:
        # Bóng mờ dưới đất báo vị trí ngang của chim
        if -self.width < self.x < gs.SCREEN_WIDTH:
            shadow_rect = pygame.Rect(int(self.x + 24), int(self.ground_y - 9), max(24, self.width - 48), 9)
            pygame.draw.ellipse(screen, (28, 24, 38), shadow_rect)

        # Cảnh báo '!' bên mép phải màn hình khi chim sắp bay tới
        screen_w = screen.get_width()
        if screen_w - 30 <= self.x <= screen_w + 220:
            wy = max(24, min(screen.get_height() - 32, int(self.y + self.height * 0.35)))
            pygame.draw.circle(screen, (235, 70, 55), (screen_w - 28, wy), 16)
            pygame.draw.circle(screen, (255, 230, 120), (screen_w - 28, wy), 16, 2)
            ex = get_cached_font("vn", 20, bold=True).render("!", True, (255, 255, 255))
            screen.blit(ex, ex.get_rect(center=(screen_w - 28, wy)))

        frames = _get_bird_frames(self.width, self.height)
        if frames and self.anim_frame < len(frames):
            screen.blit(frames[self.anim_frame], (int(self.x), int(self.y)))
        else:
            pygame.draw.ellipse(screen, gs.BIRD_COLOR, (int(self.x), int(self.y), self.width, self.height))


def create_obstacle(x: float, speed: float, ground_y: int = gs.GROUND_Y, silent: bool = False, rng=None) -> Obstacle:
    r = rng if rng is not None else random
    if r.random() < 0.7:
        return Cactus(x, speed, ground_y=ground_y, rng=r)
    return Bird(x, speed, ground_y=ground_y, silent=silent, rng=r)


def compute_safe_obstacle_gap(game_speed: float, prev_was_bird: bool = False) -> tuple[float, float]:
    """
    Tính khoảng cách (min_gap, max_gap) giữa 2 chướng ngại vật dựa trên vật lý thực tế của cú nhảy:
    - Thời gian bay 1 cú nhảy chuẩn ~38 frame + ~14 frame hạ cánh & phản xạ = 52 frame.
    - Quãng đường di chuyển tối thiểu cần thiết: 52 * game_speed + 75px (bề rộng vật cản).
    - Nếu vật cản trước là Chim (rộng 122px), cộng thêm 70px để người chơi đứng dậy/nhảy kịp.
    """
    min_gap = max(float(gs.MIN_OBSTACLE_SPAWN_DISTANCE + 30), 52.0 * float(game_speed) + 75.0)
    if prev_was_bird:
        min_gap += 70.0
    max_gap = min_gap + max(240.0, 20.0 * float(game_speed))
    return min_gap, max_gap


def item_rect_conflicts_with_obstacles(
    rect: pygame.Rect,
    obstacles: list[Obstacle],
    pad_x: int = 75,
    pad_y: int = 28,
) -> bool:
    """
    True nếu vật phẩm/xu nằm trong vùng an toàn theo phương ngang của bất kỳ cây/đá/chim nào.
    Kiểm tra theo trục X toàn dải để tuyệt đối không sinh xu dính cây hoặc xu vòng cung đụng chim.
    """
    left = rect.left - pad_x
    right = rect.right + pad_x
    for obs in obstacles:
        obs_left = obs.x
        obs_right = obs.x + obs.width
        if right > obs_left and left < obs_right:
            return True
    return False


def obstacle_conflicts_with_items(
    obs_x: float,
    obs_y: float,
    obs_w: int,
    obs_h: int,
    items: list,
    pad_x: int = 75,
    pad_y: int = 30,
) -> bool:
    """True nếu chướng ngại vật sắp sinh sẽ rơi vào vùng ngang của bất kỳ chuỗi xu/item nào."""
    obs_left = obs_x - pad_x
    obs_right = obs_x + obs_w + pad_x
    for it in items:
        r = it.get_rect()
        if obs_right > r.left and obs_left < r.right:
            return True
    return False
