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
from src.items import (
    Coin,
    DoubleJumpItem,
    MagnetItem,
    MysteryChestItem,
    Shield,
    SlowMoItem,
    SpeedItem,
    SwordItem,
    X2Item,
)
from src.maps import get_map_config
from src.obstacle import (
    Bird,
    Cactus,
    compute_safe_obstacle_gap,
    create_obstacle,
    item_rect_conflicts_with_obstacles,
    obstacle_conflicts_with_items,
)
from src.storage import get_settings
from src.track_generator import SharedTrack, instantiate_items, instantiate_obstacle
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
        seed: Optional[int] = None,
        track: Optional[SharedTrack] = None,
        map_id: Optional[str] = None,
    ) -> None:
        self.lane_index = lane_index
        self.player_type = player_type
        self.label = label or (t("player") if player_type == "human" else t("ai_label"))
        self.collect_data = collect_data
        self.difficulty_mult = difficulty_mult
        self.seed = seed
        self._external_track = track
        if map_id is not None:
            self.map_id = get_map_config(map_id).id
        elif track is not None:
            self.map_id = track.map_id
        else:
            sel = getattr(get_settings(), "selected_map", "valley")
            self.map_id = "valley" if sel == "cycle" else get_map_config(sel).id

        if dino_folder is None:
            dino_folder = get_settings().skin_dino if player_type == "human" else "ai_dino"
        self.dino_folder = dino_folder

        self.surface = pygame.Surface((gs.SCREEN_WIDTH, LANE_HEIGHT))
        self.ui = UILayer(width=gs.SCREEN_WIDTH, height=LANE_HEIGHT, ground_y=GROUND_Y_LANE)
        self.font_label = get_cached_font("vn", 20, bold=True)
        self.font_score = get_cached_font("vn", 22, bold=True)
        self.font_over = get_cached_font("vn", 34, bold=True)

        self.reset(seed=seed, track=track)

    def reset(self, seed: Optional[int] = None, track: Optional[SharedTrack] = None) -> None:
        if seed is not None:
            self.seed = seed
        if track is not None:
            self._external_track = track
            self.map_id = track.map_id
        self.track: SharedTrack = (
            self._external_track
            if self._external_track is not None
            else SharedTrack(seed=self.seed, difficulty_mult=self.difficulty_mult, map_id=self.map_id)
        )
        self.map_id = self.track.map_id
        self.map_cfg = get_map_config(self.map_id)
        self.distance_traveled: float = 0.0
        self._next_obs_idx: int = 0
        self._next_item_idx: int = 0

        self.dino = Dino(x=gs.DINO_X, folder=self.dino_folder, ground_y=GROUND_Y_LANE)
        self.dino.apply_map_physics(self.map_cfg)
        self.dino.sword_charges += int(self.dino.passive.get("start_swords", 0))
        self.obstacles: list = []
        self.items: list = []
        self.score: int = 0
        self.obstacles_dodged: int = 0
        self.coins_earned: int = 0
        self.chests_opened: int = 0
        self.double_jumps_used: int = 0
        self.game_speed: float = gs.OBSTACLE_SPEED_MIN * self.difficulty_mult * self.map_cfg.speed_mult
        self.game_over: bool = False

        # Buff timers tính bằng giây
        self.shield_timer: float = 0.0
        self.speed_timer: float = 0.0
        self.x2_timer: float = 0.0
        self.magnet_timer: float = 0.0
        self.slowmo_timer: float = 0.0
        self._slowmo_pending: float = 0.0
        self.double_jump_timer: float = 0.0
        self.shake_timer: float = 0.0
        self._data_saved: bool = False
        self._sample_accum: float = 0.0
        self.ui.reset_scroll()

    def _apply_active_sword_slash(self) -> bool:
        """Quét phá hủy mọi chướng ngại vật chạm vệt kiếm trong suốt toàn bộ hoạt ảnh chém."""
        slash_rect = self.dino.get_slash_rect()
        if slash_rect is None:
            return False
        destroyed = []
        for obs in self.obstacles:
            obs_box = pygame.Rect(int(obs.x), int(obs.y), int(obs.width), int(obs.height))
            if slash_rect.colliderect(obs_box):
                destroyed.append(obs)
        if destroyed:
            for obs in destroyed:
                self.obstacles.remove(obs)
                self.score += 2
                self.obstacles_dodged += 1
            self.shake_timer = 0.14
            return True
        return False

    def try_sword_slash(self) -> bool:
        """Chém kiếm phá hủy chướng ngại vật phía trước trong làn này."""
        if self.game_over or self.dino.sword_charges <= 0:
            return False
        self.dino.sword_charges -= 1
        self.dino.start_sword_slash()
        play_sound("sword_slash", volume=0.8)
        return self._apply_active_sword_slash()

    def _spawn_from_track(self) -> None:
        """Sinh chướng ngại vật & vật phẩm trực tiếp từ SharedTrack theo đúng quãng đường đã chạy."""
        spawn_horizon = self.distance_traveled + gs.SCREEN_WIDTH + 140.0
        self.track.ensure_generated_to(spawn_horizon + gs.SCREEN_WIDTH)

        while self._next_obs_idx < len(self.track.obstacles):
            bp = self.track.obstacles[self._next_obs_idx]
            if bp.world_x > spawn_horizon:
                break
            screen_x = bp.world_x - self.distance_traveled
            obs = instantiate_obstacle(
                bp, screen_x, self.game_speed, ground_y=GROUND_Y_LANE, silent=(self.player_type == "ai")
            )
            self.obstacles.append(obs)
            self._next_obs_idx += 1

        while self._next_item_idx < len(self.track.items):
            bp = self.track.items[self._next_item_idx]
            if bp.world_x > spawn_horizon:
                break
            screen_x = bp.world_x - self.distance_traveled
            self.items.extend(instantiate_items(bp, screen_x, self.game_speed, ground_y=GROUND_Y_LANE))
            self._next_item_idx += 1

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
        passive = self.dino.passive
        for it in list(self.items):
            if not dino_rect.colliderect(it.get_rect()):
                continue
            mult = 2 if self.x2_timer > 0.0 else 1
            if isinstance(it, Coin):
                bonus_coin = 1 if (
                    passive.get("bonus_coin_chance", 0.0) > 0.0
                    and random.random() < float(passive["bonus_coin_chance"])
                ) else 0
                self.score += it.bonus_points * mult
                self.coins_earned += (1 + bonus_coin) * mult
                play_sound("coin", volume=0.65)
            elif isinstance(it, Shield):
                self.dino.has_shield = True
                self.shield_timer = gs.SHIELD_BUFF_DURATION + float(passive.get("shield_bonus_sec", 0.0))
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            elif isinstance(it, SpeedItem):
                self.speed_timer = gs.SPEED_BUFF_DURATION + float(passive.get("speed_bonus_sec", 0.0))
                self.slowmo_timer = 0.0
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            elif isinstance(it, X2Item):
                self.x2_timer = gs.X2_BUFF_DURATION + float(passive.get("x2_bonus_sec", 0.0))
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            elif isinstance(it, SwordItem):
                self.dino.sword_charges += gs.PLUS_COUNT_SWORD
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            elif isinstance(it, MagnetItem):
                self.magnet_timer = gs.MAGNET_BUFF_DURATION
                self.dino.magnet_active = True
                self.score += it.bonus_points
                play_sound("magnet_pickup", volume=0.75)
            elif isinstance(it, SlowMoItem):
                dur = gs.SLOWMO_BUFF_DURATION + float(passive.get("slowmo_bonus_sec", 0.0))
                if self.dino.is_jumping:
                    # Tránh giảm tốc đột ngột giữa cú nhảy -> kích hoạt mượt ngay khi tiếp đất
                    self._slowmo_pending = max(self._slowmo_pending, dur)
                else:
                    self.slowmo_timer = dur
                    self.speed_timer = 0.0
                self.score += it.bonus_points
                play_sound("slowmo_start", volume=0.75)
            elif isinstance(it, DoubleJumpItem):
                self.double_jump_timer = gs.DOUBLE_JUMP_BUFF_DURATION + float(passive.get("double_jump_bonus_sec", 0.0))
                self.dino.double_jump_enabled = True
                self.score += it.bonus_points
                play_sound("item_pickup", volume=0.75)
            elif isinstance(it, MysteryChestItem):
                self.chests_opened += 1
                self.score += it.bonus_points
                roll = random.choice(("coins", "swords", "combo"))
                if roll == "coins":
                    self.coins_earned += 15 * mult
                    self.score += 15
                elif roll == "swords":
                    self.dino.sword_charges += 2
                else:
                    self.dino.has_shield = True
                    self.shield_timer = max(self.shield_timer, 6.0)
                    self.magnet_timer = max(self.magnet_timer, 6.0)
                    self.dino.magnet_active = True
                play_sound("chest_open", volume=0.8)
            self.items.remove(it)

    def _apply_magnet_pull(self, dt: float) -> None:
        if self.magnet_timer <= 0.0:
            return
        radius = gs.MAGNET_RADIUS + float(self.dino.passive.get("magnet_radius_bonus", 0.0))
        cx = self.dino.x + self.dino.width * 0.5
        cy = self.dino.y + self.dino.height * 0.5
        r2 = radius * radius
        for it in self.items:
            if not isinstance(it, Coin):
                continue
            dx = cx - (it.x + it.width * 0.5)
            dy = cy - (it.y + it.height * 0.5)
            dist2 = dx * dx + dy * dy
            if 1.0 < dist2 <= r2:
                dist = dist2 ** 0.5
                pull = gs.MAGNET_PULL_SPEED * dt
                it.x += (dx / dist) * pull
                it.base_y += (dy / dist) * pull
                it.y = it.base_y

    def update(self, action=None, jump_held: bool = False, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        if self.game_over:
            return

        # Xử lý action từ AI: giữ lực nhảy đầy đủ -17.2 VÀ hỗ trợ fast-fall khi AI cúi giữa không trung!
        if action is not None:
            j = action[0] if len(action) > 0 else 0
            d = action[1] if len(action) > 1 else 0
            if j > 0.5:
                if self.dino.jump():
                    self.dino._jump_held = False
            self.dino.duck(d > 0.5)

        # Cập nhật buff timers
        if self.shield_timer > 0.0:
            self.shield_timer = max(0.0, self.shield_timer - dt)
            if self.shield_timer <= 0.0:
                self.dino.has_shield = False
        if self.speed_timer > 0.0:
            self.speed_timer = max(0.0, self.speed_timer - dt)
        if self.x2_timer > 0.0:
            self.x2_timer = max(0.0, self.x2_timer - dt)
        if self.magnet_timer > 0.0:
            self.magnet_timer = max(0.0, self.magnet_timer - dt)
            if self.magnet_timer <= 0.0:
                self.dino.magnet_active = False
        if self.slowmo_timer > 0.0:
            self.slowmo_timer = max(0.0, self.slowmo_timer - dt)
        if self._slowmo_pending > 0.0 and not self.dino.is_jumping:
            self.slowmo_timer = max(self.slowmo_timer, self._slowmo_pending)
            self._slowmo_pending = 0.0
            self.speed_timer = 0.0
        if self.double_jump_timer > 0.0:
            self.double_jump_timer = max(0.0, self.double_jump_timer - dt)
            if self.double_jump_timer <= 0.0:
                self.dino.double_jump_enabled = False

        base_speed = min(
            (gs.OBSTACLE_SPEED_MIN + (self.score // gs.SPEED_INCREASE_INTERVAL) * gs.SPEED_INCREASE_AMOUNT)
            * self.difficulty_mult
            * self.map_cfg.speed_mult,
            gs.OBSTACLE_SPEED_MAX * self.difficulty_mult * self.map_cfg.speed_mult,
        )
        speed_factor = 1.0
        if self.slowmo_timer > 0.0:
            speed_factor = gs.SLOWMO_SPEED_MULTIPLIER
        elif self.speed_timer > 0.0:
            speed_factor = gs.SPEED_BUFF_MULTIPLIER
        self.game_speed = base_speed * speed_factor

        self.dino.update(jump_held=jump_held, dt=dt)
        if self.dino.just_double_jumped:
            self.double_jumps_used += 1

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

        # Tiến quãng đường & sinh vật cản/vật phẩm chuẩn xác từ SharedTrack
        step = dt * gs.REF_FPS
        self.distance_traveled += self.game_speed * step
        self._spawn_from_track()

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
        self._apply_magnet_pull(dt)
        self.items = [it for it in self.items if not it.is_off_screen()]

        self.ui.update(self.game_speed, dt=dt)
        self._check_items()
        # Quét lưỡi kiếm đang hoạt động TRƯỚC khi kiểm tra va chạm -> đang chém không bao giờ bị cây đâm chết!
        self._apply_active_sword_slash()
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
        self.ui.draw_environment(self.surface, bg_index=bg_idx, shake_offset=shake, map_id=self.map_id)

        for it in self.items:
            it.draw(self.surface)
        for obs in self.obstacles:
            obs.draw(self.surface)
        self.dino.draw(self.surface)

        if self.slowmo_timer > 0.0:
            self.ui.draw_slowmo_overlay(self.surface)

        # Nhãn làn tự co giãn theo độ rộng chữ (không bao giờ bị tràn như ảnh 3)
        badge_col = (40, 145, 225) if self.player_type == "human" else (215, 85, 60)
        lbl = self.font_label.render(self.label, True, (255, 255, 255))
        pill_w = max(195, lbl.get_width() + 24)
        pygame.draw.rect(self.surface, badge_col, (12, 10, pill_w, 30), border_radius=8)
        self.surface.blit(lbl, (24, 12))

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
            magnet_timer=self.magnet_timer,
            slowmo_timer=self.slowmo_timer,
            double_jump_timer=self.double_jump_timer,
            origin_x=14,
            origin_y=48,
        )

        if self.game_over:
            self.surface.blit(get_overlay_surface(gs.SCREEN_WIDTH, LANE_HEIGHT, (15, 10, 20, 155)), (0, 0))
            ov = self.font_over.render(t("game_over"), True, (255, 100, 90))
            self.surface.blit(ov, ov.get_rect(center=(gs.SCREEN_WIDTH // 2, LANE_HEIGHT // 2)))

        target_screen.blit(self.surface, (0, y_offset))
