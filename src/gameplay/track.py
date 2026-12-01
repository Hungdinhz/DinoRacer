"""
SharedTrack - Bộ sinh kịch bản đường đua xác định theo quãng đường (world_x).
Hỗ trợ đầy đủ cả 5 bản đồ chủ đề (valley, desert, volcano, glacier, cyber) và 8 loại power-up.
Đảm bảo chế độ 2 làn "GIỐNG NHAU (CÔNG BẰNG)" luôn sinh ra 100% cùng chuỗi
vật cản, chuỗi xu và power-up từ đầu đến cuối trận dù 2 bên khác tốc độ.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

import config.settings as gs
from config.maps import get_map_config
from src.entities.items import Coin, choose_weighted_powerup, create_powerup_by_kind
from src.entities.obstacle import (
    Bird,
    Cactus,
    HoverWispObstacle,
    RollingObstacle,
    SpecialGroundObstacle,
    compute_safe_obstacle_gap,
)


@dataclass(frozen=True)
class ObstacleBlueprint:
    world_x: float
    kind: str  # "cactus" | "bird" | "special"
    map_id: str = "valley"
    variant: str = "standard"  # "standard" | "tumbleweed" | "wisp" | "crystal" | "laser_gate"
    is_large: bool = False
    sprite: str = "maps/valley/ground/tree_1.png"
    bird_y_offset: int = 106  # khoảng cách từ ground_y lên đỉnh vật cản bay


@dataclass(frozen=True)
class ItemBlueprint:
    world_x: float
    kind: str  # "coin_chain" | "shield" | "speed" | "x2" | "sword" | "magnet" | "slowmo" | "double_jump" | "chest"
    count: int = 1
    arc_mode: bool = False


class SharedTrack:
    """
    Sinh vô hạn danh sách chướng ngại vật & vật phẩm theo trục world_x từ 1 seed duy nhất.
    Cả 2 LaneGame cùng trỏ vào chung 1 instance SharedTrack sẽ thấy chính xác 100% cùng bản đồ!
    """

    def __init__(
        self,
        seed: Optional[int] = None,
        difficulty_mult: float = 1.0,
        map_id: str = "valley",
    ) -> None:
        self.seed = seed if seed is not None else random.randint(1, 2**31 - 1)
        self.difficulty_mult = float(difficulty_mult)
        self.map_id = get_map_config(map_id).id
        self._rng = random.Random(self.seed)

        self.obstacles: list[ObstacleBlueprint] = []
        self.items: list[ItemBlueprint] = []

        self._next_obs_x: float = float(gs.SCREEN_WIDTH + 480)
        self._obs_count: int = 0
        self._prev_was_bird: bool = False
        self._next_coin_x: float = float(gs.SCREEN_WIDTH + 900)
        self._next_powerup_x: float = float(gs.SCREEN_WIDTH + 2800)

        self.ensure_generated_to(gs.SCREEN_WIDTH * 3.0)

    def _estimated_speed_at(self, obs_index: int) -> float:
        cfg = get_map_config(self.map_id)
        est_score = obs_index * 2
        base = min(
            (gs.OBSTACLE_SPEED_MIN + (est_score // gs.SPEED_INCREASE_INTERVAL) * gs.SPEED_INCREASE_AMOUNT)
            * self.difficulty_mult
            * cfg.speed_mult,
            gs.OBSTACLE_SPEED_MAX * self.difficulty_mult * cfg.speed_mult,
        )
        return base * 1.12

    def ensure_generated_to(self, target_world_x: float) -> None:
        """Sinh thêm kịch bản đường đua cho tới ít nhất target_world_x (không bao giờ đè nhau)."""
        cfg = get_map_config(self.map_id)
        while self._next_obs_x <= target_world_x:
            if self._next_obs_x >= self._next_coin_x:
                count = self._rng.randint(gs.COIN_CHAIN_MIN, gs.COIN_CHAIN_MAX)
                arc_mode = self._rng.random() < 0.45
                chain_w = count * gs.COIN_CHAIN_SPACING
                coin_start = self._next_obs_x + 40.0
                self.items.append(
                    ItemBlueprint(world_x=coin_start, kind="coin_chain", count=count, arc_mode=arc_mode)
                )
                self._next_obs_x = coin_start + chain_w + 115.0
                self._next_coin_x = self._next_obs_x + self._rng.uniform(
                    gs.COIN_SPAWN_MIN_DIST, gs.COIN_SPAWN_MAX_DIST
                )

            if self._next_obs_x >= self._next_powerup_x:
                kind = choose_weighted_powerup(self._rng)
                p_x = self._next_obs_x + 30.0
                self.items.append(ItemBlueprint(world_x=p_x, kind=kind))
                self._next_obs_x = p_x + 175.0
                self._next_powerup_x = self._next_obs_x + self._rng.uniform(
                    gs.POWERUP_SPAWN_MIN_DIST, gs.POWERUP_SPAWN_MAX_DIST
                )

            roll = self._rng.random()
            is_aerial = False
            if cfg.special_kind != "none" and roll < 0.14:
                is_aerial = cfg.special_kind == "wisp"
                bp = ObstacleBlueprint(
                    world_x=self._next_obs_x,
                    kind="special",
                    map_id=self.map_id,
                    variant=cfg.special_kind,
                    sprite=cfg.special_sprite or cfg.ground_sprites[0],
                    bird_y_offset=self._rng.choice([140, 110]) if is_aerial else 106,
                )
            elif roll >= 0.70:
                is_aerial = True
                bp = ObstacleBlueprint(
                    world_x=self._next_obs_x,
                    kind="bird",
                    map_id=self.map_id,
                    variant="standard",
                    bird_y_offset=self._rng.choice([140, 106]),
                )
            else:
                bp = ObstacleBlueprint(
                    world_x=self._next_obs_x,
                    kind="cactus",
                    map_id=self.map_id,
                    variant="standard",
                    is_large=self._rng.choice([True, False]),
                    sprite=self._rng.choice(cfg.ground_sprites),
                )
            self.obstacles.append(bp)
            self._obs_count += 1
            self._prev_was_bird = is_aerial

            est_spd = self._estimated_speed_at(self._obs_count)
            min_gap, max_gap = compute_safe_obstacle_gap(est_spd, prev_was_bird=is_aerial)
            if bp.variant == "tumbleweed":
                min_gap += 45.0
                max_gap += 45.0
            self._next_obs_x += self._rng.uniform(min_gap, max_gap)


def instantiate_obstacle(
    bp: ObstacleBlueprint, screen_x: float, speed: float, ground_y: int, silent: bool = False
):
    """Tạo đối tượng chướng ngại vật khớp tuyệt đối 100% thông số từ ObstacleBlueprint."""
    if bp.kind == "special":
        if bp.variant == "tumbleweed":
            return RollingObstacle(screen_x, speed, ground_y=ground_y, map_id=bp.map_id)
        if bp.variant == "wisp":
            wisp = HoverWispObstacle(screen_x, speed, ground_y=ground_y, silent=silent, map_id=bp.map_id)
            wisp._base_y = float(ground_y - bp.bird_y_offset)
            wisp.y = wisp._base_y
            return wisp
        return SpecialGroundObstacle(screen_x, speed, ground_y=ground_y, map_id=bp.map_id, variant=bp.variant)

    if bp.kind == "bird":
        bird = Bird(screen_x, speed, ground_y=ground_y, silent=silent, map_id=bp.map_id)
        bird.y = float(ground_y - bp.bird_y_offset)
        return bird

    return Cactus(
        screen_x,
        speed,
        ground_y=ground_y,
        map_id=bp.map_id,
        is_large=bp.is_large,
        image_path=bp.sprite,
    )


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
    return [create_powerup_by_kind(bp.kind, screen_x, speed, ground_y=ground_y)]
