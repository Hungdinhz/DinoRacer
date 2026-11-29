"""
GameManager - Bộ điều khiển lõi cho tất cả các chế độ chơi DinoRacer Ultimate:
Classic, Endless, Time Attack, PVE (VS AI) và PVP (2 người cùng máy).
Chuẩn Delta-Time, Async (tương thích Pygbag WebAssembly), Offline-First storage,
cảm ứng đa chạm, Pause menu, Achievement toast, Screen shake và không rò rỉ bộ nhớ.
"""
from __future__ import annotations

import asyncio
import math
import random
import pygame
from typing import Optional

import config.settings as gs
from src.ai_inference import AIOpponent
from src.assets_loader import play_sound
from src.dino import Dino
from src.display_manager import get_display_manager, get_virtual_mouse_pos, map_event_pos, present_frame
from src.i18n import t
from src.items import Coin, Shield, SpeedItem, SwordItem, X2Item
from src.lane_game import LANE_HEIGHT, LaneGame
from src.obstacle import Bird, Cactus, create_obstacle
from src.storage import get_profile, get_settings
from src.touch_handler import TouchControlsOverlay
from src.ui import UILayer, clear_game_cache as _clear_ui_cache
from src.utils import GO_DANGER, GO_GREEN, GO_RED, PARTICLE_COLORS, get_cached_font, get_overlay_surface


def clear_game_cache() -> None:
    _clear_ui_cache()


class Particle:
    """Hạt hiệu ứng nhẹ (không cấp phát Surface mỗi frame)."""
    __slots__ = ("x", "y", "vx", "vy", "color", "life", "max_life", "radius")

    def __init__(self, x: float, y: float, color: tuple[int, int, int], speed_scale: float = 1.0, radius: float = 4.5) -> None:
        self.x = float(x)
        self.y = float(y)
        angle = random.uniform(0.0, 2.0 * math.pi)
        spd = random.uniform(80.0, 260.0) * speed_scale
        self.vx = math.cos(angle) * spd
        self.vy = math.sin(angle) * spd - 60.0
        self.color = color
        self.max_life = random.uniform(0.28, 0.55)
        self.life = self.max_life
        self.radius = radius

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 420.0 * dt
        self.life -= dt
        return self.life > 0.0

    def draw(self, screen: pygame.Surface) -> None:
        ratio = max(0.0, self.life / self.max_life)
        r = max(1, int(self.radius * ratio))
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), r)


class DustParticle:
    """Hạt bụi chân khi chạy / hạ cánh."""
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "radius")

    def __init__(self, x: float, y: float) -> None:
        self.x = float(x)
        self.y = float(y)
        self.vx = random.uniform(-110.0, -30.0)
        self.vy = random.uniform(-45.0, -10.0)
        self.max_life = random.uniform(0.18, 0.34)
        self.life = self.max_life
        self.radius = random.uniform(3.0, 6.0)

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0.0

    def draw(self, screen: pygame.Surface) -> None:
        ratio = max(0.0, self.life / self.max_life)
        r = max(1, int(self.radius * ratio))
        pygame.draw.circle(screen, (215, 200, 175), (int(self.x), int(self.y)), r)


class GameManager:
    """Quản lý vòng lặp, vật lý, va chạm, vật phẩm, điểm số và UI cho mọi chế độ chơi."""

    def __init__(
        self,
        screen: pygame.Surface,
        is_ai_mode: bool = False,
        mode: str = "classic",
        time_limit: Optional[float] = None,
    ) -> None:
        self.screen = screen
        self.is_ai_mode = is_ai_mode
        self.mode = mode  # 'classic' | 'endless' | 'time_attack'
        self.time_limit = time_limit
        self.clock = pygame.time.Clock()
        self.dm = get_display_manager()
        self.ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
        self.touch = TouchControlsOverlay(show_sword=True)

        self.reset()

    def reset(self) -> None:
        settings = get_settings()
        profile = get_profile()

        self.difficulty_mult = settings.get_difficulty_multiplier()
        skin = "ai_dino" if self.is_ai_mode else settings.skin_dino
        self.dino = Dino(x=gs.DINO_X, folder=skin, ground_y=gs.GROUND_Y, silent=self.is_ai_mode)

        self.obstacles: list = []
        self.items: list = []
        self.particles: list[Particle] = []
        self.dust_particles: list[DustParticle] = []

        self.score: int = gs.INITIAL_SCORE
        self.highscore: int = profile.get_highscore(self.mode)
        self.is_new_record: bool = False
        self.obstacles_dodged: int = 0
        self.coins_earned: int = 0
        self.combo_count: int = 0
        self.combo_multiplier: int = 1
        self.max_combo: int = 1
        self._last_milestone: int = 0

        self.game_speed: float = gs.OBSTACLE_SPEED_MIN * self.difficulty_mult
        self.game_over: bool = False
        self.game_won: bool = False
        self.ended_by_timeout: bool = False
        self.paused: bool = False
        self._result_recorded: bool = False

        # Thời gian còn lại cho Time Attack
        if self.mode == "time_attack":
            limit = self.time_limit if self.time_limit is not None else gs.TIME_ATTACK_LIMITS.get(settings.difficulty, 90.0)
            self.time_remaining: float = float(limit)
            self.countdown_timer: float = gs.COUNTDOWN_DURATION
        else:
            self.time_remaining = 0.0
            self.countdown_timer = 0.0

        # Tutorial lần đầu chơi
        self.show_tutorial: bool = (not self.is_ai_mode) and (not settings.tutorial_seen)

        # Spawn tracking (không spawn ngay frame 1)
        self.next_spawn_distance: float = 520.0
        self.last_obstacle_x: float = float(gs.SCREEN_WIDTH + 120)
        self.last_item_x: float = float(gs.SCREEN_WIDTH + 220)
        self.next_item_distance: float = 480.0

        # Buff timers tính bằng giây
        self.shield_timer: float = 0.0
        self.speed_timer: float = 0.0
        self.x2_timer: float = 0.0
        self.shake_timer: float = 0.0
        self.flash_timer: float = 0.0
        self._dust_accum: float = 0.0
        self._bg_index: int = 1 if self.mode == "classic" else (3 if self.mode == "endless" else 5)

        self.touch.clear_all()
        self.ui.reset_scroll()

    def _spawn_burst(self, x: float, y: float, colors: list[tuple[int, int, int]], count: int = 16, speed_scale: float = 1.0) -> None:
        for _ in range(count):
            self.particles.append(Particle(x, y, random.choice(colors), speed_scale=speed_scale))

    def _spawn_obstacle(self) -> None:
        rightmost = max((o.x for o in self.obstacles), default=self.last_obstacle_x)
        if rightmost > gs.SCREEN_WIDTH - self.next_spawn_distance:
            return
        obs = create_obstacle(gs.SCREEN_WIDTH + 40, self.game_speed, ground_y=gs.GROUND_Y, silent=self.is_ai_mode)
        self.obstacles.append(obs)
        self.last_obstacle_x = obs.x
        speed_extra = max(0.0, (self.game_speed - gs.OBSTACLE_SPEED_MIN) * 14.0)
        gap_min = gs.MIN_OBSTACLE_SPAWN_DISTANCE + speed_extra
        self.next_spawn_distance = random.uniform(gap_min, gap_min + 250.0)

    def _spawn_item(self) -> None:
        rightmost = max((it.x for it in self.items), default=self.last_item_x)
        if rightmost > gs.SCREEN_WIDTH - self.next_item_distance:
            return
        spawn_x = gs.SCREEN_WIDTH + 60
        for obs in self.obstacles:
            if abs(obs.x - spawn_x) < 110:
                return
        roll = random.random()
        if roll < 0.55:
            it = Coin(spawn_x, self.game_speed, ground_y=gs.GROUND_Y)
        elif roll < 0.70:
            it = Shield(spawn_x, self.game_speed, ground_y=gs.GROUND_Y)
        elif roll < 0.82:
            it = SpeedItem(spawn_x, self.game_speed, ground_y=gs.GROUND_Y)
        elif roll < 0.92:
            it = X2Item(spawn_x, self.game_speed, ground_y=gs.GROUND_Y)
        else:
            it = SwordItem(spawn_x, self.game_speed, ground_y=gs.GROUND_Y)
        self.items.append(it)
        self.last_item_x = spawn_x
        self.next_item_distance = random.uniform(380.0, 720.0)

    def try_sword_slash(self) -> bool:
        """Kích hoạt chém kiếm (chỉ tốn lượt kiếm khi có kiếm; chém trúng phá hủy vật cản)."""
        if self.game_over or self.game_won or self.paused or self.dino.sword_charges <= 0:
            return False
        self.dino.sword_charges -= 1
        self.dino.start_sword_slash()
        play_sound("sword_slash", volume=0.85)

        dino_left = self.dino.x
        dino_right = self.dino.x + self.dino.width
        destroyed = []
        for obs in self.obstacles:
            if (obs.x + obs.width) > dino_left and (obs.x - dino_right) < gs.SWORD_HIT_RANGE:
                destroyed.append(obs)
        if destroyed:
            for obs in destroyed:
                self._spawn_burst(obs.x + obs.width * 0.5, obs.y + obs.height * 0.5, [(255, 220, 90), (255, 140, 50), (255, 255, 255)], count=14)
                self.obstacles.remove(obs)
                self.obstacles_dodged += 1
                self._add_score(2)
            self.shake_timer = 0.16
            return True
        return False

    def _add_score(self, points: int) -> None:
        self.score += int(points)
        # Kiểm tra cột mốc điểm (50, 100, 150, ...)
        milestone = (self.score // gs.MILESTONE_STEP) * gs.MILESTONE_STEP
        if milestone > self._last_milestone and milestone > 0:
            self._last_milestone = milestone
            self.ui.trigger_milestone(milestone)
            play_sound("score", volume=0.65)

    def check_items(self) -> None:
        dino_rect = self.dino.get_rect()
        for it in list(self.items):
            if not dino_rect.colliderect(it.get_rect()):
                continue
            mult = 2 if self.x2_timer > 0.0 else 1
            if isinstance(it, Coin):
                self._add_score(it.bonus_points * mult)
                self.coins_earned += 1 * mult
                self._spawn_burst(it.x + it.width * 0.5, it.y + it.height * 0.5, [(255, 215, 0), (255, 245, 140)], count=8, speed_scale=0.6)
                play_sound("coin", volume=0.7)
            elif isinstance(it, Shield):
                self.dino.has_shield = True
                self.shield_timer = gs.SHIELD_BUFF_DURATION
                self._add_score(it.bonus_points)
                self._spawn_burst(it.x + it.width * 0.5, it.y + it.height * 0.5, [(70, 210, 255), (200, 245, 255)], count=12, speed_scale=0.7)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, SpeedItem):
                self.speed_timer = gs.SPEED_BUFF_DURATION
                self._add_score(it.bonus_points)
                self._spawn_burst(it.x + it.width * 0.5, it.y + it.height * 0.5, [(255, 120, 40), (255, 220, 80)], count=12, speed_scale=0.7)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, X2Item):
                self.x2_timer = gs.X2_BUFF_DURATION
                self._add_score(it.bonus_points)
                self._spawn_burst(it.x + it.width * 0.5, it.y + it.height * 0.5, [(185, 95, 255), (240, 175, 255)], count=12, speed_scale=0.7)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, SwordItem):
                self.dino.sword_charges += gs.PLUS_COUNT_SWORD
                self._add_score(it.bonus_points)
                self._spawn_burst(it.x + it.width * 0.5, it.y + it.height * 0.5, [(220, 230, 250), (255, 215, 90)], count=12, speed_scale=0.7)
                play_sound("item_pickup", volume=0.8)
            self.items.remove(it)

    def check_collision(self) -> bool:
        """
        Kiểm tra va chạm pixel-perfect (có cache mask).
        SỬA LỖI P0: trả về True khi va chạm chí mạng (và không xóa list khi đang duyệt).
        """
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
                    self._spawn_burst(obs.x + obs.width * 0.5, obs.y + obs.height * 0.5, [(90, 225, 255), (255, 255, 255)], count=18)
                    self.obstacles.remove(obs)
                    self.shake_timer = 0.22
                    return False
                self.game_over = True
                return True
        return False

    def _finalize_run(self, won: bool = False, timeout: bool = False) -> None:
        """Lưu toàn bộ kỷ lục, xu, thống kê và kiểm tra mở khóa thành tựu đúng 1 lần."""
        if self._result_recorded:
            return
        self._result_recorded = True
        self.game_won = won
        self.ended_by_timeout = timeout

        if won:
            play_sound("victory", volume=0.85)
            self._spawn_burst(self.dino.x + 40, self.dino.y + 30, [(255, 215, 0), (100, 255, 140), (80, 210, 255)], count=32, speed_scale=1.3)
        elif timeout:
            play_sound("score", volume=0.8)
        else:
            self.shake_timer = 0.30
            self.flash_timer = gs.GAME_OVER_FLASH_DURATION
            play_sound("hit", volume=0.75)
            play_sound("gameover", volume=0.85)
            self._spawn_burst(self.dino.x + self.dino.width * 0.5, self.dino.y + self.dino.height * 0.5, PARTICLE_COLORS, count=26, speed_scale=1.1)

        if not self.is_ai_mode:
            is_new, newly = get_profile().record_game_result(
                mode=self.mode,
                score=self.score,
                obstacles_dodged=self.obstacles_dodged,
                coins_earned=self.coins_earned,
            )
            self.is_new_record = is_new
            self.highscore = get_profile().get_highscore(self.mode)
            if newly:
                self.ui.queue_achievements(newly)

    def update(self, action=None, jump_held: bool = False, dt: float = 1.0 / 60.0) -> None:
        """Cập nhật 1 bước mô phỏng chuẩn Delta-Time."""
        dt = max(0.0, min(dt, gs.MAX_DT))

        # Cập nhật hiệu ứng hạt & UI toast kể cả khi vừa thua/thắng
        self.particles = [p for p in self.particles if p.update(dt)]
        self.dust_particles = [p for p in self.dust_particles if p.update(dt)]
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
        if self.flash_timer > 0.0:
            self.flash_timer = max(0.0, self.flash_timer - dt)

        if self.paused or self.show_tutorial:
            return

        if self.countdown_timer > 0.0:
            self.countdown_timer = max(0.0, self.countdown_timer - dt)
            return

        if self.game_over or self.game_won:
            self.ui.update(0.0, dt=dt)
            return

        # Time Attack countdown
        if self.mode == "time_attack":
            self.time_remaining = max(0.0, self.time_remaining - dt)
            if self.time_remaining <= 0.0:
                self.game_over = True
                self._finalize_run(won=False, timeout=True)
                return

        # Xử lý action AI (nếu là AI mode)
        if action is not None:
            j = action[0] if len(action) > 0 else 0
            d = action[1] if len(action) > 1 else 0
            if j > 0.5:
                self.dino.jump()
                self.dino.jump_release()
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

        # Tốc độ tăng dần theo điểm và độ khó
        max_spd = gs.OBSTACLE_SPEED_MAX * (1.2 if self.mode == "endless" else 1.0) * self.difficulty_mult
        base_speed = min(
            (gs.OBSTACLE_SPEED_MIN + (self.score // gs.SPEED_INCREASE_INTERVAL) * gs.SPEED_INCREASE_AMOUNT)
            * self.difficulty_mult,
            max_spd,
        )
        self.game_speed = base_speed * (1.45 if self.speed_timer > 0.0 else 1.0)

        # Cập nhật Dino & bụi chân
        self.dino.update(jump_held=jump_held, dt=dt)
        if self.dino.just_landed:
            for _ in range(5):
                self.dust_particles.append(DustParticle(self.dino.x + 28, self.dino.ground_y - 4))
        elif self.dino.is_on_ground:
            self._dust_accum += dt
            if self._dust_accum >= 0.09:
                self._dust_accum = 0.0
                self.dust_particles.append(DustParticle(self.dino.x + 18, self.dino.ground_y - 4))

        # Cập nhật chướng ngại vật & vật phẩm
        step = dt * gs.REF_FPS
        self.last_obstacle_x -= self.game_speed * step
        self.last_item_x -= self.game_speed * step
        self._spawn_obstacle()
        self._spawn_item()

        for obs in self.obstacles:
            obs.speed = self.game_speed
            obs.update(dt=dt)
            if not obs.passed and (obs.x + obs.width) < self.dino.x:
                obs.passed = True
                self.obstacles_dodged += 1
                self.combo_count += 1
                new_mult = min(gs.COMBO_MAX_MULTIPLIER, 1 + (self.combo_count // gs.COMBO_OBSTACLES_PER_LEVEL))
                if new_mult > self.combo_multiplier:
                    self.combo_multiplier = new_mult
                    self.max_combo = max(self.max_combo, new_mult)
                    play_sound("combo", volume=0.75)
                self._add_score(1 * self.combo_multiplier)

        self.obstacles = [o for o in self.obstacles if not o.is_off_screen()]

        for it in self.items:
            it.speed = self.game_speed
            it.update(dt=dt)
        self.items = [it for it in self.items if not it.is_off_screen()]

        self.ui.update(self.game_speed, dt=dt)
        self.check_items()

        # Kiểm tra chiến thắng chế độ Classic (>= 1500 điểm)
        if self.mode == "classic" and self.score >= gs.CLASSIC_WIN_SCORE:
            self._finalize_run(won=True, timeout=False)
            return

        # Kiểm tra va chạm (đã sửa trả về True!)
        if self.check_collision():
            self._finalize_run(won=False, timeout=False)

    def draw(self, mouse_pos: Optional[tuple[int, int]] = None) -> None:
        shake = (
            (random.randint(-6, 6), random.randint(-5, 5)) if self.shake_timer > 0.0 else (0, 0)
        )
        self.ui.draw_environment(self.screen, bg_index=self._bg_index, shake_offset=shake)

        # Vẽ thực thể & hạt TRƯỚC các lớp overlay Pause / Game Over
        for d in self.dust_particles:
            d.draw(self.screen)
        for it in self.items:
            it.draw(self.screen)
        for obs in self.obstacles:
            obs.draw(self.screen)
        self.dino.draw(self.screen)
        for p in self.particles:
            p.draw(self.screen)

        if self.flash_timer > 0.0:
            self.screen.blit(get_overlay_surface(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, (255, 60, 40, 85)), (0, 0))

        # HUD
        extra = None
        if self.mode == "time_attack":
            mins = int(self.time_remaining) // 60
            secs = int(self.time_remaining) % 60
            extra = f"{t('time')}: {mins:02d}:{secs:02d}"
        elif self.mode == "endless":
            extra = f"{t('speed')}: {self.game_speed:.1f}x"

        self.ui.draw_score(
            self.screen,
            score=self.score,
            highscore=self.highscore,
            coins_run=self.coins_earned,
            combo_mult=self.combo_multiplier,
            extra_line=extra,
        )
        self.ui.draw_buffs(
            self.screen,
            shield_timer=self.shield_timer,
            speed_timer=self.speed_timer,
            x2_timer=self.x2_timer,
            sword_charges=self.dino.sword_charges,
        )
        self.ui.draw_pause_button(self.screen, mouse_pos=mouse_pos)
        self.ui.draw_milestone_and_toasts(self.screen)

        if not self.paused and not self.game_over and not self.game_won and not self.show_tutorial:
            self.touch.draw(self.screen, sword_charges=self.dino.sword_charges)

        # Overlays luôn vẽ sau cùng
        if self.show_tutorial:
            self.ui.draw_tutorial_overlay(self.screen, mouse_pos=mouse_pos)
        elif self.countdown_timer > 0.0:
            self.ui.draw_countdown(self.screen, self.countdown_timer)
        elif self.paused:
            self.ui.draw_pause_menu(self.screen, mouse_pos=mouse_pos)
        elif self.game_won:
            self.ui.draw_game_over(
                self.screen,
                score=self.score,
                highscore=self.highscore,
                is_new_record=self.is_new_record,
                title_text=t("victory"),
                title_color=GO_RED,
                stats_rows=[
                    (t("score"), str(self.score)),
                    (t("best"), str(max(self.highscore, self.score))),
                    (t("obstacles_dodged"), str(self.obstacles_dodged)),
                    (t("coins_earned"), f"+{self.coins_earned}"),
                    (t("max_combo"), f"x{self.max_combo}"),
                ],
                mouse_pos=mouse_pos,
            )
        elif self.game_over:
            title_txt = t("times_up") if self.ended_by_timeout else t("game_over")
            title_col = GO_RED if self.ended_by_timeout else GO_DANGER
            self.ui.draw_game_over(
                self.screen,
                score=self.score,
                highscore=self.highscore,
                is_new_record=self.is_new_record,
                title_text=title_txt,
                title_color=title_col,
                stats_rows=[
                    (t("score"), str(self.score)),
                    (t("best"), str(max(self.highscore, self.score))),
                    (t("obstacles_dodged"), str(self.obstacles_dodged)),
                    (t("coins_earned"), f"+{self.coins_earned}"),
                    (t("max_combo"), f"x{self.max_combo}"),
                ],
                mouse_pos=mouse_pos,
            )

    async def run_human_mode(self) -> str:
        """Vòng lặp chơi đơn (Classic / Endless / Time Attack) chuẩn async tương thích Pygbag."""
        self.reset()
        running = True

        while running:
            dt = min(self.clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
            self.touch.reset_frame_flags()
            mouse_pos = get_virtual_mouse_pos()

            for event in pygame.event.get():
                if self.dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    return "quit_app"

                # Tutorial lần đầu
                if self.show_tutorial:
                    dismiss = False
                    if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE):
                        dismiss = True
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        pos = map_event_pos(event.pos)
                        if self.ui.tutorial_btn_rect.collidepoint(pos):
                            dismiss = True
                    elif event.type == pygame.FINGERDOWN:
                        dismiss = True
                    if dismiss:
                        self.show_tutorial = False
                        s = get_settings()
                        s.tutorial_seen = True
                        s.save()
                        play_sound("menu_click", volume=0.7)
                    continue

                # Đang Pause
                if self.paused:
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                            self.paused = False
                            play_sound("pause", volume=0.6)
                        elif event.key == pygame.K_r:
                            self.reset()
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        action = self.ui.hit_test_pause(map_event_pos(event.pos))
                        if action == "resume":
                            self.paused = False
                            play_sound("menu_click", volume=0.7)
                        elif action == "restart":
                            play_sound("menu_click", volume=0.7)
                            self.reset()
                        elif action == "menu":
                            play_sound("menu_click", volume=0.7)
                            return "menu"
                    elif event.type == pygame.FINGERDOWN:
                        action = self.ui.hit_test_pause(self.dm.finger_to_virtual(event.x, event.y))
                        if action == "resume":
                            self.paused = False
                        elif action == "restart":
                            self.reset()
                        elif action == "menu":
                            return "menu"
                    continue

                # Đang Game Over / Victory
                if self.game_over or self.game_won:
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_r, pygame.K_SPACE, pygame.K_RETURN):
                            play_sound("menu_click", volume=0.7)
                            self.reset()
                        elif event.key == pygame.K_ESCAPE:
                            play_sound("menu_click", volume=0.7)
                            return "menu"
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        action = self.ui.hit_test_gameover(map_event_pos(event.pos))
                        if action == "restart":
                            play_sound("menu_click", volume=0.7)
                            self.reset()
                        elif action == "menu":
                            play_sound("menu_click", volume=0.7)
                            return "menu"
                    elif event.type == pygame.FINGERDOWN:
                        action = self.ui.hit_test_gameover(self.dm.finger_to_virtual(event.x, event.y))
                        if action == "restart":
                            self.reset()
                        elif action == "menu":
                            return "menu"
                    continue

                # Đang chơi bình thường: kiểm tra nút Pause trước
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = map_event_pos(event.pos)
                    if self.ui.is_pause_button_clicked(pos):
                        self.paused = True
                        self.touch.clear_all()
                        play_sound("pause", volume=0.7)
                        continue
                elif event.type == pygame.FINGERDOWN:
                    pos = self.dm.finger_to_virtual(event.x, event.y)
                    if self.ui.is_pause_button_clicked(pos):
                        self.paused = True
                        self.touch.clear_all()
                        play_sound("pause", volume=0.7)
                        continue

                # Điều khiển cảm ứng
                if self.touch.handle_event(event, sword_charges=self.dino.sword_charges):
                    continue

                # Điều khiển bàn phím đầy đủ (Space/↑/W nhảy, ↓/S cúi, T chém kiếm, P/ESC tạm dừng)
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        self.dino.jump_press()
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.dino.duck(True)
                    elif event.key == pygame.K_t:
                        self.try_sword_slash()
                    elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                        self.paused = True
                        self.touch.clear_all()
                        play_sound("pause", volume=0.7)
                elif event.type == pygame.KEYUP:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        self.dino.jump_release()
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.dino.duck(False)

            # Áp dụng sự kiện từ nút cảm ứng
            if not self.paused and not self.game_over and not self.game_won and not self.show_tutorial:
                if self.touch.jump_just_pressed:
                    self.dino.jump_press()
                if self.touch.jump_just_released:
                    self.dino.jump_release()
                if self.touch.duck_state_changed:
                    self.dino.duck(self.touch.is_ducking)
                if self.touch.sword_just_pressed:
                    self.try_sword_slash()

            keys = pygame.key.get_pressed()
            jump_held = bool(
                keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w] or self.touch.is_jumping_held
            )

            self.update(jump_held=jump_held, dt=dt)
            self.draw(mouse_pos=mouse_pos)
            present_frame()
            await asyncio.sleep(0)

        return "menu"

    # ==================== PVE (PLAYER VS AI) ====================
    async def run_pve_mode(self, ai_type: str = "hybrid") -> str:
        """Thi đấu chia đôi màn hình Người chơi vs AI (dùng AIOpponent JSON thuần Python)."""
        settings = get_settings()
        diff_mult = settings.get_difficulty_multiplier()
        ai_label = f"{t('ai_label')} ({ai_type.upper()})"

        def _create_match():
            p_lane = LaneGame(0, "human", label=t("player"), dino_folder=settings.skin_dino, collect_data=True, difficulty_mult=diff_mult)
            a_lane = LaneGame(1, "ai", label=ai_label, dino_folder="ai_dino", collect_data=False, difficulty_mult=diff_mult)
            opp = AIOpponent(ai_type=ai_type, difficulty=settings.ai_difficulty)
            return p_lane, a_lane, opp

        player_lane, ai_lane, ai_opponent = _create_match()
        ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
        touch = TouchControlsOverlay(show_sword=True)
        countdown = gs.COUNTDOWN_DURATION
        paused = False
        result_recorded = False
        match_over = False
        winner_title = ""
        winner_col = GO_RED
        is_new_rec = False

        while True:
            dt = min(self.clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
            touch.reset_frame_flags()
            mouse_pos = get_virtual_mouse_pos()

            for event in pygame.event.get():
                if self.dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    player_lane.flush_collected_data()
                    return "quit_app"

                if paused:
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                            paused = False
                            play_sound("pause", volume=0.6)
                        elif event.key == pygame.K_r:
                            player_lane.flush_collected_data()
                            player_lane, ai_lane, ai_opponent = _create_match()
                            countdown, paused, result_recorded, match_over = gs.COUNTDOWN_DURATION, False, False, False
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        act = ui.hit_test_pause(map_event_pos(event.pos))
                        if act == "resume":
                            paused = False
                        elif act == "restart":
                            player_lane.flush_collected_data()
                            player_lane, ai_lane, ai_opponent = _create_match()
                            countdown, paused, result_recorded, match_over = gs.COUNTDOWN_DURATION, False, False, False
                        elif act == "menu":
                            player_lane.flush_collected_data()
                            return "menu"
                    continue

                if match_over:
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_r, pygame.K_SPACE, pygame.K_RETURN):
                            play_sound("menu_click", volume=0.7)
                            player_lane, ai_lane, ai_opponent = _create_match()
                            countdown, result_recorded, match_over = gs.COUNTDOWN_DURATION, False, False
                        elif event.key == pygame.K_ESCAPE:
                            play_sound("menu_click", volume=0.7)
                            return "menu"
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        act = ui.hit_test_gameover(map_event_pos(event.pos))
                        if act == "restart":
                            play_sound("menu_click", volume=0.7)
                            player_lane, ai_lane, ai_opponent = _create_match()
                            countdown, result_recorded, match_over = gs.COUNTDOWN_DURATION, False, False
                        elif act == "menu":
                            play_sound("menu_click", volume=0.7)
                            return "menu"
                    continue

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if ui.is_pause_button_clicked(map_event_pos(event.pos)):
                        paused = True
                        touch.clear_all()
                        play_sound("pause", volume=0.7)
                        continue

                if touch.handle_event(event, sword_charges=player_lane.dino.sword_charges):
                    continue

                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        player_lane.dino.jump_press()
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        player_lane.dino.duck(True)
                    elif event.key == pygame.K_t:
                        player_lane.try_sword_slash()
                    elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                        paused = True
                        touch.clear_all()
                        play_sound("pause", volume=0.7)
                elif event.type == pygame.KEYUP:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        player_lane.dino.jump_release()
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        player_lane.dino.duck(False)

            if not paused and not match_over:
                if touch.jump_just_pressed:
                    player_lane.dino.jump_press()
                if touch.jump_just_released:
                    player_lane.dino.jump_release()
                if touch.duck_state_changed:
                    player_lane.dino.duck(touch.is_ducking)
                if touch.sword_just_pressed:
                    player_lane.try_sword_slash()

                if countdown > 0.0:
                    countdown = max(0.0, countdown - dt)
                else:
                    keys = pygame.key.get_pressed()
                    p_jump_held = bool(keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w] or touch.is_jumping_held)
                    player_lane.update(jump_held=p_jump_held, dt=dt)

                    if not ai_lane.game_over:
                        ai_act = ai_opponent.predict(
                            ai_lane.dino, ai_lane.obstacles, ai_lane.game_speed, ground_y=ai_lane.dino.ground_y, dt=dt
                        )
                        # AI chủ động dùng kiếm nếu chướng ngại vật quá sát
                        if ai_lane.dino.sword_charges > 0:
                            for obs in ai_lane.obstacles:
                                if 0 < (obs.x - (ai_lane.dino.x + ai_lane.dino.width)) < 110:
                                    ai_lane.try_sword_slash()
                                    break
                        ai_lane.update(action=ai_act, jump_held=False, dt=dt)

                    if player_lane.game_over and ai_lane.game_over:
                        match_over = True
                        if not result_recorded:
                            result_recorded = True
                            samples_saved = player_lane.flush_collected_data()
                            if player_lane.score > ai_lane.score:
                                winner_title, winner_col, won_pve = t("you_win"), GO_GREEN, True
                                play_sound("victory", volume=0.85)
                            elif ai_lane.score > player_lane.score:
                                winner_title, winner_col, won_pve = t("ai_wins"), GO_DANGER, False
                                play_sound("gameover", volume=0.8)
                            else:
                                winner_title, winner_col, won_pve = t("draw"), GO_RED, None
                                play_sound("score", volume=0.75)
                            profile = get_profile()
                            profile.update_highscore("ai", ai_lane.score)
                            is_new_rec, newly = profile.record_game_result(
                                mode="pve",
                                score=player_lane.score,
                                obstacles_dodged=player_lane.obstacles_dodged,
                                coins_earned=player_lane.coins_earned + (10 if won_pve else 0),
                                won_pve=won_pve,
                                training_samples_added=samples_saved,
                            )
                            if newly:
                                ui.queue_achievements(newly)

            ui.update(0.0, dt=dt)

            # Vẽ đúng 358 + 4 + 358 = 720px không bị cắt đáy
            player_lane.draw(self.screen, 0)
            pygame.draw.rect(self.screen, (255, 215, 70), (0, LANE_HEIGHT, gs.SCREEN_WIDTH, gs.LANE_DIVIDER_HEIGHT))
            ai_lane.draw(self.screen, LANE_HEIGHT + gs.LANE_DIVIDER_HEIGHT)
            ui.draw_pause_button(self.screen, mouse_pos=mouse_pos)
            ui.draw_milestone_and_toasts(self.screen)

            if not paused and not match_over:
                touch.draw(self.screen, sword_charges=player_lane.dino.sword_charges)
            if countdown > 0.0:
                ui.draw_countdown(self.screen, countdown)
            elif paused:
                ui.draw_pause_menu(self.screen, mouse_pos=mouse_pos)
            elif match_over:
                ui.draw_game_over(
                    self.screen,
                    score=player_lane.score,
                    highscore=get_profile().get_highscore("pve"),
                    is_new_record=is_new_rec,
                    title_text=winner_title,
                    title_color=winner_col,
                    stats_rows=[
                        (t("player"), str(player_lane.score)),
                        (ai_label, str(ai_lane.score)),
                        (t("coins_earned"), f"+{player_lane.coins_earned}"),
                    ],
                    mouse_pos=mouse_pos,
                )

            present_frame()
            await asyncio.sleep(0)

    # ==================== PVP (2 PLAYERS LOCAL) ====================
    async def run_pvp_mode(self) -> str:
        """Thi đấu 2 người trên cùng máy: P1 (Space/↑/↓/T) vs P2 (W/S/F)."""
        settings = get_settings()
        diff_mult = settings.get_difficulty_multiplier()
        p1_skin = settings.skin_dino
        p2_skin = "dino2" if p1_skin != "dino2" else "dino3"

        def _create_pvp():
            l1 = LaneGame(0, "human", label=f"{t('player_1')} (↑/↓/T)", dino_folder=p1_skin, difficulty_mult=diff_mult)
            l2 = LaneGame(1, "human", label=f"{t('player_2')} (W/S/F)", dino_folder=p2_skin, difficulty_mult=diff_mult)
            return l1, l2

        lane1, lane2 = _create_pvp()
        ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
        countdown = gs.COUNTDOWN_DURATION
        paused = False
        match_over = False
        winner_title = ""
        winner_col = GO_RED

        while True:
            dt = min(self.clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
            mouse_pos = get_virtual_mouse_pos()

            for event in pygame.event.get():
                if self.dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    return "quit_app"

                if paused:
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                            paused = False
                            play_sound("pause", volume=0.6)
                        elif event.key == pygame.K_r:
                            lane1, lane2 = _create_pvp()
                            countdown, paused, match_over = gs.COUNTDOWN_DURATION, False, False
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        act = ui.hit_test_pause(map_event_pos(event.pos))
                        if act == "resume":
                            paused = False
                        elif act == "restart":
                            lane1, lane2 = _create_pvp()
                            countdown, paused, match_over = gs.COUNTDOWN_DURATION, False, False
                        elif act == "menu":
                            return "menu"
                    continue

                if match_over:
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_r, pygame.K_RETURN):
                            play_sound("menu_click", volume=0.7)
                            lane1, lane2 = _create_pvp()
                            countdown, match_over = gs.COUNTDOWN_DURATION, False
                        elif event.key == pygame.K_ESCAPE:
                            play_sound("menu_click", volume=0.7)
                            return "menu"
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        act = ui.hit_test_gameover(map_event_pos(event.pos))
                        if act == "restart":
                            lane1, lane2 = _create_pvp()
                            countdown, match_over = gs.COUNTDOWN_DURATION, False
                        elif act == "menu":
                            return "menu"
                    continue

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if ui.is_pause_button_clicked(map_event_pos(event.pos)):
                        paused = True
                        play_sound("pause", volume=0.7)
                        continue

                if event.type == pygame.KEYDOWN:
                    # Player 1: Space / UP / DOWN / T
                    if event.key in (pygame.K_SPACE, pygame.K_UP):
                        lane1.dino.jump_press()
                    elif event.key == pygame.K_DOWN:
                        lane1.dino.duck(True)
                    elif event.key == pygame.K_t:
                        lane1.try_sword_slash()
                    # Player 2: W / S / F
                    elif event.key == pygame.K_w:
                        lane2.dino.jump_press()
                    elif event.key == pygame.K_s:
                        lane2.dino.duck(True)
                    elif event.key == pygame.K_f:
                        lane2.try_sword_slash()
                    elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                        paused = True
                        play_sound("pause", volume=0.7)
                elif event.type == pygame.KEYUP:
                    if event.key in (pygame.K_SPACE, pygame.K_UP):
                        lane1.dino.jump_release()
                    elif event.key == pygame.K_DOWN:
                        lane1.dino.duck(False)
                    elif event.key == pygame.K_w:
                        lane2.dino.jump_release()
                    elif event.key == pygame.K_s:
                        lane2.dino.duck(False)

            if not paused and not match_over:
                if countdown > 0.0:
                    countdown = max(0.0, countdown - dt)
                else:
                    keys = pygame.key.get_pressed()
                    lane1.update(jump_held=bool(keys[pygame.K_SPACE] or keys[pygame.K_UP]), dt=dt)
                    lane2.update(jump_held=bool(keys[pygame.K_w]), dt=dt)
                    if lane1.game_over and lane2.game_over:
                        match_over = True
                        if lane1.score > lane2.score:
                            winner_title, winner_col = t("p1_wins"), GO_GREEN
                        elif lane2.score > lane1.score:
                            winner_title, winner_col = t("p2_wins"), (80, 200, 255)
                        else:
                            winner_title, winner_col = t("draw"), GO_RED
                        play_sound("victory", volume=0.8)

            lane1.draw(self.screen, 0)
            pygame.draw.rect(self.screen, (255, 215, 70), (0, LANE_HEIGHT, gs.SCREEN_WIDTH, gs.LANE_DIVIDER_HEIGHT))
            lane2.draw(self.screen, LANE_HEIGHT + gs.LANE_DIVIDER_HEIGHT)
            ui.draw_pause_button(self.screen, mouse_pos=mouse_pos)

            if countdown > 0.0:
                ui.draw_countdown(self.screen, countdown)
            elif paused:
                ui.draw_pause_menu(self.screen, mouse_pos=mouse_pos)
            elif match_over:
                ui.draw_game_over(
                    self.screen,
                    score=max(lane1.score, lane2.score),
                    highscore=max(lane1.score, lane2.score),
                    is_new_record=False,
                    title_text=winner_title,
                    title_color=winner_col,
                    stats_rows=[
                        (t("player_1"), str(lane1.score)),
                        (t("player_2"), str(lane2.score)),
                    ],
                    mouse_pos=mouse_pos,
                )

            present_frame()
            await asyncio.sleep(0)
