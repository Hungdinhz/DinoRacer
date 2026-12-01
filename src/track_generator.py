"""
SharedTrack - Bộ sinh kịch bản đường đua xác định theo quãng đường (world_x).
Đảm bảo chế độ 2 làn "GIỐNG NHAU (CÔNG BẰNG)" luôn sinh ra 100% cùng chuỗi
cây, đá, chim, chuỗi xu và power-up từ đầu đến cuối trận — không bao giờ bị lệch seed
dù 1 bên ăn Giày tăng tốc, chém kiếm hay có điểm cao hơn.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

import config.settings as gs
from src.items import Coin, Shield, SpeedItem, SwordItem, X2Item
from src.obstacle import Bird, Cactus, compute_safe_obstacle_gap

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


@dataclass(frozen=True)
class ObstacleBlueprint:
    world_x: float
    kind: str               # "cactus" | "bird"
    is_large: bool = False
    sprite: str = "trees/1.png"
    bird_y_offset: int = 106  # khoảng cách từ ground_y lên đỉnh chim


@dataclass(frozen=True)
class ItemBlueprint:
    world_x: float
    kind: str               # "coin_chain" | "shield" | "speed" | "x2" | "sword"
    count: int = 1
    arc_mode: bool = False


class SharedTrack:
    """
    Sinh vô hạn danh sách chướng ngại vật & vật phẩm theo trục world_x từ 1 seed duy nhất.
    Cả 2 LaneGame cùng trỏ vào chung 1 instance SharedTrack (hoặc dùng cùng 1 seed)
    sẽ thấy chính xác 100% cùng bản đồ tại mọi mốc quãng đường!
    """

    def __init__(self, seed: Optional[int] = None, difficulty_mult: float = 1.0) -> None:
        self.seed = seed if seed is not None else random.randint(1, 2**31 - 1)
        self.difficulty_mult = float(difficulty_mult)
        self._rng = random.Random(self.seed)

        self.obstacles: list[ObstacleBlueprint] = []
        self.items: list[ItemBlueprint] = []

        # Con trỏ sinh tiến dần theo world_x
        self._next_obs_x: float = float(gs.SCREEN_WIDTH + 480)
        self._obs_count: int = 0
        self._prev_was_bird: bool = False
        self._next_coin_x: float = float(gs.SCREEN_WIDTH + 900)
        self._next_powerup_x: float = float(gs.SCREEN_WIDTH + 2800)

        self.ensure_generated_to(gs.SCREEN_WIDTH * 3.0)

    def _estimated_speed_at(self, obs_index: int) -> float:
        # Ước lượng tốc độ tăng dần theo số vật cản đã đi qua để giãn khoảng cách chuẩn ở tốc độ cao
        est_score = obs_index * 2
        base = min(
            (gs.OBSTACLE_SPEED_MIN + (est_score // gs.SPEED_INCREASE_INTERVAL) * gs.SPEED_INCREASE_AMOUNT)
            * self.difficulty_mult,
            gs.OBSTACLE_SPEED_MAX * self.difficulty_mult,
        )
        return base * 1.12  # Dư an toàn cho trường hợp đang bật SpeedItem

    def ensure_generated_to(self, target_world_x: float) -> None:
        """Sinh thêm kịch bản đường đua cho tới ít nhất target_world_x (không bao giờ đè nhau)."""
        while self._next_obs_x <= target_world_x:
            # 1. Kiểm tra có chèn chuỗi xu hoặc power-up vào khoảng trống an toàn trước vật cản không
            if self._next_obs_x >= self._next_coin_x:
                count = self._rng.randint(gs.COIN_CHAIN_MIN, gs.COIN_CHAIN_MAX)
                arc_mode = self._rng.random() < 0.45
                chain_w = count * gs.COIN_CHAIN_SPACING
                coin_start = self._next_obs_x + 40.0
                self.items.append(ItemBlueprint(world_x=coin_start, kind="coin_chain", count=count, arc_mode=arc_mode))
                # Đẩy vật cản tiếp theo ra sau đuôi chuỗi xu ít nhất 110px -> 0% dính xu!
                self._next_obs_x = coin_start + chain_w + 115.0
                self._next_coin_x = self._next_obs_x + self._rng.uniform(gs.COIN_SPAWN_MIN_DIST, gs.COIN_SPAWN_MAX_DIST)

            if self._next_obs_x >= self._next_powerup_x:
                kind = self._rng.choice(["shield", "speed", "x2", "sword"])
                p_x = self._next_obs_x + 30.0
                self.items.append(ItemBlueprint(world_x=p_x, kind=kind))
                self._next_obs_x = p_x + 175.0
                self._next_powerup_x = self._next_obs_x + self._rng.uniform(
                    gs.POWERUP_SPAWN_MIN_DIST, gs.POWERUP_SPAWN_MAX_DIST
                )

            # 2. Sinh 1 chướng ngại vật tiếp theo
            is_bird = self._rng.random() >= 0.70
            if is_bird:
                bp = ObstacleBlueprint(
                    world_x=self._next_obs_x,
                    kind="bird",
                    bird_y_offset=self._rng.choice([140, 106]),
                )
            else:
                bp = ObstacleBlueprint(
                    world_x=self._next_obs_x,
                    kind="cactus",
                    is_large=self._rng.choice([True, False]),
                    sprite=self._rng.choice(_OBSTACLE_SPRITES),
                )
            self.obstacles.append(bp)
            self._obs_count += 1
            self._prev_was_bird = is_bird

            est_spd = self._estimated_speed_at(self._obs_count)
            min_gap, max_gap = compute_safe_obstacle_gap(est_spd, prev_was_bird=is_bird)
            self._next_obs_x += self._rng.uniform(min_gap, max_gap)


def instantiate_obstacle(bp: ObstacleBlueprint, screen_x: float, speed: float, ground_y: int, silent: bool = False):
    """Tạo đối tượng Cactus/Bird khớp tuyệt đối 100% thông số từ ObstacleBlueprint."""
    if bp.kind == "bird":
        bird = Bird(screen_x, speed, ground_y=ground_y, silent=silent)
        bird.y = float(ground_y - bp.bird_y_offset)
        return bird
    cactus = Cactus(screen_x, speed, ground_y=ground_y)
    cactus.is_large = bp.is_large
    scale_factor = 1.45
    base_h = gs.CACTUS_HEIGHT_LARGE if bp.is_large else gs.CACTUS_HEIGHT_SMALL
    cactus.width = int(gs.CACTUS_WIDTH * scale_factor)
    cactus.height = int(base_h * scale_factor)
    cactus.y = float(ground_y - cactus.height)
    cactus.image_path = bp.sprite
    return cactus


def instantiate_items(bp: ItemBlueprint, screen_x: float, speed: float, ground_y: int) -> list:
    """Tạo danh sách Coin chain hoặc Power-up khớp tuyệt đối 100% từ ItemBlueprint."""
    if bp.kind == "coin_chain":
        out = []
        for i in range(bp.count):
            cx = screen_x + i * gs.COIN_CHAIN_SPACING
            if bp.arc_mode and bp.count > 1:
                t_norm = i / (bp.count - 1)
                y_off = 4.0 * t_norm * (1.0 - t_norm) * 78.0
            else:
                y_off = 0.0
            out.append(Coin(cx, speed, ground_y=ground_y, y_offset=y_off))
        return out
    if bp.kind == "shield":
        return [Shield(screen_x, speed, ground_y=ground_y)]
    if bp.kind == "speed":
        return [SpeedItem(screen_x, speed, ground_y=ground_y)]
    if bp.kind == "x2":
        return [X2Item(screen_x, speed, ground_y=ground_y)]
    return [SwordItem(screen_x, speed, ground_y=ground_y)]
