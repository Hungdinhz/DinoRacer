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
from src.obstacle import Bird, Cactus, create_obstacle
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
        self.last_item_spawn_x: float = float(gs.SCREEN_WIDTH + 200)
        self.next_item_distance: float = 540.0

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
        if not self.obstacles:
            if self.last_obstacle_x <= gs.SCREEN_WIDTH - self.next_spawn_distance:
                obs = create_obstacle(gs.SCREEN_WIDTH + 40, self.game_speed, ground_y=GROUND_Y_LANE)
                self.obstacles.append(obs)
                self.last_obstacle_x = obs.x
                self.next_spawn_distance = random.uniform(
                    gs.MIN_OBSTACLE_SPAWN_DISTANCE,
                    gs.MIN_OBSTACLE_SPAWN_DISTANCE + 240,
                )
        else:
            rightmost = max(o.x for o in self.obstacles)
            if rightmost <= gs.SCREEN_WIDTH - self.next_spawn_distance:
                obs = create_obstacle(gs.SCREEN_WIDTH + 40, self.game_speed, ground_y=GROUND_Y_LANE)
                self.obstacles.append(obs)
                self.last_obstacle_x = obs.x
                speed_extra = max(0.0, (self.game_speed - gs.OBSTACLE_SPEED_MIN) * 14.0)
                self.next_spawn_distance = random.uniform(
                    gs.MIN_OBSTACLE_SPAWN_DISTANCE + speed_extra,
                    gs.MIN_OBSTACLE_SPAWN_DISTANCE + speed_extra + 240,
                )

    def _spawn_item(self) -> None:
        rightmost = max((it.x for it in self.items), default=self.last_item_spawn_x)
        if rightmost > gs.SCREEN_WIDTH - self.next_item_distance:
            return
        spawn_x = gs.SCREEN_WIDTH + 60
        # Tránh sinh vật phẩm dính chặt chướng ngại vật
        for obs in self.obstacles:
            if abs(obs.x - spawn_x) < 110:
                return
        roll = random.random()
        if roll < 0.55:
            it = Coin(spawn_x, self.game_speed, ground_y=GROUND_Y_LANE)
        elif roll < 0.70:
            it = Shield(spawn_x, self.game_speed, ground_y=GROUND_Y_LANE)
        elif roll < 0.82:
            it = SpeedItem(spawn_x, self.game_speed, ground_y=GROUND_Y_LANE)
        elif roll < 0.92:
            it = X2Item(spawn_x, self.game_speed, ground_y=GROUND_Y_LANE)
        else:
            it = SwordItem(spawn_x, self.game_speed, ground_y=GROUND_Y_LANE)
        self.items.append(it)
        self.last_item_spawn_x = spawn_x
        self.next_item_distance = random.uniform(420, 760)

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

        # Xử lý action từ AI
        if action is not None:
            j = action[0] if len(action) > 0 else 0
            d = action[1] if len(action) > 1 else 0
            if j > 0.5:
                self.dino.jump()
                self.dino.jump_release()  # AI không giữ phím floaty vô hạn
            self.dino.set_duck(d > 0.5)

        # Cập nhật buff timers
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
        self.game_speed = base_speed * (1.45 if self.speed_timer > 0.0 else 1.0)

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
        self.last_item_spawn_x -= self.game_speed * step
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
