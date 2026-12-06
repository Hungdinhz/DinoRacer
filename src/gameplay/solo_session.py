"""
Solo Game Session - Quản lý vòng lặp, vật lý, va chạm, vật phẩm, biome auto-cycle
và điểm số cho 3 chế độ chơi đơn: Classic, Endless và Time Attack.
"""
from __future__ import annotations

import asyncio
import random
from typing import Optional

import pygame

import config.settings as gs
from config.maps import get_map_config, get_next_cycle_map
from src.core.display import get_display_manager, get_virtual_mouse_pos, map_event_pos, present_frame
from src.core.i18n import t
from src.core.resources import play_sound
from src.core.storage import get_profile, get_settings
from src.core.utils import GO_DANGER, GO_RED, PARTICLE_COLORS, get_overlay_surface
from src.entities.dino import Dino
from src.entities.hazards import (
    BiomeHazard,
    BouncePad,
    ElevatedPlatform,
    IceBoostPad,
    LowGravityZone,
    QuicksandZone,
    VoidPortal,
    WindGustController,
    spawn_biome_hazard,
)
from src.entities.items import (
    Coin,
    CounterOrbItem,
    DoubleJumpItem,
    EnergyOrbItem,
    FeverStarItem,
    HeartItem,
    MagnetItem,
    MysteryChestItem,
    Shield,
    SlowMoItem,
    SpeedItem,
    SwordItem,
    X2Item,
    choose_weighted_powerup,
    create_powerup_by_kind,
)
from src.entities.obstacle import (
    Bird,
    compute_safe_obstacle_gap,
    create_obstacle,
    item_rect_conflicts_with_obstacles,
    obstacle_conflicts_with_items,
)
from src.entities.particles import DustParticle, FloatingText, Particle
from src.entities.projectiles import HeroProjectile
from src.gameplay.skills import FeverController, SkillController
from src.ui import UILayer
from src.ui.touch import TouchControlsOverlay


class SoloGameSession:
    """Phiên chơi đơn chuẩn Delta-Time & Async cho Classic, Endless và Time Attack."""

    def __init__(
        self,
        screen: pygame.Surface,
        is_ai_mode: bool = False,
        mode: str = "classic",
        time_limit: Optional[float] = None,
        map_id: Optional[str] = None,
    ) -> None:
        self.screen = screen
        self.is_ai_mode = is_ai_mode
        self.mode = mode  # 'classic' | 'endless' | 'time_attack'
        self.time_limit = time_limit
        self._explicit_map_id = map_id
        self.clock = pygame.time.Clock()
        self.dm = get_display_manager()
        self.ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
        self.touch = TouchControlsOverlay(show_sword=True)

        self.reset()

    def reset(self) -> None:
        settings = get_settings()
        profile = get_profile()

        raw_map = (
            self._explicit_map_id
            if self._explicit_map_id is not None
            else getattr(settings, "selected_map", "valley")
        )
        self.biome_cycle_enabled: bool = raw_map == "cycle"
        self.map_id: str = "valley" if self.biome_cycle_enabled else get_map_config(raw_map).id
        self.map_cfg = get_map_config(self.map_id)
        self._next_biome_score: int = gs.ENDLESS_BIOME_CYCLE_STEP
        self.maps_visited: set[str] = {self.map_id}

        self.difficulty_mult = settings.get_difficulty_multiplier()
        skin = "ai_dino" if self.is_ai_mode else settings.skin_dino
        self.dino = Dino(x=gs.DINO_X, folder=skin, ground_y=gs.GROUND_Y, silent=self.is_ai_mode)
        self.dino.apply_map_physics(self.map_cfg)
        self.dino.sword_charges += int(self.dino.passive.get("start_swords", 0))

        self.obstacles: list = []
        self.items: list = []
        self.hazards: list[BiomeHazard] = []
        self.hero_projectiles: list[HeroProjectile] = []
        self.particles: list[Particle] = []
        self.dust_particles: list[DustParticle] = []
        self.floating_texts: list[FloatingText] = []

        # Permanent Workshop Upgrades (Lv.0 -> Lv.5)
        self._upg_skill_charge_mult: float = 1.0 + 0.12 * profile.get_upgrade_level("skill_charge")
        self._upg_boss_dmg_mult: float = 1.0 + 0.15 * profile.get_upgrade_level("boss_damage")
        self._upg_buff_dur_mult: float = 1.0 + 0.10 * profile.get_upgrade_level("buff_duration")
        self._upg_passive_magnet: float = 32.0 * profile.get_upgrade_level("coin_magnet")
        self._upg_coin_bonus_mult: float = 1.0 + 0.10 * profile.get_upgrade_level("coin_bonus")

        self.skill = SkillController(
            skin,
            charge_mult=self._upg_skill_charge_mult,
            boss_dmg_mult=self._upg_boss_dmg_mult,
        )
        self.fever = FeverController()
        self.wind_gust = WindGustController()
        self.hazards_enabled: bool = not self.is_ai_mode
        self.hazard_spawn_rate: float = 0.34
        self.distance_traveled: float = 0.0
        self.elapsed_time: float = 0.0
        self._ice_boost_timer: float = 0.0
        self._quicksand_slow: bool = False
        self.last_hazard_x: float = float(gs.SCREEN_WIDTH + 600)
        self.next_hazard_distance: float = 1050.0
        self._rng = random.Random()
        self._speed_scale_override: float = 1.0
        self._aerial_bias: float = 0.30
        self._gap_mult: float = 1.0
        self._coin_rate_mult: float = 1.0
        self._powerup_bias: tuple[str, ...] = ()

        self.score: int = gs.INITIAL_SCORE
        self.highscore: int = profile.get_highscore(self.mode)
        self.is_new_record: bool = False
        self.obstacles_dodged: int = 0
        self.aerials_dodged: int = 0
        self.obstacles_destroyed: int = 0
        self.coins_earned: int = 0
        self.chests_opened: int = 0
        self.double_jumps_used: int = 0
        self.combo_count: int = 0
        self.combo_multiplier: int = 1
        self.max_combo: int = 1
        self._last_milestone: int = 0

        self.game_speed: float = gs.OBSTACLE_SPEED_MIN * self.difficulty_mult * self.map_cfg.speed_mult
        self.game_over: bool = False
        self.game_won: bool = False
        self.ended_by_timeout: bool = False
        self.paused: bool = False
        self._result_recorded: bool = False

        if self.mode == "time_attack":
            limit = (
                self.time_limit
                if self.time_limit is not None
                else gs.TIME_ATTACK_LIMITS.get(settings.difficulty, 90.0)
            )
            self.time_remaining: float = float(limit)
            self.countdown_timer: float = gs.COUNTDOWN_DURATION
        else:
            self.time_remaining = 0.0
            self.countdown_timer = 0.0

        self.show_tutorial: bool = (not self.is_ai_mode) and (not settings.tutorial_seen)

        self.next_spawn_distance: float = 520.0
        self.last_obstacle_x: float = float(gs.SCREEN_WIDTH + 120)
        self.last_coin_x: float = float(gs.SCREEN_WIDTH + 220)
        self.next_coin_distance: float = random.uniform(gs.COIN_SPAWN_MIN_DIST, gs.COIN_SPAWN_MAX_DIST)
        self.last_powerup_x: float = float(gs.SCREEN_WIDTH + 480)
        self.next_powerup_distance: float = random.uniform(
            gs.POWERUP_SPAWN_MIN_DIST, gs.POWERUP_SPAWN_MAX_DIST
        )
        self.powerup_cooldown: float = gs.POWERUP_MIN_COOLDOWN_SEC

        self.shield_timer: float = 0.0
        self.speed_timer: float = 0.0
        self.x2_timer: float = 0.0
        self.magnet_timer: float = 0.0
        self.slowmo_timer: float = 0.0
        self._slowmo_pending: float = 0.0
        self.double_jump_timer: float = 0.0
        self.shake_timer: float = 0.0
        self.flash_timer: float = 0.0
        self._dust_accum: float = 0.0
        self._bg_index: int = 1 if self.mode == "classic" else (3 if self.mode == "endless" else 5)

        self.touch.clear_all()
        self.ui.reset_scroll()

    def _spawn_burst(
        self,
        x: float,
        y: float,
        colors: list[tuple[int, int, int]],
        count: int = 16,
        speed_scale: float = 1.0,
    ) -> None:
        for _ in range(count):
            self.particles.append(Particle(x, y, random.choice(colors), speed_scale=speed_scale))

    def _spawn_obstacle(self) -> None:
        rightmost_obs = max(self.obstacles, key=lambda o: o.x, default=None)
        rightmost_x = rightmost_obs.x if rightmost_obs is not None else self.last_obstacle_x
        if rightmost_x > gs.SCREEN_WIDTH - self.next_spawn_distance:
            return

        spawn_x = float(gs.SCREEN_WIDTH + 50)
        obs = create_obstacle(
            spawn_x,
            self.game_speed,
            ground_y=gs.GROUND_Y,
            silent=self.is_ai_mode,
            map_id=self.map_id,
            aerial_bias=self._aerial_bias,
        )

        if obstacle_conflicts_with_items(obs.x, obs.y, obs.width, obs.height, self.items):
            return
        for hz in self.hazards:
            if hz.kind in ("bounce_pad", "lava_pit", "timed_laser", "void_portal", "quicksand"):
                if (obs.x + obs.width + 95) > hz.x and (obs.x - 95) < (hz.x + hz.width):
                    return

        self.obstacles.append(obs)
        self.last_obstacle_x = obs.x
        is_aerial = getattr(obs, "role", "ground") == "aerial" or isinstance(obs, Bird)
        min_gap, max_gap = compute_safe_obstacle_gap(self.game_speed, prev_was_bird=is_aerial)
        if getattr(obs, "speed_mult", 1.0) > 1.0:
            min_gap += 45.0
            max_gap += 45.0
        gap_m = max(0.85, float(self._gap_mult))
        self.next_spawn_distance = random.uniform(min_gap * gap_m, max_gap * gap_m)

    def _spawn_hazard(self) -> None:
        """Sinh cơ chế địa hình/bẫy tương tác đặc trưng theo từng bản đồ."""
        if not self.hazards_enabled or self.hazard_spawn_rate <= 0.0:
            return
        if self.last_hazard_x > gs.SCREEN_WIDTH - self.next_hazard_distance:
            return
        spawn_x = float(gs.SCREEN_WIDTH + 140)
        # Tránh đè lên chướng ngại vật đang có ngay vùng sinh
        for obs in self.obstacles:
            if (spawn_x + 280) > obs.x and (spawn_x - 100) < (obs.x + obs.width):
                return

        if self._rng.random() <= self.hazard_spawn_rate:
            new_hazards, coin_coords = spawn_biome_hazard(
                self.map_id, spawn_x, self.game_speed, ground_y=gs.GROUND_Y, rng=self._rng
            )
            if new_hazards:
                self.hazards.extend(new_hazards)
                candidates = [
                    Coin(cx, self.game_speed, ground_y=gs.GROUND_Y, y_offset=cy)
                    for cx, cy in coin_coords
                ]
                if candidates and all(
                    not item_rect_conflicts_with_obstacles(c.get_rect(), self.obstacles, pad_x=80, pad_y=36)
                    for c in candidates
                ):
                    self.items.extend(candidates)
                self.last_hazard_x = spawn_x + 260.0
                self.next_hazard_distance = self._rng.uniform(760.0, 1280.0)
                return
        self.last_hazard_x = spawn_x
        self.next_hazard_distance = self._rng.uniform(420.0, 680.0)

    def _spawn_item(self) -> None:
        if self.last_coin_x <= gs.SCREEN_WIDTH - self.next_coin_distance:
            spawn_x = float(gs.SCREEN_WIDTH + 70)
            count = random.randint(gs.COIN_CHAIN_MIN, gs.COIN_CHAIN_MAX)
            arc_mode = random.random() < 0.45
            candidates = []
            all_clear = True
            for i in range(count):
                cx = spawn_x + i * gs.COIN_CHAIN_SPACING
                if arc_mode and count > 1:
                    t_norm = i / (count - 1)
                    y_off = 4.0 * t_norm * (1.0 - t_norm) * 86.0
                else:
                    y_off = 0.0
                c = Coin(cx, self.game_speed, ground_y=gs.GROUND_Y, y_offset=y_off)
                if item_rect_conflicts_with_obstacles(c.get_rect(), self.obstacles, pad_x=64, pad_y=32):
                    all_clear = False
                    break
                candidates.append(c)

            if all_clear and candidates:
                self.items.extend(candidates)
                self.last_coin_x = spawn_x + count * gs.COIN_CHAIN_SPACING
                c_mult = max(0.5, float(self._coin_rate_mult))
                self.next_coin_distance = random.uniform(
                    gs.COIN_SPAWN_MIN_DIST / c_mult, gs.COIN_SPAWN_MAX_DIST / c_mult
                )

        if self.powerup_cooldown <= 0.0 and self.last_powerup_x <= gs.SCREEN_WIDTH - self.next_powerup_distance:
            spawn_x = float(gs.SCREEN_WIDTH + 90)
            if self._powerup_bias and random.random() < 0.68:
                kind = random.choice(self._powerup_bias)
            else:
                kind = choose_weighted_powerup()
            candidate = create_powerup_by_kind(kind, spawn_x, self.game_speed, ground_y=gs.GROUND_Y)
            obs_conflict = item_rect_conflicts_with_obstacles(
                candidate.get_rect(), self.obstacles, pad_x=75, pad_y=36
            )
            item_conflict = any(
                candidate.get_rect().inflate(80, 40).colliderect(it.get_rect()) for it in self.items
            )
            if not obs_conflict and not item_conflict:
                self.items.append(candidate)
                self.last_powerup_x = spawn_x
                p_scale = 0.66 if self._powerup_bias else 1.0
                self.next_powerup_distance = random.uniform(
                    gs.POWERUP_SPAWN_MIN_DIST * p_scale, gs.POWERUP_SPAWN_MAX_DIST * p_scale
                )
                self.powerup_cooldown = gs.POWERUP_MIN_COOLDOWN_SEC * (0.62 if self._powerup_bias else 1.0)

    def _apply_active_sword_slash(self) -> bool:
        """Quét phá hủy mọi chướng ngại vật chạm vệt kiếm trong suốt thời gian hoạt ảnh chém."""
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
                self._spawn_burst(
                    obs.x + obs.width * 0.5,
                    obs.y + obs.height * 0.5,
                    [(255, 220, 90), (255, 140, 50), (255, 255, 255)],
                    count=14,
                )
                self.obstacles.remove(obs)
                self.obstacles_dodged += 1
                self.obstacles_destroyed += 1
                self._add_score(2)
            self.shake_timer = 0.16
            return True
        return False

    def try_sword_slash(self) -> bool:
        """Kích hoạt chém kiếm (tốn 1 lượt kiếm và chém xuyên suốt toàn bộ hoạt ảnh)."""
        if self.game_over or self.game_won or self.paused or self.dino.sword_charges <= 0:
            return False
        self.dino.sword_charges -= 1
        self.dino.start_sword_slash()
        play_sound("sword_slash", volume=0.85)
        return self._apply_active_sword_slash()

    def try_activate_skill(self) -> bool:
        """Kích hoạt Kỹ Năng Chủ Động (Q / E / Shift / Touch SKILL) khi thanh Năng Lượng đầy 100%."""
        if self.game_over or self.game_won or self.paused or self.show_tutorial:
            return False
        ok, spawned = self.skill.activate(self.dino)
        if not ok:
            return False
        if spawned:
            self.hero_projectiles.extend(spawned)
        self.shake_timer = max(self.shake_timer, 0.22)
        self._spawn_burst(
            self.dino.x + self.dino.width * 0.5,
            self.dino.y + self.dino.height * 0.5,
            [self.skill.skill_color, (255, 255, 255)],
            count=24,
            speed_scale=1.25,
        )
        skill_label = t(self.skill.meta.get("skill_name_key", "skill_primal_roar"))
        self.floating_texts.append(
            FloatingText(self.dino.x - 10, self.dino.y - 36, f"{skill_label}!", self.skill.skill_color)
        )
        return True

    def _on_counter_orb_collected(self, ix: float, iy: float) -> None:
        """Hook cho Story Boss Arena: bắn Lõi Phản Công truy đuổi Boss."""
        self.skill.add_energy(20.0)
        self._add_score(10)

    def _on_heart_collected(self, ix: float, iy: float) -> None:
        """Hook cho Story Mode: hồi +1 Tim (ở Solo thưởng +15 điểm & nạp Skill)."""
        self._add_score(15)
        self.skill.add_energy(20.0)
        self.floating_texts.append(FloatingText(ix - 30, iy - 24, "+15 PTS", (255, 110, 140)))

    def _on_lethal_hit(self, source_obj=None) -> bool:
        """Trả về True nếu trận đấu kết thúc ngay (Solo), False nếu còn sống (Story còn Tim)."""
        self.game_over = True
        return True

    def _update_hazards(self, dt: float) -> None:
        """Cập nhật toàn bộ cơ chế địa hình/bẫy của 6 bản đồ & tương tác với nhân vật."""
        self.wind_gust.update(dt, enabled=(self.map_id == "desert"))
        if self._ice_boost_timer > 0.0:
            self._ice_boost_timer = max(0.0, self._ice_boost_timer - dt)

        self._quicksand_slow = False
        in_low_grav = False
        support_y: int | None = None
        dino_rect = self.dino.get_rect()
        dino_feet_y = self.dino.y + self.dino.height

        for hz in list(self.hazards):
            hz.speed = self.game_speed
            hz.update(dt)
            hr = hz.get_rect()

            if isinstance(hz, ElevatedPlatform):
                # Cho phép đáp & chạy lên bệ đá / đường ray trên cao!
                horiz_overlap = (dino_rect.right > hr.left + 8) and (dino_rect.left < hr.right - 8)
                if horiz_overlap and self.dino.vel_y >= 0.0 and (dino_feet_y <= hr.top + 26) and (dino_feet_y >= hr.top - 18):
                    if support_y is None or hr.top < support_y:
                        support_y = hr.top
            elif isinstance(hz, BouncePad):
                if not hz.triggered and dino_rect.colliderect(hr) and self.dino.vel_y >= -2.0:
                    hz.trigger_bounce()
                    self.dino.bounce(gs.JUMP_VELOCITY * 1.48)
                    play_sound("bounce_pad", volume=0.8)
                    self._spawn_burst(
                        hz.x + hz.width * 0.5, hz.y + 8,
                        [(255, 95, 110), (255, 230, 120), (255, 255, 255)], count=14, speed_scale=0.9,
                    )
                    self.floating_texts.append(FloatingText(hz.x - 10, hz.y - 24, "BOUNCE!", (255, 215, 95)))
            elif isinstance(hz, QuicksandZone):
                if self.dino.is_on_ground and dino_rect.colliderect(hr.inflate(0, 10)):
                    self._quicksand_slow = True
            elif isinstance(hz, IceBoostPad):
                if not hz.triggered and dino_rect.colliderect(hr.inflate(0, 8)):
                    hz.triggered = True
                    self._ice_boost_timer = 1.35
                    self.dino.invuln_timer = max(self.dino.invuln_timer, 0.45)
                    self._add_score(6)
                    self._spawn_burst(hz.x + hz.width * 0.5, hz.y, [(100, 235, 255), (255, 255, 255)], count=14)
                    self.floating_texts.append(FloatingText(hz.x, hz.y - 26, "ICE BOOST!", (120, 240, 255)))
                    play_sound("item_pickup", volume=0.7)
            elif isinstance(hz, LowGravityZone):
                if dino_rect.colliderect(hr):
                    in_low_grav = True
            elif isinstance(hz, VoidPortal):
                if not hz.triggered and dino_rect.colliderect(hr):
                    hz.triggered = True
                    self.dino.y = float(gs.GROUND_Y - 170 - self.dino.height)
                    self.dino.vel_y = -6.0
                    self.dino.is_jumping = True
                    self.dino.is_on_ground = False
                    self.dino.invuln_timer = max(self.dino.invuln_timer, 0.55)
                    self.skill.add_energy(15.0)
                    self._spawn_burst(
                        hz.x + hz.width * 0.5, hz.y + hz.height * 0.5,
                        [(195, 95, 255), (255, 215, 85), (255, 255, 255)], count=20,
                    )
                    self.floating_texts.append(FloatingText(hz.x - 10, hz.y - 20, "WARP!", (220, 150, 255)))
                    play_sound("skill_activate", volume=0.7)

        self.dino.set_support_floor(support_y)
        self.dino.zone_gravity_mult = 0.58 if in_low_grav else 1.0
        self.hazards = [h for h in self.hazards if not h.is_off_screen()]

    def _update_skill_and_projectiles(self, dt: float) -> None:
        """Cập nhật SkillController, trạng thái biến hình Dino, đạn Hero & FEVER Mode."""
        new_projs = self.skill.update(dt, self.dino)
        if new_projs:
            self.hero_projectiles.extend(new_projs)
        self.fever.update(dt)

        # Đồng bộ trạng thái hình ảnh / vật lý lên Dino
        self.dino.phantom_mode = self.skill.is_phantom_mode
        self.dino.colossal_mode = self.skill.is_colossal_mode
        self.dino.flight_mode = self.skill.is_flight_mode

        # Quét phá chướng ngại vật bằng vùng sát thương của Active Skill
        dmg_zone = self.skill.get_damage_zone(self.dino)
        if dmg_zone is not None:
            for obs in list(self.obstacles):
                obs_box = pygame.Rect(int(obs.x), int(obs.y), int(obs.width), int(obs.height))
                if dmg_zone.colliderect(obs_box):
                    self._destroy_obstacle_with_bonus(obs, bonus_coins=1, color=self.skill.skill_color)

        # Cập nhật đạn Hero (Phi tiêu Ninja, Sao băng Supernova, Lõi Phản Công)
        target_pos = self._get_projectile_target()
        for proj in list(self.hero_projectiles):
            proj.update(dt, target_pos=target_pos)
            if not proj.alive:
                continue
            pr = proj.get_rect()
            for obs in list(self.obstacles):
                obs_box = pygame.Rect(int(obs.x), int(obs.y), int(obs.width), int(obs.height))
                if pr.colliderect(obs_box):
                    self._destroy_obstacle_with_bonus(obs, bonus_coins=1, color=proj.color)
                    if not proj.pierce:
                        proj.alive = False
                        break
        self.hero_projectiles = [p for p in self.hero_projectiles if p.alive]

    def _get_projectile_target(self) -> tuple[float, float] | None:
        """Hook để Story Boss Arena cung cấp tọa độ Boss cho đạn truy đuổi."""
        return None

    def _destroy_obstacle_with_bonus(
        self,
        obs,
        bonus_coins: int = 1,
        color: tuple[int, int, int] = (255, 220, 85),
    ) -> None:
        if obs not in self.obstacles:
            return
        ox = obs.x + obs.width * 0.5
        oy = obs.y + obs.height * 0.5
        self.obstacles.remove(obs)
        self.obstacles_dodged += 1
        self.obstacles_destroyed += 1
        self._add_score(4)
        if bonus_coins > 0:
            self.coins_earned += bonus_coins
        self._spawn_burst(ox, oy, [color, (255, 240, 140), (255, 255, 255)], count=14)
        self.shake_timer = max(self.shake_timer, 0.12)

    def _add_score(self, points: int) -> None:
        self.score += int(points)
        milestone = (self.score // gs.MILESTONE_STEP) * gs.MILESTONE_STEP
        if milestone > self._last_milestone and milestone > 0:
            self._last_milestone = milestone
            self.ui.trigger_milestone(milestone)
            play_sound("score", volume=0.65)

        if self.biome_cycle_enabled and self.score >= self._next_biome_score:
            self._next_biome_score += gs.ENDLESS_BIOME_CYCLE_STEP
            self.map_id = get_next_cycle_map(self.map_id)
            self.map_cfg = get_map_config(self.map_id)
            self.maps_visited.add(self.map_id)
            self.dino.apply_map_physics(self.map_cfg)
            self.ui.trigger_biome_banner(t(self.map_cfg.name_key), self.map_cfg.accent_color)

    def _apply_magnet_pull(self, dt: float) -> None:
        if self.magnet_timer > 0.0:
            radius = gs.MAGNET_RADIUS + float(self.dino.passive.get("magnet_radius_bonus", 0.0)) + self._upg_passive_magnet
        elif self._upg_passive_magnet > 0.0:
            radius = self._upg_passive_magnet + 36.0
        else:
            return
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
                dist = dist2**0.5
                pull = gs.MAGNET_PULL_SPEED * dt
                it.x += (dx / dist) * pull
                it.base_y += (dy / dist) * pull
                it.y = it.base_y

    def _trigger_fever_fx(self) -> None:
        self.shake_timer = max(self.shake_timer, 0.24)
        self._spawn_burst(
            self.dino.x + self.dino.width * 0.5,
            self.dino.y + self.dino.height * 0.5,
            [(255, 225, 75), (255, 110, 195), (90, 240, 255)],
            count=28,
            speed_scale=1.3,
        )
        self.floating_texts.append(
            FloatingText(self.dino.x - 10, self.dino.y - 42, t("float_fever"), (255, 225, 80))
        )

    def check_items(self) -> None:
        dino_rect = self.dino.get_rect()
        passive = self.dino.passive
        dur_mult = self._upg_buff_dur_mult
        for it in list(self.items):
            if not dino_rect.colliderect(it.get_rect()):
                continue
            mult = 2 if (self.x2_timer > 0.0 or self.fever.is_active) else 1
            ix = it.x + it.width * 0.5
            iy = it.y + it.height * 0.5
            if isinstance(it, Coin):
                bonus_coin = (
                    1
                    if (
                        passive.get("bonus_coin_chance", 0.0) > 0.0
                        and random.random() < float(passive["bonus_coin_chance"])
                    )
                    else 0
                )
                self._add_score(it.bonus_points * mult)
                self.coins_earned += (1 + bonus_coin) * mult
                self.skill.add_energy(gs.SKILL_COIN_CHARGE)
                if self.fever.add_gauge(gs.FEVER_COIN_GAIN):
                    self._trigger_fever_fx()
                self._spawn_burst(ix, iy, [(255, 215, 0), (255, 245, 140)], count=8, speed_scale=0.6)
                play_sound("coin", volume=0.7)
            elif isinstance(it, Shield):
                self.dino.has_shield = True
                self.shield_timer = (gs.SHIELD_BUFF_DURATION + float(passive.get("shield_bonus_sec", 0.0))) * dur_mult
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(70, 210, 255), (200, 245, 255)], count=12, speed_scale=0.7)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, SpeedItem):
                self.speed_timer = (gs.SPEED_BUFF_DURATION + float(passive.get("speed_bonus_sec", 0.0))) * dur_mult
                self.slowmo_timer = 0.0
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(255, 120, 40), (255, 220, 80)], count=12, speed_scale=0.7)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, X2Item):
                self.x2_timer = (gs.X2_BUFF_DURATION + float(passive.get("x2_bonus_sec", 0.0))) * dur_mult
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(185, 95, 255), (240, 175, 255)], count=12, speed_scale=0.7)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, SwordItem):
                self.dino.sword_charges += gs.PLUS_COUNT_SWORD
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(220, 230, 250), (255, 215, 90)], count=12, speed_scale=0.7)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, MagnetItem):
                self.magnet_timer = gs.MAGNET_BUFF_DURATION * dur_mult
                self.dino.magnet_active = True
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(255, 200, 60), (235, 65, 75)], count=14, speed_scale=0.8)
                self.floating_texts.append(FloatingText(ix - 40, iy - 24, t("float_magnet"), (255, 220, 80)))
                play_sound("magnet_pickup", volume=0.8)
            elif isinstance(it, SlowMoItem):
                dur = (gs.SLOWMO_BUFF_DURATION + float(passive.get("slowmo_bonus_sec", 0.0))) * dur_mult
                if self.dino.is_jumping:
                    self._slowmo_pending = max(self._slowmo_pending, dur)
                else:
                    self.slowmo_timer = dur
                    self.speed_timer = 0.0
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(95, 225, 255), (210, 248, 255)], count=14, speed_scale=0.75)
                self.floating_texts.append(FloatingText(ix - 40, iy - 24, t("float_slowmo"), (115, 235, 255)))
                play_sound("slowmo_start", volume=0.8)
            elif isinstance(it, DoubleJumpItem):
                self.double_jump_timer = (
                    gs.DOUBLE_JUMP_BUFF_DURATION + float(passive.get("double_jump_bonus_sec", 0.0))
                ) * dur_mult
                self.dino.double_jump_enabled = True
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(120, 245, 210), (240, 255, 255)], count=14, speed_scale=0.8)
                self.floating_texts.append(
                    FloatingText(ix - 40, iy - 24, t("float_double_jump"), (125, 250, 210))
                )
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, EnergyOrbItem):
                self.skill.add_energy(gs.SKILL_ORB_CHARGE)
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(85, 235, 255), (255, 255, 255)], count=14, speed_scale=0.85)
                self.floating_texts.append(FloatingText(ix - 42, iy - 24, t("float_energy"), (95, 240, 255)))
                play_sound("item_pickup", volume=0.85)
            elif isinstance(it, FeverStarItem):
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(255, 220, 75), (255, 115, 195), (255, 255, 255)], count=16, speed_scale=0.9)
                if self.fever.add_gauge(gs.FEVER_STAR_GAIN):
                    self._trigger_fever_fx()
                else:
                    self.floating_texts.append(FloatingText(ix - 38, iy - 24, "+FEVER!", (255, 215, 85)))
                play_sound("item_pickup", volume=0.85)
            elif isinstance(it, HeartItem):
                self._spawn_burst(ix, iy, [(255, 85, 115), (255, 200, 215)], count=14, speed_scale=0.8)
                self._on_heart_collected(ix, iy)
                play_sound("item_pickup", volume=0.85)
            elif isinstance(it, CounterOrbItem):
                self._spawn_burst(ix, iy, [(255, 190, 60), (255, 95, 65), (255, 255, 255)], count=16, speed_scale=1.0)
                self._on_counter_orb_collected(ix, iy)
                play_sound("skill_activate", volume=0.8)
            elif isinstance(it, MysteryChestItem):
                self.chests_opened += 1
                self._add_score(it.bonus_points)
                roll = random.choice(("coins", "swords", "combo"))
                if roll == "coins":
                    gain = 15 * mult
                    self.coins_earned += gain
                    self._add_score(15)
                    msg = f"+{gain} {t('coins_label')}!"
                    col = (255, 225, 75)
                elif roll == "swords":
                    self.dino.sword_charges += 2
                    msg = t("float_chest_swords")
                    col = (230, 238, 255)
                else:
                    self.dino.has_shield = True
                    self.shield_timer = max(self.shield_timer, 6.0)
                    self.magnet_timer = max(self.magnet_timer, 6.0)
                    self.dino.magnet_active = True
                    msg = t("float_chest_combo")
                    col = (95, 235, 255)
                self._spawn_burst(
                    ix, iy, [(255, 215, 60), (255, 130, 50), (255, 255, 255)], count=22, speed_scale=1.1
                )
                self.floating_texts.append(FloatingText(ix - 55, iy - 30, msg, col))
                play_sound("chest_open", volume=0.85)
            self.items.remove(it)

    def _try_absorb_or_take_hit(self, source_obj=None) -> bool:
        """Xử lý Khiên chắn hoặc gọi _on_lethal_hit. Trả về True nếu trận đấu chấm dứt."""
        if self.dino.has_shield:
            self.dino.trigger_shield_break()
            self.shield_timer = 0.0
            cx = self.dino.x + self.dino.width * 0.5
            cy = self.dino.y + self.dino.height * 0.5
            self._spawn_burst(cx, cy, [(90, 225, 255), (255, 255, 255)], count=18)
            if source_obj in self.obstacles:
                self.obstacles.remove(source_obj)
            self.shake_timer = 0.22
            return False
        return self._on_lethal_hit(source_obj)

    def check_collision(self) -> bool:
        """Kiểm tra va chạm pixel-perfect (có hỗ trợ FEVER, Active Skills & Biome Hazards)."""
        dino_rect = self.dino.get_rect()
        dino_mask, dx, dy = self.dino.get_mask_info()

        for obs in list(self.obstacles):
            if not dino_rect.colliderect(obs.get_rect()):
                continue

            # Trạng thái FEVER: húc vỡ mọi chướng ngại vật biến thành Xu thưởng!
            if self.fever.is_active:
                self._destroy_obstacle_with_bonus(obs, bonus_coins=2, color=(255, 225, 75))
                self.floating_texts.append(FloatingText(obs.x, obs.y - 18, "+2 XU!", (255, 225, 80)))
                continue

            # Ghost Knight: Lướt Bóng Ma xuyên qua vật cản nhận điểm & xu!
            if self.skill.is_phantom_mode:
                oid = id(obs)
                if oid not in self.skill._phased_obs_ids:
                    self.skill._phased_obs_ids.add(oid)
                    self._add_score(15)
                    self.coins_earned += 3
                    self.floating_texts.append(FloatingText(obs.x, obs.y - 16, "PHASE +15!", (200, 130, 255)))
                continue

            # Ice Dino: Đóng Băng Tuyệt Đối -> chạm vào là đập vỡ băng lấy xu!
            if self.skill.is_frozen_world:
                self._destroy_obstacle_with_bonus(obs, bonus_coins=2, color=(120, 240, 255))
                self.floating_texts.append(FloatingText(obs.x, obs.y - 18, "SHATTER!", (130, 240, 255)))
                continue

            # Các kỹ năng bất tử khác (Inferno Dash, Colossal Slime, Thunder Blink, Supernova, Cosmic Flight)
            if self.skill.is_invincible:
                self._destroy_obstacle_with_bonus(obs, bonus_coins=1, color=self.skill.skill_color)
                continue

            if self.dino.invuln_timer > 0.0:
                continue

            hit = True
            obs_mask, ox, oy = obs.get_mask_info()
            if dino_mask is not None and obs_mask is not None:
                hit = dino_mask.overlap(obs_mask, (ox - dx, oy - dy)) is not None
            if hit:
                if self._try_absorb_or_take_hit(obs):
                    return True

        # Kiểm tra va chạm với bẫy địa hình gây sát thương (Hố dung nham, Thiên thạch/Nhũ băng rơi, Cổng Laser)
        if not self.fever.is_active and not self.skill.is_invincible and not self.skill.is_phantom_mode and self.dino.invuln_timer <= 0.0:
            for hz in list(self.hazards):
                if not hz.damaging:
                    continue
                if dino_rect.colliderect(hz.get_rect()):
                    if self._try_absorb_or_take_hit(hz):
                        return True
        return False

    def _finalize_run(self, won: bool = False, timeout: bool = False) -> None:
        """Lưu toàn bộ kỷ lục, xu, thống kê và kiểm tra mở khóa thành tựu đúng 1 lần."""
        if self._result_recorded:
            return
        self._result_recorded = True
        self.game_won = won
        self.ended_by_timeout = timeout

        if self._upg_coin_bonus_mult > 1.0 and self.coins_earned > 0:
            self.coins_earned = int(round(self.coins_earned * self._upg_coin_bonus_mult))

        if won:
            play_sound("victory", volume=0.85)
            self._spawn_burst(
                self.dino.x + 40,
                self.dino.y + 30,
                [(255, 215, 0), (100, 255, 140), (80, 210, 255)],
                count=32,
                speed_scale=1.3,
            )
        elif timeout:
            play_sound("score", volume=0.8)
        else:
            self.shake_timer = 0.30
            self.flash_timer = gs.GAME_OVER_FLASH_DURATION
            play_sound("hit", volume=0.75)
            play_sound("gameover", volume=0.85)
            self._spawn_burst(
                self.dino.x + self.dino.width * 0.5,
                self.dino.y + self.dino.height * 0.5,
                PARTICLE_COLORS,
                count=26,
                speed_scale=1.1,
            )

        if not self.is_ai_mode:
            is_new, newly = get_profile().record_game_result(
                mode=self.mode,
                score=self.score,
                obstacles_dodged=self.obstacles_dodged,
                coins_earned=self.coins_earned,
                maps_visited=list(self.maps_visited),
                chests_opened=self.chests_opened,
                double_jumps_used=self.double_jumps_used,
                cyber_score=self.score if "cyber" in self.maps_visited else 0,
                skills_used=self.skill.uses_count,
                near_misses=self.fever.near_miss_count,
                fevers=self.fever.triggers_count,
            )
            self.is_new_record = is_new
            self.highscore = get_profile().get_highscore(self.mode)
            if newly:
                self.ui.queue_achievements(newly)

    def update(self, action=None, jump_held: bool = False, dt: float = 1.0 / 60.0) -> None:
        """Cập nhật 1 bước mô phỏng chuẩn Delta-Time."""
        dt = max(0.0, min(dt, gs.MAX_DT))

        self.particles = [p for p in self.particles if p.update(dt)]
        self.dust_particles = [p for p in self.dust_particles if p.update(dt)]
        self.floating_texts = [ft for ft in self.floating_texts if ft.update(dt)]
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

        if self.mode == "time_attack":
            self.time_remaining = max(0.0, self.time_remaining - dt)
            if self.time_remaining <= 0.0:
                self.game_over = True
                self._finalize_run(won=False, timeout=True)
                return

        if action is not None:
            j = action[0] if len(action) > 0 else 0
            d = action[1] if len(action) > 1 else 0
            if j > 0.5:
                if self.dino.jump():
                    self.dino._jump_held = False
            self.dino.set_duck(d > 0.5)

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

        max_spd = (
            gs.OBSTACLE_SPEED_MAX
            * (1.15 if self.mode == "endless" else 1.0)
            * self.difficulty_mult
            * self.map_cfg.speed_mult
            * self._speed_scale_override
        )
        # Tăng tốc mượt mà, đều đặn theo điểm (không giật đột ngột)
        score_steps = self.score / float(gs.SPEED_INCREASE_INTERVAL)
        base_speed = min(
            (gs.OBSTACLE_SPEED_MIN + score_steps * gs.SPEED_INCREASE_AMOUNT)
            * self.difficulty_mult
            * self.map_cfg.speed_mult
            * self._speed_scale_override,
            max_spd,
        )
        # Chống dồn nhiều hệ số tăng tốc cùng lúc gây "vọt tên lửa" khó nhìn
        speed_factor = 1.0
        if self.slowmo_timer > 0.0:
            speed_factor *= gs.SLOWMO_SPEED_MULTIPLIER
        elif self.speed_timer > 0.0:
            speed_factor *= gs.SPEED_BUFF_MULTIPLIER
        if self.skill.is_frozen_world:
            speed_factor *= 0.30
        else:
            speed_factor *= min(1.22, self.skill.speed_multiplier)
        if self.fever.is_active:
            speed_factor *= gs.FEVER_SPEED_MULTIPLIER
        speed_factor *= self.wind_gust.speed_mult
        if self._ice_boost_timer > 0.0:
            speed_factor *= 1.15
        if self._quicksand_slow:
            speed_factor *= 0.72
        if not self.skill.is_frozen_world and self.slowmo_timer <= 0.0:
            speed_factor = max(0.72, min(1.24, speed_factor))

        target_speed = self._compute_target_speed(base_speed * speed_factor)
        if self.slowmo_timer > 0.0 or self.speed_timer > 0.0 or self.skill.is_frozen_world:
            self.game_speed = target_speed
        else:
            # Nội suy tốc độ mượt (lerp) để không bao giờ tăng/giảm đột ngột
            self.game_speed += (target_speed - self.game_speed) * min(1.0, dt * 3.2)

        self.elapsed_time += dt
        self._update_hazards(dt)
        self.dino.update(jump_held=jump_held, dt=dt)
        self._update_skill_and_projectiles(dt)
        if self.dino.just_double_jumped:
            self.double_jumps_used += 1
            self._spawn_burst(
                self.dino.x + self.dino.width * 0.5,
                self.dino.y + self.dino.height - 6,
                [(120, 245, 255), (240, 255, 255), *self.dino.trail_colors],
                count=12,
                speed_scale=0.65,
            )
        if self.dino.just_landed:
            for _ in range(5):
                col = random.choice([self.map_cfg.dust_color, *self.dino.trail_colors])
                self.dust_particles.append(DustParticle(self.dino.x + 28, self.dino.ground_y - 4, color=col))
        elif self.dino.is_on_ground:
            self._dust_accum += dt
            if self._dust_accum >= 0.09:
                self._dust_accum = 0.0
                col = (
                    random.choice(self.dino.trail_colors)
                    if self.dino.folder != "dino"
                    else self.map_cfg.dust_color
                )
                self.dust_particles.append(DustParticle(self.dino.x + 18, self.dino.ground_y - 4, color=col))

        step = dt * gs.REF_FPS
        self.distance_traveled += self.game_speed * step
        self.last_obstacle_x -= self.game_speed * step
        self.last_coin_x -= self.game_speed * step
        self.last_powerup_x -= self.game_speed * step
        self.last_hazard_x -= self.game_speed * step
        self._spawn_obstacle()
        self._spawn_item()
        self._spawn_hazard()

        dino_rect = self.dino.get_rect()
        for obs in self.obstacles:
            obs.speed = self.game_speed
            obs.update(dt=dt)
            if not self.fever.is_active and not self.skill.is_invincible and self.fever.check_near_miss(dino_rect, obs):
                self._add_score(5)
                self.skill.add_energy(gs.SKILL_NEAR_MISS_CHARGE)
                if self.fever.add_gauge(gs.FEVER_NEAR_MISS_GAIN):
                    self._trigger_fever_fx()
                else:
                    self.floating_texts.append(
                        FloatingText(self.dino.x + 10, self.dino.y - 26, t("float_near_miss"), (255, 165, 230))
                    )
            if not obs.passed and (obs.x + obs.width) < self.dino.x:
                obs.passed = True
                self.obstacles_dodged += 1
                if getattr(obs, "role", "ground") == "aerial" or isinstance(obs, Bird):
                    self.aerials_dodged += 1
                self.combo_count += 1
                self.skill.add_energy(gs.SKILL_DODGE_CHARGE)
                if self.fever.add_gauge(gs.FEVER_DODGE_GAIN):
                    self._trigger_fever_fx()
                new_mult = min(
                    gs.COMBO_MAX_MULTIPLIER, 1 + (self.combo_count // gs.COMBO_OBSTACLES_PER_LEVEL)
                )
                if new_mult > self.combo_multiplier:
                    self.combo_multiplier = new_mult
                    self.max_combo = max(self.max_combo, new_mult)
                    play_sound("combo", volume=0.75)
                self._add_score(1 * self.combo_multiplier)

        self.obstacles = [o for o in self.obstacles if not o.is_off_screen()]

        for it in self.items:
            it.speed = self.game_speed
            it.update(dt=dt)
        self._apply_magnet_pull(dt)
        self.items = [it for it in self.items if not it.is_off_screen()]

        self.ui.update(self.game_speed, dt=dt)
        self.check_items()
        self._apply_active_sword_slash()

        if self._update_extra(dt):
            return

        if self.mode == "classic" and self.score >= gs.CLASSIC_WIN_SCORE:
            self._finalize_run(won=True, timeout=False)
            return

        if self.check_collision():
            self._finalize_run(won=False, timeout=False)

    def _compute_target_speed(self, proposed_speed: float) -> float:
        """Hook cho Story Boss Arena giữ tốc độ chiến đấu ổn định dễ quan sát."""
        return proposed_speed

    def _update_extra(self, dt: float) -> bool:
        """Hook cho StoryGameSession (cập nhật Boss, tiến độ màn, điều kiện thắng)."""
        return False

    def _draw_extra_world(self) -> None:
        """Hook vẽ thực thể bổ sung (Boss & đạn Boss)."""
        return

    def _draw_world_lighting(self) -> None:
        """Hook vẽ hiệu ứng ánh sáng/đèn pha ngay TRƯỚC khi vẽ HUD để HUD luôn sắc nét."""
        return

    def _draw_extra_hud(self, mouse_pos: Optional[tuple[int, int]] = None) -> None:
        """Hook vẽ HUD bổ sung (Tim, Thanh Tiến Độ / Thanh Máu Boss)."""
        return

    def draw(self, mouse_pos: Optional[tuple[int, int]] = None) -> None:
        shake = (
            (random.randint(-6, 6), random.randint(-5, 5)) if self.shake_timer > 0.0 else (0, 0)
        )
        self.ui.draw_environment(self.screen, bg_index=self._bg_index, shake_offset=shake, map_id=self.map_id)

        for hz in self.hazards:
            hz.draw(self.screen)
        for d in self.dust_particles:
            d.draw(self.screen)
        for it in self.items:
            it.draw(self.screen)
        for obs in self.obstacles:
            obs.draw(self.screen)
        self._draw_extra_world()
        self.dino.draw(self.screen)
        self.skill.draw_vfx(self.screen, self.dino)
        for proj in self.hero_projectiles:
            proj.draw(self.screen)
        for p in self.particles:
            p.draw(self.screen)
        for ft in self.floating_texts:
            ft.draw(self.screen)
        self.wind_gust.draw(self.screen)

        if self.slowmo_timer > 0.0:
            self.ui.draw_slowmo_overlay(self.screen)
        self._draw_world_lighting()
        self.fever.draw_overlay(self.screen)

        if self.flash_timer > 0.0:
            self.screen.blit(get_overlay_surface(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, (255, 60, 40, 85)), (0, 0))

        extra = None
        if self.mode == "time_attack":
            mins = int(self.time_remaining) // 60
            secs = int(self.time_remaining) % 60
            extra = f"{t('time')}: {mins:02d}:{secs:02d}"
        elif self.mode == "endless":
            extra = f"{t(self.map_cfg.name_key)}  |  {self.game_speed:.1f}x"
        else:
            extra = t(self.map_cfg.name_key)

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
            magnet_timer=self.magnet_timer,
            slowmo_timer=self.slowmo_timer,
            double_jump_timer=self.double_jump_timer,
            origin_y=84 if self.mode == "story" else 18,
        )
        if not self.is_ai_mode:
            self.ui.draw_skill_and_fever_bars(
                self.screen,
                skill_energy=self.skill.energy,
                skill_active_ratio=(
                    self.skill.active_timer / max(0.01, self.skill.max_active_duration)
                    if self.skill.is_active
                    else 0.0
                ),
                skill_name=t(self.skill.meta.get("skill_name_key", "skill_primal_roar")),
                skill_color=self.skill.skill_color,
                fever_gauge=self.fever.gauge,
                fever_active_ratio=(
                    self.fever.active_timer / max(0.01, gs.FEVER_DURATION)
                    if self.fever.is_active
                    else 0.0
                ),
            )
        self._draw_extra_hud(mouse_pos=mouse_pos)
        self.ui.draw_pause_button(self.screen, mouse_pos=mouse_pos)
        self.ui.draw_milestone_and_toasts(self.screen)

        if not self.paused and not self.game_over and not self.game_won and not self.show_tutorial:
            self.touch.draw(
                self.screen,
                sword_charges=self.dino.sword_charges,
                skill_ready=self.skill.is_ready,
            )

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

    async def run(self) -> str:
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

                if self.show_tutorial:
                    dismiss = False
                    if event.type == pygame.KEYDOWN and event.key in (
                        pygame.K_SPACE,
                        pygame.K_RETURN,
                        pygame.K_ESCAPE,
                    ):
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

                if self.touch.handle_event(
                    event,
                    sword_charges=self.dino.sword_charges,
                    skill_ready=self.skill.is_ready,
                ):
                    continue

                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        self.dino.jump_press()
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.dino.duck(True)
                    elif event.key == pygame.K_t:
                        self.try_sword_slash()
                    elif event.key in (pygame.K_q, pygame.K_e, pygame.K_LSHIFT, pygame.K_RSHIFT):
                        self.try_activate_skill()
                    elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                        self.paused = True
                        self.touch.clear_all()
                        play_sound("pause", volume=0.7)
                elif event.type == pygame.KEYUP:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        self.dino.jump_release()
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        self.dino.duck(False)

            if not self.paused and not self.game_over and not self.game_won and not self.show_tutorial:
                if self.touch.jump_just_pressed:
                    self.dino.jump_press()
                if self.touch.jump_just_released:
                    self.dino.jump_release()
                if self.touch.duck_state_changed:
                    self.dino.duck(self.touch.is_ducking)
                if self.touch.sword_just_pressed:
                    self.try_sword_slash()
                if self.touch.skill_just_pressed:
                    self.try_activate_skill()

            keys = pygame.key.get_pressed()
            jump_held = bool(
                keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w] or self.touch.is_jumping_held
            )

            self.update(jump_held=jump_held, dt=dt)
            self.draw(mouse_pos=mouse_pos)
            present_frame()
            await asyncio.sleep(0)

        return "menu"

    # Backward-friendly alias for run()
    run_human_mode = run


async def run_classic(screen: pygame.Surface, map_id: Optional[str] = None) -> str:
    """Chạy chế độ Cổ Điển (đích 1500 điểm)."""
    return await SoloGameSession(screen, mode="classic", map_id=map_id).run()


async def run_endless(screen: pygame.Surface, map_id: Optional[str] = None) -> str:
    """Chạy chế độ Vô Tận (tốc độ tăng dần & tự chuyển Map nếu bật Auto-Cycle)."""
    return await SoloGameSession(screen, mode="endless", map_id=map_id).run()


async def run_time_attack(
    screen: pygame.Surface, difficulty: Optional[str] = None, map_id: Optional[str] = None
) -> str:
    """Chạy chế độ Đua Thời Gian (giới hạn thời gian theo độ khó)."""
    diff = difficulty or get_settings().difficulty
    limit = gs.TIME_ATTACK_LIMITS.get(diff, 90.0)
    return await SoloGameSession(screen, mode="time_attack", time_limit=limit, map_id=map_id).run()
