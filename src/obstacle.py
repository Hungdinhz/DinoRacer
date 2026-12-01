"""
Class Chướng ngại vật - Hỗ trợ đa bản đồ (Data-Driven theo src/maps.py):
- Cactus (vật cản mặt đất theo chủ đề từng map)
- Bird (sinh vật/drone bay theo chủ đề từng map, đảm bảo cúi luôn chui lọt >= 14px)
- RollingObstacle (Bụi cỏ lăn Tumbleweed - Sa Mạc)
- HoverWispObstacle (Hồn lửa bay lượn sóng - Núi Lửa)
- SpecialGroundObstacle (Tinh thể băng cao - Băng Hà / Cổng Laser Xung - Thành Phố Neon)
"""
from __future__ import annotations

import math
import random
import pygame

import config.settings as gs
from src.assets_loader import get_surface_mask, load_image, play_sound
from src.maps import get_map_config
from src.utils import get_cached_font

_BIRD_FRAME_SEC = 0.085
_OBSTACLE_SPRITES = list(get_map_config("valley").ground_sprites)

_obstacle_cache: dict = {}
_OBSTACLE_CACHE_MAX_SIZE = 160
_aerial_cache: dict = {}
_rotated_cache: dict = {}


def clear_obstacle_cache() -> None:
    _obstacle_cache.clear()
    _aerial_cache.clear()
    _rotated_cache.clear()


def _enhance_visibility(sprite: pygame.Surface, rim_color: tuple[int, int, int], lift: int = 26) -> pygame.Surface:
    """
    Thêm viền sáng mảnh 2px quanh silhouette và nâng sáng nhẹ để vật cản cực dễ nhận diện
    trên mọi nền tối/rừng núi/núi lửa/neon (chỉ chạy 1 lần lúc cache, 0 chi phí mỗi frame).
    """
    w, h = sprite.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)

    mask = pygame.mask.from_surface(sprite)
    outline_surf = mask.to_surface(setcolor=(*rim_color, 210), unsetcolor=(0, 0, 0, 0))
    for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        out.blit(outline_surf, (ox, oy))

    bright = sprite.copy()
    if lift > 0:
        bright.fill((lift, lift, lift, 0), special_flags=pygame.BLEND_RGBA_ADD)
    out.blit(bright, (0, 0))
    return out


def _get_obstacle_sprite(
    filename: str,
    w: int,
    h: int,
    rim_color: tuple[int, int, int] = (255, 228, 155),
    lift: int = 30,
):
    key = (filename, w, h, rim_color)
    if key not in _obstacle_cache:
        if len(_obstacle_cache) >= _OBSTACLE_CACHE_MAX_SIZE:
            _obstacle_cache.clear()
        img = load_image(filename, (w, h))
        if img is not None:
            img = _enhance_visibility(img, rim_color=rim_color, lift=lift)
        _obstacle_cache[key] = img
    return _obstacle_cache[key]


def _get_rotated_frames(filename: str, w: int, h: int, rim_color: tuple[int, int, int], steps: int = 12) -> list[pygame.Surface]:
    """Tạo sẵn 12 góc xoay cho Tumbleweed (chỉ tính 1 lần lúc cache, 0 chi phí xoay mỗi frame)."""
    key = (filename, w, h, rim_color, steps)
    if key not in _rotated_cache:
        base = _get_obstacle_sprite(filename, w, h, rim_color=rim_color, lift=22)
        frames = []
        if base is not None:
            for i in range(steps):
                angle = (360.0 / steps) * i
                rot = pygame.transform.rotate(base, angle)
                canvas = pygame.Surface((w, h), pygame.SRCALPHA)
                canvas.blit(rot, rot.get_rect(center=(w // 2, h // 2)))
                frames.append(canvas)
        _rotated_cache[key] = frames
    return _rotated_cache[key]


def _get_aerial_frames(map_id: str, w: int, h: int) -> list[pygame.Surface]:
    key = (map_id, w, h)
    if key not in _aerial_cache:
        cfg = get_map_config(map_id)
        frames = []
        for path in cfg.aerial_frames:
            img = load_image(path, (w, h))
            if img is not None:
                img = _enhance_visibility(img, rim_color=cfg.aerial_rim_color, lift=24)
                frames.append(img)
        if not frames and map_id != "valley":
            return _get_aerial_frames("valley", w, h)
        _aerial_cache[key] = frames
    return _aerial_cache[key]


def _get_bird_frames(w: int, h: int) -> list[pygame.Surface]:
    return _get_aerial_frames("valley", w, h)


class Obstacle:
    """Base class với __slots__ đầy đủ tối ưu bộ nhớ và thuộc tính ngữ nghĩa cho AI."""
    __slots__ = ("x", "y", "width", "height", "speed", "speed_mult", "passed", "ground_y", "map_id", "role")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, map_id: str = "valley") -> None:
        self.x: float = float(x)
        self.y: float = 0.0
        self.width: int = 0
        self.height: int = 0
        self.speed: float = float(speed)
        self.speed_mult: float = 1.0
        self.passed: bool = False
        self.ground_y: int = ground_y
        self.map_id: str = map_id
        self.role: str = "ground"  # "ground" | "aerial"

    def update(self, dt: float = 1.0 / 60.0) -> None:
        step = max(0.0, min(dt, gs.MAX_DT)) * gs.REF_FPS
        self.x -= (self.speed * self.speed_mult) * step

    def draw(self, screen: pygame.Surface) -> None:
        raise NotImplementedError

    def get_rect(self) -> pygame.Rect:
        raise NotImplementedError

    def get_mask_info(self):
        return None, int(self.x), int(self.y)

    def is_off_screen(self) -> bool:
        return (self.x + self.width) < -10


class Cactus(Obstacle):
    """Chướng ngại vật dưới đất theo chủ đề từng bản đồ (có viền sáng + bóng mặt đất)."""
    __slots__ = ("is_large", "image_path", "rim_color")

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        scale_factor: float = 1.45,
        rng=None,
        map_id: str = "valley",
        is_large: bool | None = None,
        image_path: str | None = None,
    ) -> None:
        super().__init__(x, speed, ground_y=ground_y, map_id=map_id)
        r = rng if rng is not None else random
        cfg = get_map_config(map_id)
        self.role = "ground"
        self.rim_color = cfg.obstacle_rim_color
        self.is_large = r.choice([True, False]) if is_large is None else bool(is_large)
        base_h = gs.CACTUS_HEIGHT_LARGE if self.is_large else gs.CACTUS_HEIGHT_SMALL
        self.width = int(gs.CACTUS_WIDTH * scale_factor)
        self.height = int(base_h * scale_factor)
        self.y = float(ground_y - self.height)
        sprites = cfg.ground_sprites or _OBSTACLE_SPRITES
        self.image_path = image_path if image_path else r.choice(sprites)

    def get_rect(self) -> pygame.Rect:
        rect = pygame.Rect(int(self.x), int(self.y), self.width, self.height)
        return rect.inflate(-10, -8)

    def get_mask_info(self):
        sprite = _get_obstacle_sprite(self.image_path, self.width, self.height, rim_color=self.rim_color)
        if sprite is not None:
            return get_surface_mask(sprite), int(self.x), int(self.y)
        return None, int(self.x), int(self.y)

    def draw(self, screen: pygame.Surface) -> None:
        shadow_rect = pygame.Rect(int(self.x + 6), int(self.ground_y - 10), max(16, self.width - 12), 12)
        pygame.draw.ellipse(screen, (20, 18, 28), shadow_rect)

        sprite = _get_obstacle_sprite(self.image_path, self.width, self.height, rim_color=self.rim_color)
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            pygame.draw.rect(screen, (255, 195, 70), self.get_rect(), border_radius=5)


class RollingObstacle(Cactus):
    """Biến thể Sa Mạc: Bụi Cỏ Lăn (Tumbleweed) xoay tròn & lăn nhanh hơn nền +12%."""
    __slots__ = ("_spin_phase",)

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, map_id: str = "desert") -> None:
        cfg = get_map_config(map_id)
        super().__init__(
            x,
            speed,
            ground_y=ground_y,
            scale_factor=1.0,
            map_id=map_id,
            is_large=False,
            image_path=cfg.special_sprite or "maps/desert/special.png",
        )
        self.width = 58
        self.height = 58
        self.y = float(ground_y - self.height)
        self.speed_mult = 1.12
        self._spin_phase = 0.0

    def update(self, dt: float = 1.0 / 60.0) -> None:
        super().update(dt)
        self._spin_phase = (self._spin_phase + max(0.0, min(dt, gs.MAX_DT)) * 12.0) % 12.0

    def get_mask_info(self):
        frames = _get_rotated_frames(self.image_path, self.width, self.height, self.rim_color)
        if frames:
            frame = frames[int(self._spin_phase) % len(frames)]
            return get_surface_mask(frame), int(self.x), int(self.y)
        return super().get_mask_info()

    def draw(self, screen: pygame.Surface) -> None:
        shadow_rect = pygame.Rect(int(self.x + 8), int(self.ground_y - 9), max(16, self.width - 16), 10)
        pygame.draw.ellipse(screen, (42, 28, 16), shadow_rect)
        frames = _get_rotated_frames(self.image_path, self.width, self.height, self.rim_color)
        if frames:
            screen.blit(frames[int(self._spin_phase) % len(frames)], (int(self.x), int(self.y)))
        else:
            super().draw(screen)


class SpecialGroundObstacle(Cactus):
    """Biến thể mặt đất đặc trưng: Tinh thể băng mảnh cao (Glacier) & Cổng Laser Xung (Cyber)."""
    __slots__ = ("variant", "_pulse_phase")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, map_id: str = "glacier", variant: str = "crystal") -> None:
        cfg = get_map_config(map_id)
        super().__init__(
            x,
            speed,
            ground_y=ground_y,
            scale_factor=1.0,
            map_id=map_id,
            is_large=True,
            image_path=cfg.special_sprite or cfg.ground_sprites[0],
        )
        self.variant = variant
        self._pulse_phase = 0.0
        if variant == "crystal":
            self.width = 56
            self.height = 104
        else:  # laser_gate
            self.width = 62
            self.height = 100
        self.y = float(ground_y - self.height)

    def update(self, dt: float = 1.0 / 60.0) -> None:
        super().update(dt)
        self._pulse_phase += max(0.0, min(dt, gs.MAX_DT)) * 8.0

    def draw(self, screen: pygame.Surface) -> None:
        super().draw(screen)
        if self.variant == "laser_gate":
            glow_alpha_on = math.sin(self._pulse_phase) > 0.0
            col = (255, 80, 215) if glow_alpha_on else (80, 245, 255)
            pygame.draw.rect(
                screen,
                col,
                (int(self.x + 14), int(self.y + 12), self.width - 28, self.height - 22),
                2,
                border_radius=4,
            )


class Bird(Obstacle):
    """
    Vật cản bay theo chủ đề Map (Chim / Kền Kền / Dơi Dung Nham / Cú Tuyết / Cyber Drone):
    - Mức thấp (ground_y - 106): bụng vật cản dừng ở ground_y - 60 -> chạm Dino đứng,
      nhưng ĐẢM BẢO chui lọt 100% khi Dino cúi (hở an toàn >= 14px!).
    - Mức cao (ground_y - 140): chạm Dino nếu nhảy sớm, an toàn khi chạy/cúi.
    """
    __slots__ = ("anim_frame", "anim_timer", "_sound_played", "_silent")

    def __init__(
        self,
        x: float,
        speed: float,
        ground_y: int = gs.GROUND_Y,
        scale_factor: float = 1.75,
        silent: bool = False,
        rng=None,
        map_id: str = "valley",
    ) -> None:
        super().__init__(x, speed, ground_y=ground_y, map_id=map_id)
        r = rng if rng is not None else random
        self.role = "aerial"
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
        frames = _get_aerial_frames(self.map_id, self.width, self.height)
        if frames:
            self.anim_timer += dt
            while self.anim_timer >= _BIRD_FRAME_SEC:
                self.anim_timer -= _BIRD_FRAME_SEC
                self.anim_frame = (self.anim_frame + 1) % len(frames)

        if not self._silent and not self._sound_played and self.x <= gs.SCREEN_WIDTH:
            self._sound_played = True
            play_sound("bird", volume=0.25)

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x + 22), int(self.y + 8), max(20, self.width - 44), max(16, int(self.height * 0.48)))

    def get_mask_info(self):
        frames = _get_aerial_frames(self.map_id, self.width, self.height)
        if frames and self.anim_frame < len(frames):
            return get_surface_mask(frames[self.anim_frame]), int(self.x), int(self.y)
        return None, int(self.x), int(self.y)

    def draw(self, screen: pygame.Surface) -> None:
        if -self.width < self.x < gs.SCREEN_WIDTH:
            shadow_rect = pygame.Rect(int(self.x + 24), int(self.ground_y - 9), max(24, self.width - 48), 9)
            pygame.draw.ellipse(screen, (28, 24, 38), shadow_rect)

        screen_w = screen.get_width()
        if screen_w - 30 <= self.x <= screen_w + 220:
            wy = max(24, min(screen.get_height() - 32, int(self.y + self.height * 0.35)))
            pygame.draw.circle(screen, (235, 70, 55), (screen_w - 28, wy), 16)
            pygame.draw.circle(screen, (255, 230, 120), (screen_w - 28, wy), 16, 2)
            ex = get_cached_font("vn", 20, bold=True).render("!", True, (255, 255, 255))
            screen.blit(ex, ex.get_rect(center=(screen_w - 28, wy)))

        frames = _get_aerial_frames(self.map_id, self.width, self.height)
        if frames and self.anim_frame < len(frames):
            screen.blit(frames[self.anim_frame], (int(self.x), int(self.y)))
        else:
            pygame.draw.ellipse(screen, gs.BIRD_COLOR, (int(self.x), int(self.y), self.width, self.height))


class HoverWispObstacle(Bird):
    """Biến thể Núi Lửa: Hồn Lửa Bay (Lava Wisp) lượn sóng hình sin nhẹ (an toàn tuyệt đối khi cúi)."""
    __slots__ = ("_base_y", "_hover_phase", "_sprite_path", "_rim_color")

    def __init__(self, x: float, speed: float, ground_y: int = gs.GROUND_Y, silent: bool = False, rng=None, map_id: str = "volcano") -> None:
        super().__init__(x, speed, ground_y=ground_y, silent=silent, rng=rng, map_id=map_id)
        cfg = get_map_config(map_id)
        # Giữ đáy luôn cao hơn ground_y - 60 kể cả ở điểm thấp nhất của sóng sin (±4px)
        self._base_y = min(self.y, float(ground_y - 110))
        self.y = self._base_y
        self._hover_phase = (x * 0.03) % (2.0 * math.pi)
        self._sprite_path = cfg.special_sprite or "maps/volcano/special.png"
        self._rim_color = cfg.aerial_rim_color

    def update(self, dt: float = 1.0 / 60.0) -> None:
        super().update(dt)
        self._hover_phase += max(0.0, min(dt, gs.MAX_DT)) * 5.2
        self.y = self._base_y + math.sin(self._hover_phase) * 4.0

    def get_mask_info(self):
        sprite = _get_obstacle_sprite(self._sprite_path, self.width, self.height, rim_color=self._rim_color, lift=20)
        if sprite is not None:
            return get_surface_mask(sprite), int(self.x), int(self.y)
        return None, int(self.x), int(self.y)

    def draw(self, screen: pygame.Surface) -> None:
        if -self.width < self.x < gs.SCREEN_WIDTH:
            shadow_rect = pygame.Rect(int(self.x + 24), int(self.ground_y - 9), max(24, self.width - 48), 9)
            pygame.draw.ellipse(screen, (45, 20, 18), shadow_rect)

        screen_w = screen.get_width()
        if screen_w - 30 <= self.x <= screen_w + 220:
            wy = max(24, min(screen.get_height() - 32, int(self.y + self.height * 0.35)))
            pygame.draw.circle(screen, (255, 95, 35), (screen_w - 28, wy), 16)
            pygame.draw.circle(screen, (255, 230, 120), (screen_w - 28, wy), 16, 2)
            ex = get_cached_font("vn", 20, bold=True).render("!", True, (255, 255, 255))
            screen.blit(ex, ex.get_rect(center=(screen_w - 28, wy)))

        sprite = _get_obstacle_sprite(self._sprite_path, self.width, self.height, rim_color=self._rim_color, lift=20)
        if sprite is not None:
            screen.blit(sprite, (int(self.x), int(self.y)))
        else:
            pygame.draw.circle(screen, (255, 110, 35), (int(self.x + self.width // 2), int(self.y + self.height // 2)), 24)


def create_obstacle(
    x: float,
    speed: float,
    ground_y: int = gs.GROUND_Y,
    silent: bool = False,
    rng=None,
    map_id: str = "valley",
) -> Obstacle:
    r = rng if rng is not None else random
    cfg = get_map_config(map_id)
    roll = r.random()

    if cfg.special_kind != "none" and roll < 0.14:
        if cfg.special_kind == "tumbleweed":
            return RollingObstacle(x, speed, ground_y=ground_y, map_id=map_id)
        if cfg.special_kind == "wisp":
            return HoverWispObstacle(x, speed, ground_y=ground_y, silent=silent, rng=r, map_id=map_id)
        return SpecialGroundObstacle(x, speed, ground_y=ground_y, map_id=map_id, variant=cfg.special_kind)

    if roll < 0.70:
        return Cactus(x, speed, ground_y=ground_y, rng=r, map_id=map_id)
    return Bird(x, speed, ground_y=ground_y, silent=silent, rng=r, map_id=map_id)


def compute_safe_obstacle_gap(game_speed: float, prev_was_bird: bool = False) -> tuple[float, float]:
    """
    Tính khoảng cách (min_gap, max_gap) giữa 2 chướng ngại vật dựa trên vật lý thực tế của cú nhảy:
    - Thời gian bay 1 cú nhảy chuẩn ~38 frame + ~14 frame hạ cánh & phản xạ = 52 frame.
    - Quãng đường di chuyển tối thiểu cần thiết: 52 * game_speed + 75px (bề rộng vật cản).
    - Nếu vật cản trước là vật cản bay (rộng 122px), cộng thêm 70px để người chơi đứng dậy/nhảy kịp.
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
