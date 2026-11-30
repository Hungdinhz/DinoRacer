"""
LaneGame - Một làn chạy độc lập cho chế độ chia đôi màn hình (PVE & PVP).
Đã sửa: đồng bộ ground_y, Delta-Time, không spawn frame-1, không cấp phát surface SRCALPHA mỗi frame,
cache pixel-mask, HUD buff không đè nhãn, hỗ trợ skin và thu thập dữ liệu sạch.
"""
from __future__ import annotations

import random
import pygame
from typing import Optional

import config.settings as gs
from src.assets_loader import play_sound
from src.data_collector import get_collector
from src.dino import Dino
from src.i18n import t
from src.items import Coin, Shield, SpeedItem, SwordItem, X2Item
from src.obstacle import (
    Bird,
    Cactus,
    compute_safe_obstacle_gap,
    create_obstacle,
    item_rect_conflicts_with_obstacles,
    obstacle_conflicts_with_items,
)
from src.storage import get_settings
from src.ui import UILayer
from src.utils import get_cached_font, get_overlay_surface

LANE_HEIGHT = gs.LANE_HEIGHT         # 358px
GROUND_Y_LANE = gs.GROUND_Y_LANE     # 305px
LOGIC_Y = GROUND_Y_LANE              # Đồng nhất 100% giữa vật lý, đồ họa và AI features!


class LaneGame:
    """Một làn chạy độc lập (width=1280, height=358) cho PVE hoặc PVP."""

    def __init__(
        self,
        lane_index: int = 0,
        player_type: str = "human",
        label: Optional[str] = None,
        dino_folder: Optional[str] = None,
        collect_data: bool = False,
        difficulty_mult: float = 1.0,
    ) -> None:
        self.lane_index = lane_index
        self.player_type = player_type
        self.label = label or (t("player") if player_type == "human" else t("ai_label"))
        self.collect_data = collect_data
        self.difficulty_mult = difficulty_mult

        if dino_folder is None:
            dino_folder = get_settings().skin_dino if player_type == "human" else "ai_dino"
        self.dino_folder = dino_folder

        self.surface = pygame.Surface((gs.SCREEN_WIDTH, LANE_HEIGHT))
        self.ui = UILayer(width=gs.SCREEN_WIDTH, height=LANE_HEIGHT, ground_y=GROUND_Y_LANE)
        self.font_label = get_cached_font("vn", 20, bold=True)
        self.font_score = get_cached_font("vn", 22, bold=True)
        self.font_over = get_cached_font("vn", 34, bold=True)

        self.reset()

    def reset(self) -> None:
        self.dino = Dino(x=gs.DINO_X, folder=self.dino_folder, ground_y=GROUND_Y_LANE)
        self.obstacles: list = []
        self.items: list = []
        self.score: int = 0
        self.obstacles_dodged: int = 0
        self.coins_earned: int = 0
        self.game_speed: float = gs.OBSTACLE_SPEED_MIN * self.difficulty_mult
        self.game_over: bool = False

        # Tránh spawn chướng ngại vật ngay frame 1 (cho người chơi 0.8s khởi động)
        self.next_spawn_distance: float = 520.0
        self.last_obstacle_x: float = float(gs.SCREEN_WIDTH + 120)
        self.last_coin_spawn_x: float = float(gs.SCREEN_WIDTH + 200)
        self.next_coin_distance: float = random.uniform(gs.COIN_SPAWN_MIN_DIST, gs.COIN_SPAWN_MAX_DIST)
        self.last_powerup_x: float = float(gs.SCREEN_WIDTH + 400)
        self.next_powerup_distance: float = random.uniform(gs.POWERUP_SPAWN_MIN_DIST, gs.POWERUP_SPAWN_MAX_DIST)
        self.powerup_cooldown: float = gs.POWERUP_MIN_COOLDOWN_SEC

        # Buff timers tính bằng giây
        self.shield_timer: float = 0.0
        self.speed_timer: float = 0.0
        self.x2_timer: float = 0.0
        self.shake_timer: float = 0.0
        self._data_saved: bool = False
        self._sample_accum: float = 0.0
        self.ui.reset_scroll()

    def try_sword_slash(self) -> bool:
        """Chém kiếm phá hủy chướng ngại vật phía trước trong làn này."""
        if self.game_over or self.dino.sword_charges <= 0:
            return False
        self.dino.sword_charges -= 1
        self.dino.start_sword_slash()
        play_sound("sword_slash", volume=0.8)

        dino_left = self.dino.x
        dino_right = self.dino.x + self.dino.width
        destroyed = []
        for obs in self.obstacles:
            if (obs.x + obs.width) > dino_left and (obs.x - dino_right) < gs.SWORD_HIT_RANGE:
                destroyed.append(obs)
        if destroyed:
            for obs in destroyed:
                self.obstacles.remove(obs)
                self.score += 2
                self.obstacles_dodged += 1
            self.shake_timer = 0.14
            return True
        return False

    def _spawn_obstacle(self) -> None:
        rightmost_obs = max(self.obstacles, key=lambda o: o.x, default=None)
        rightmost_x = rightmost_obs.x if rightmost_obs is not None else self.last_obstacle_x
        if rightmost_x > gs.SCREEN_WIDTH - self.next_spawn_distance:
            return

        obs = create_obstacle(gs.SCREEN_WIDTH + 50, self.game_speed, ground_y=GROUND_Y_LANE)
        # Kiểm tra 2 chiều: không cho cây/chim sinh đè lên chuỗi xu hoặc vật phẩm đã tồn tại
        if obstacle_conflicts_with_items(obs.x, obs.y, obs.width, obs.height, self.items):
            return

        self.obstacles.append(obs)
        self.last_obstacle_x = obs.x
        min_gap, max_gap = compute_safe_obstacle_gap(self.game_speed, prev_was_bird=isinstance(obs, Bird))
        self.next_spawn_distance = random.uniform(min_gap, max_gap)

    def _spawn_item(self) -> None:
        # 1. Sinh chuỗi 3-5 Xu (hàng ngang hoặc vòng cung nhảy), kiểm tra TOÀN BỘ chuỗi tránh cây/chim
        if self.last_coin_spawn_x <= gs.SCREEN_WIDTH - self.next_coin_distance:
            spawn_x = float(gs.SCREEN_WIDTH + 70)
            count = random.randint(gs.COIN_CHAIN_MIN, gs.COIN_CHAIN_MAX)
            arc_mode = random.random() < 0.45
            candidates = []
            all_clear = True
            for i in range(count):
                cx = spawn_x + i * gs.COIN_CHAIN_SPACING
                if arc_mode and count > 1:
                    t_norm = i / (count - 1)
                    y_off = 4.0 * t_norm * (1.0 - t_norm) * 78.0
                else:
                    y_off = 0.0
                c = Coin(cx, self.game_speed, ground_y=GROUND_Y_LANE, y_offset=y_off)
                if item_rect_conflicts_with_obstacles(c.get_rect(), self.obstacles, pad_x=64, pad_y=32):
                    all_clear = False
                    break
                candidates.append(c)

            if all_clear and candidates:
                self.items.extend(candidates)
                self.last_coin_spawn_x = spawn_x + count * gs.COIN_CHAIN_SPACING
                self.next_coin_distance = random.uniform(gs.COIN_SPAWN_MIN_DIST, gs.COIN_SPAWN_MAX_DIST)

        # 2. Sinh Power-up hiếm hơn nhiều (cooldown tối thiểu 7s + không đè cây/chim/xu)
        if self.powerup_cooldown <= 0.0 and self.last_powerup_x <= gs.SCREEN_WIDTH - self.next_powerup_distance:
            spawn_x = float(gs.SCREEN_WIDTH + 90)
            cls = random.choice([Shield, SpeedItem, X2Item, SwordItem])
            candidate = cls(spawn_x, self.game_speed, ground_y=GROUND_Y_LANE)
            obs_conflict = item_rect_conflicts_with_obstacles(candidate.get_rect(), self.obstacles, pad_x=75, pad_y=36)
            item_conflict = any(candidate.get_rect().inflate(80, 40).colliderect(it.get_rect()) for it in self.items)
            if not obs_conflict and not item_conflict:
                self.items.append(candidate)
                self.last_powerup_x = spawn_x
                self.next_powerup_distance = random.uniform(gs.POWERUP_SPAWN_MIN_DIST, gs.POWERUP_SPAWN_MAX_DIST)
                self.powerup_cooldown = gs.POWERUP_MIN_COOLDOWN_SEC

    def _check_collision(self) -> bool:
        if self.dino.invuln_timer > 0.0:
            return False

        dino_rect = self.dino.get_rect()
        dino_mask, dx, dy = self.dino.get_mask_info()

        for obs in list(self.obstacles):
            if not dino_rect.colliderect(obs.get_rect()):
                continue
            hit = True
            obs_mask, ox, oy = obs.get_mask_info()
            if dino_mask is not None and obs_mask is not None:
                hit = dino_mask.overlap(obs_mask, (ox - dx, oy - dy)) is not None
            if hit:
                if self.dino.has_shield:
                    self.dino.trigger_shield_break()
                    self.shield_timer = 0.0
                    self.obstacles.remove(obs)
                    self.shake_timer = 0.18
                    return False
                self.game_over = True
                self.shake_timer = 0.25
                play_sound("hit", volume=0.8)
                return True
        return False

    def _check_items(self) -> None:
        dino_rect = self.dino.get_rect()
        for it in list(self.items):
            if not dino_rect.colliderect(it.get_rect()):
                continue
            mult = 2 if self.x2_timer > 0.0 else 1
            if isinstance(it, Coin):
                self.score += it.bonus_points * mult
                self.coins_earned += 1 * mult
                play_sound("coin", volume=0.65)
            elif isinstance(it, Shield):
                self.dino.has_shield = True
                self.shield_timer = gs.SHIELD_BUFF_DURATION
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            elif isinstance(it, SpeedItem):
                self.speed_timer = gs.SPEED_BUFF_DURATION
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            elif isinstance(it, X2Item):
                self.x2_timer = gs.X2_BUFF_DURATION
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            elif isinstance(it, SwordItem):
                self.dino.sword_charges += gs.PLUS_COUNT_SWORD
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            self.items.remove(it)

    def update(self, action=None, jump_held: bool = False, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        if self.game_over:
            return

        # Xử lý action từ AI (KHÔNG gọi jump_release() ngay lập tức vì sẽ cắt vel_y từ -17.2 xuống -7.0!)
        if action is not None:
            j = action[0] if len(action) > 0 else 0
            d = action[1] if len(action) > 1 else 0
            if j > 0.5:
                if self.dino.jump():
                    self.dino._jump_held = False  # Giữ nguyên lực nhảy đầy đủ -17.2 với trọng lực chuẩn
            self.dino.set_duck(d > 0.5)

        # Cập nhật buff timers & powerup cooldown
        if self.powerup_cooldown > 0.0:
            self.powerup_cooldown = max(0.0, self.powerup_cooldown - dt)
        if self.shield_timer > 0.0:
            self.shield_timer = max(0.0, self.shield_timer - dt)
            if self.shield_timer <= 0.0:
                self.dino.has_shield = False
        if self.speed_timer > 0.0:
            self.speed_timer = max(0.0, self.speed_timer - dt)
        if self.x2_timer > 0.0:
            self.x2_timer = max(0.0, self.x2_timer - dt)

        base_speed = min(
            (gs.OBSTACLE_SPEED_MIN + (self.score // gs.SPEED_INCREASE_INTERVAL) * gs.SPEED_INCREASE_AMOUNT)
            * self.difficulty_mult,
            gs.OBSTACLE_SPEED_MAX * self.difficulty_mult,
        )
        self.game_speed = base_speed * (gs.SPEED_BUFF_MULTIPLIER if self.speed_timer > 0.0 else 1.0)

        self.dino.update(jump_held=jump_held, dt=dt)

        # Thu thập mẫu dữ liệu huấn luyện với nhịp ~15 Hz (nhẹ & chất lượng)
        if self.collect_data and self.player_type == "human":
            self._sample_accum += dt
            if self._sample_accum >= 0.065:
                self._sample_accum = 0.0
                act = (1 if self.dino.is_jumping else 0, 1 if self.dino.is_ducking else 0)
                get_collector().record_sample(
                    self.dino,
                    self.obstacles,
                    self.game_speed,
                    act,
                    source="human",
                    ground_y=GROUND_Y_LANE,
                    score=self.score,
                )

        # Cập nhật chướng ngại vật & vật phẩm
        step = dt * gs.REF_FPS
        self.last_obstacle_x -= self.game_speed * step
        self.last_coin_spawn_x -= self.game_speed * step
        self.last_powerup_x -= self.game_speed * step
        self._spawn_obstacle()
        self._spawn_item()

        for obs in self.obstacles:
            obs.speed = self.game_speed
            obs.update(dt=dt)
            if not obs.passed and (obs.x + obs.width) < self.dino.x:
                obs.passed = True
                self.score += 1
                self.obstacles_dodged += 1

        self.obstacles = [o for o in self.obstacles if not o.is_off_screen()]

        for it in self.items:
            it.speed = self.game_speed
            it.update(dt=dt)
        self.items = [it for it in self.items if not it.is_off_screen()]

        self.ui.update(self.game_speed, dt=dt)
        self._check_items()
        self._check_collision()

    def flush_collected_data(self) -> int:
        if self.collect_data and not self._data_saved:
            self._data_saved = True
            return get_collector().save_session_data()
        return 0

    def draw(self, target_screen: pygame.Surface, y_offset: int) -> None:
        shake = (
            (random.randint(-5, 5), random.randint(-4, 4)) if self.shake_timer > 0.0 else (0, 0)
        )
        bg_idx = 2 if self.lane_index == 0 else 4
        self.ui.draw_environment(self.surface, bg_index=bg_idx, shake_offset=shake)

        for it in self.items:
            it.draw(self.surface)
        for obs in self.obstacles:
            obs.draw(self.surface)
        self.dino.draw(self.surface)

        # Nhãn làn (trên trái) & điểm (trên phải) — không bị HUD buff đè
        badge_col = (40, 145, 225) if self.player_type == "human" else (215, 85, 60)
        pygame.draw.rect(self.surface, badge_col, (12, 10, 195, 30), border_radius=8)
        lbl = self.font_label.render(self.label, True, (255, 255, 255))
        self.surface.blit(lbl, (22, 12))

        score_bg = get_overlay_surface(185, 32, (14, 18, 34, 180))
        self.surface.blit(score_bg, (gs.SCREEN_WIDTH - 270, 10))
        sc = self.font_score.render(f"{t('score')}: {self.score:04d}", True, (255, 225, 95))
        self.surface.blit(sc, (gs.SCREEN_WIDTH - 258, 12))

        # Thanh buff đặt gọn ở y=48 (dưới nhãn làn, không bao giờ chồng chéo)
        self.ui.draw_buffs(
            self.surface,
            shield_timer=self.shield_timer,
            speed_timer=self.speed_timer,
            x2_timer=self.x2_timer,
            sword_charges=self.dino.sword_charges,
            origin_x=14,
            origin_y=48,
        )

        if self.game_over:
            self.surface.blit(get_overlay_surface(gs.SCREEN_WIDTH, LANE_HEIGHT, (15, 10, 20, 155)), (0, 0))
            ov = self.font_over.render(t("game_over"), True, (255, 100, 90))
            self.surface.blit(ov, ov.get_rect(center=(gs.SCREEN_WIDTH // 2, LANE_HEIGHT // 2)))

        target_screen.blit(self.surface, (0, y_offset))
