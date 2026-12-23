"""
PlatformerSession & SoloPlatformerSession - Động cơ 2D Action-Platformer chuẩn Mario cho DinoRacer Ultimate:
- Tự do di chuyển Trái/Phải/Lên/Xuống (Chạy/Đà/Lật mặt, Nhảy biến thiên, Wall-Slide/Wall-Jump,
  Leo thang, Tụt bệ 1 chiều, Crouch-Slide, Ground Pound, Bay 4 hướng Cosmic Flight).
- Tương tác Mario hoàn chỉnh: Khối gạch ? & gạch vỡ, Bệ di chuyển & cầu sập, Chui Ống Warp Pipe
  sang Phòng Bí Mật, Cờ Checkpoint, 3 Star Coins, Dẫm đầu quái (Stomp Combo), Đá mai rùa càn quét,
  Kiếm chém 2 hướng & Phản đòn Parry, 10 Active Skills 2 hướng, FEVER và Cột Cờ Về Đích!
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
from src.entities.dino import Dino, PlatformerInput
from src.entities.enemies import FlyerEnemy, PlatformerEnemy, ShellEnemy
from src.entities.hazards import (
    BouncePad,
    CrusherPillar,
    FallingHazard,
    IceBoostPad,
    LavaGeyser,
    LowGravityZone,
    QuicksandZone,
    SawBlade,
    TimedLaserGrid,
    VoidPortal,
    WindGustController,
    WindTunnelZone,
)
from src.entities.items import (
    Coin,
    CounterOrbItem,
    DoubleJumpItem,
    EnergyOrbItem,
    FeverStarItem,
    FossilRelicItem,
    HeartItem,
    Item,
    MagnetItem,
    MysteryChestItem,
    Shield,
    SlowMoItem,
    SpeedItem,
    SwordItem,
    X2Item,
    create_powerup_by_kind,
)
from src.entities.level_tiles import BIOME_TILE_PALETTES, TileType, WarpPipe
from src.entities.particle_pool import ParticlePool
from src.entities.particles import BrickDebrisParticle, DustParticle, FloatingText, Particle
from src.entities.projectiles import BossProjectile, HeroProjectile
from src.gameplay.camera import Camera2D
from src.gameplay.level_builder import (
    BuiltLevel,
    PlatformerRoom,
    append_endless_chunk,
    build_solo_platformer_level,
)
from src.gameplay.skills import FeverController, SkillController
from src.ui import UILayer
from src.ui.touch import PlatformerTouchOverlay


class PlatformerSession:
    """Động cơ phiên chơi Mario 2D Action-Platformer chuẩn Delta-Time & Async (Pygbag + PC + Mobile)."""

    def __init__(
        self,
        screen: pygame.Surface,
        mode: str = "classic",
        time_limit: Optional[float] = None,
        map_id: Optional[str] = None,
    ) -> None:
        self.screen = screen
        self.mode = mode  # 'classic' | 'endless' | 'time_attack' | 'story'
        self.time_limit = time_limit
        self._explicit_map_id = map_id
        self.clock = pygame.time.Clock()
        self.dm = get_display_manager()
        self.ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
        self.touch = PlatformerTouchOverlay(show_sword=True)
        self.camera = Camera2D(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT)

        self.reset()

    def _build_level_data(self) -> BuiltLevel:
        """Hook để StoryGameSession xây dựng màn Campaign/Boss Arena; mặc định xây màn Solo Platformer."""
        return build_solo_platformer_level(self.mode, self.map_id)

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
        skin = settings.skin_dino

        # Xây dựng thế giới Platformer (Màn chính + Phòng Bí Mật nếu có)
        self.built_level: BuiltLevel = self._build_level_data()
        self.room: PlatformerRoom = self.built_level.main_room
        spawn_x, spawn_y = self.room.spawn_pos

        self.dino = Dino(
            x=int(spawn_x),
            folder=skin,
            ground_y=int(spawn_y + gs.DINO_HEIGHT),
            silent=False,
            platformer_mode=True,
        )
        self.dino.x = float(spawn_x)
        self.dino.y = float(spawn_y)
        self.dino.last_safe_pos = (self.dino.x, self.dino.y)
        self.dino.apply_map_physics(self.map_cfg)
        self.dino.sword_charges += int(self.dino.passive.get("start_swords", 0))

        self.checkpoint_pos: tuple[float, float] = (spawn_x, spawn_y)
        self.checkpoint_reached: bool = False
        self.star_coins_collected: list[bool] = [False, False, False]

        self.camera.set_bounds(
            self.room.tilemap.pixel_width,
            self.room.tilemap.pixel_height,
            auto_scroll_speed=self.built_level.auto_scroll_speed,
        )
        self.camera.snap_to(self.dino.x + self.dino.width * 0.5, self.dino.y + self.dino.height * 0.5, facing=1)

        # Permanent Workshop Upgrades (12 mục + Mốc đặc quyền Lv.5) + Bộ Hóa Thạch Cổ Đại
        fossil_b = profile.get_fossil_bonuses()
        self._fossil_score_mult: float = float(fossil_b.get("score_mult", 1.0))
        self._upg_skill_lv: int = profile.get_upgrade_level("skill_charge")
        self._upg_skill_charge_mult: float = (1.0 + 0.08 * self._upg_skill_lv) * float(fossil_b.get("skill_charge_mult", 1.0))
        self._upg_boss_lv: int = profile.get_upgrade_level("boss_damage")
        self._upg_boss_dmg_mult: float = (1.0 + 0.15 * self._upg_boss_lv) * float(fossil_b.get("boss_dmg_mult", 1.0))
        self._upg_buff_lv: int = profile.get_upgrade_level("buff_duration")
        self._upg_buff_dur_mult: float = 1.0 + 0.12 * self._upg_buff_lv
        self._upg_magnet_lv: int = profile.get_upgrade_level("coin_magnet")
        self._upg_passive_magnet: float = 35.0 * self._upg_magnet_lv
        self._upg_coin_lv: int = profile.get_upgrade_level("coin_bonus")
        self._upg_coin_bonus_mult: float = (1.0 + 0.12 * self._upg_coin_lv) * float(fossil_b.get("coin_mult", 1.0))
        self._upg_sword_lv: int = profile.get_upgrade_level("sword_mastery")
        self._upg_stomp_lv: int = profile.get_upgrade_level("stomp_shockwave")
        self._upg_armor_lv: int = profile.get_upgrade_level("armor_iframes")
        self._upg_dash_lv: int = profile.get_upgrade_level("dash_agility")
        self._upg_fever_lv: int = profile.get_upgrade_level("fever_mastery")
        self._upg_relic_lv: int = profile.get_upgrade_level("relic_fortune")
        self._upg_max_hp_lv: int = profile.get_upgrade_level("max_hp")

        # Áp dụng đặc quyền khởi màn từ Xưởng Lv.5 & Bộ Hóa Thạch
        self.dino.sword_charges += int(fossil_b.get("start_swords", 0))
        if self._upg_armor_lv >= 5:
            self.dino.has_shield = True
            self.shield_timer = gs.SHIELD_BUFF_DURATION

        self._dash_cooldown_sec: float = max(0.95, gs.PLAT_DASH_COOLDOWN - 0.17 * self._upg_dash_lv)
        self._dash_speed_bonus: float = 1.0 + 0.03 * self._upg_dash_lv
        self._sword_recharge_step: int = max(95, 190 - 18 * self._upg_sword_lv) if self._upg_sword_lv > 0 else 0
        self._next_sword_recharge_score: int = self._sword_recharge_step
        self._combo_shield_used: bool = False
        self._free_boss_revive_used: bool = False

        self.skill = SkillController(
            skin,
            charge_mult=self._upg_skill_charge_mult,
            boss_dmg_mult=self._upg_boss_dmg_mult,
        )
        if self._upg_skill_lv >= 5:
            self.skill.set_start_ratio(20.0)

        fever_max = max(380.0, gs.FEVER_MAX - 12.0 * self._upg_fever_lv)
        fever_dur = gs.FEVER_DURATION + 0.6 * self._upg_fever_lv + float(fossil_b.get("fever_dur_bonus", 0.0))
        self.fever = FeverController(max_gauge=fever_max, duration=fever_dur)
        self.wind_gust = WindGustController()

        # Thực thể động dùng chung
        self.hero_projectiles: list[HeroProjectile] = []
        self.enemy_projectiles: list[BossProjectile] = []
        self.particles: list = []
        self.dust_particles: list[DustParticle] = []
        self.floating_texts: list[FloatingText] = []
        self.particle_pool = ParticlePool(max_particles=256, max_dust=96, max_debris=64, max_texts=32)

        # Trạng thái chui Ống Warp Pipe & trượt Cột Cờ Đích
        self._pipe_anim_phase: str = "none"  # "none" | "entering" | "exiting"
        self._pipe_anim_timer: float = 0.0
        self._pipe_target: Optional[WarpPipe] = None
        self._flagpole_sliding: bool = False
        self._flagpole_done_timer: float = 0.0

        # Thống kê & trạng thái trận
        self.max_hp: int = 3
        self.hp: int = 3
        self.hits_taken: int = 0
        self.score: int = gs.INITIAL_SCORE
        self.highscore: int = profile.get_highscore(self.mode) if self.mode != "story" else 0
        self.is_new_record: bool = False
        self.obstacles_dodged: int = 0
        self.aerials_dodged: int = 0
        self.obstacles_destroyed: int = 0
        self.enemies_stomped: int = 0
        self.blocks_bumped: int = 0
        self.coins_earned: int = 0
        self.chests_opened: int = 0
        self.double_jumps_used: int = 0
        self.combo_count: int = 0
        self.combo_multiplier: int = 1
        self.max_combo: int = 1
        self.style_points: float = 0.0
        self._passed_enemy_ids: set[int] = set()
        self._last_tap_dir: int = 0
        self._last_tap_time: float = -10.0
        self._flag_lock_toast_cd: float = 0.0
        self._last_milestone: int = 0
        self.distance_traveled: float = 0.0
        self._max_x_reached: float = self.dino.x
        self.elapsed_time: float = 0.0
        self._rng = random.Random()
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

        self.show_tutorial: bool = (self.mode != "story") and (not settings.tutorial_seen)

        # Timers Buff & VFX
        self.shield_timer: float = 0.0
        self.speed_timer: float = 0.0
        self.x2_timer: float = 0.0
        self.magnet_timer: float = 0.0
        self.slowmo_timer: float = 0.0
        self.double_jump_timer: float = 0.0
        self._ice_boost_timer: float = 0.0
        self._quicksand_slow: bool = False
        self.shake_timer: float = 0.0
        self.flash_timer: float = 0.0
        self._dust_accum: float = 0.0
        self._sim_accum: float = 0.0
        self._sim_tick: int = 0
        self.debug_hitboxes: bool = False

        self.touch.clear_all()
        self.ui.reset_scroll()

    # ==================== HELPERS VFX / ĐIỂM / COMBO ====================

    def _spawn_burst(
        self,
        x: float,
        y: float,
        colors: list[tuple[int, int, int]],
        count: int = 14,
        speed_scale: float = 1.0,
    ) -> None:
        self.particle_pool.emit_burst(x, y, colors, count=count, speed_scale=speed_scale)

    def _spawn_brick_debris(self, col: int, row: int) -> None:
        ts = self.room.tilemap.tile_size
        cx = col * ts + ts * 0.5
        cy = row * ts + ts * 0.5
        pal = BIOME_TILE_PALETTES.get(self.map_id, BIOME_TILE_PALETTES["valley"])
        self.particle_pool.emit_brick_debris(cx, cy, pal["brick"])

    def _get_style_rank(self) -> tuple[str, int]:
        """Xếp hạng Phong Cách (D -> C -> B -> A -> S) & % thưởng điểm cộng thêm."""
        sp = self.style_points
        if sp >= 100.0:
            return "S", 45
        if sp >= 72.0:
            return "A", 30
        if sp >= 46.0:
            return "B", 20
        if sp >= 22.0:
            return "C", 10
        return "D", 0

    def _add_style(self, amount: float) -> None:
        self.style_points = min(130.0, self.style_points + float(amount))

    def _add_score(self, points: int, charge_gauges: bool = True) -> None:
        raw = max(0, int(points))
        if raw <= 0:
            return
        _, bonus_pct = self._get_style_rank()
        eff_mult = (1.0 + bonus_pct / 100.0) * self._fossil_score_mult
        gained = max(1, int(round(raw * eff_mult)))
        self.score += gained

        # Nạp điểm thực tế vào FEVER (500 điểm) & Kỹ Năng (±250 điểm tùy nhân vật)!
        if charge_gauges:
            self.skill.add_energy(float(gained))
            if self.fever.add_gauge(float(gained)):
                self._trigger_fever_fx()

        # Đặc quyền Kiếm Thuật (sword_mastery): tự hồi kiếm theo mốc điểm!
        if self._sword_recharge_step > 0 and self.score >= self._next_sword_recharge_score:
            self._next_sword_recharge_score += self._sword_recharge_step
            self.dino.sword_charges = min(9, self.dino.sword_charges + 1)
            self.floating_texts.append(FloatingText(self.dino.x, self.dino.y - 34, "+1 KIẾM!", (145, 232, 255)))

        milestone = (self.score // gs.MILESTONE_STEP) * gs.MILESTONE_STEP
        if milestone > self._last_milestone and milestone > 0:
            self._last_milestone = milestone
            self.ui.trigger_milestone(milestone)
            play_sound("score", volume=0.6)

        if self.biome_cycle_enabled and self.mode in ("endless", "time_attack") and self.score >= self._next_biome_score:
            self._next_biome_score += gs.ENDLESS_BIOME_CYCLE_STEP
            self.map_id = get_next_cycle_map(self.map_id)
            self.map_cfg = get_map_config(self.map_id)
            self.maps_visited.add(self.map_id)
            self.dino.apply_map_physics(self.map_cfg)
            self.ui.trigger_biome_banner(t(self.map_cfg.name_key), self.map_cfg.accent_color)

    def _trigger_fever_fx(self) -> None:
        self.shake_timer = max(self.shake_timer, 0.24)
        self._spawn_burst(
            self.dino.x + self.dino.width * 0.5,
            self.dino.y + self.dino.height * 0.5,
            [(255, 225, 75), (255, 110, 195), (90, 240, 255)],
            count=26,
            speed_scale=1.3,
        )
        self.floating_texts.append(
            FloatingText(self.dino.x - 10, self.dino.y - 42, t("float_fever"), (255, 225, 80))
        )

    def _increment_combo(self, is_aerial: bool = False) -> None:
        self.obstacles_dodged += 1
        if is_aerial:
            self.aerials_dodged += 1
        self.combo_count += 1
        new_mult = min(gs.COMBO_MAX_MULTIPLIER, 1 + (self.combo_count // 5))
        if new_mult > self.combo_multiplier:
            self.combo_multiplier = new_mult
            self.max_combo = max(self.max_combo, new_mult)
            play_sound("combo", volume=0.72)

    # ==================== TƯƠNG TÁC KHỐI GẠCH ?, GẠCH VỠ & ỐNG ====================

    def _handle_bumped_block(self, col: int, row: int) -> None:
        ts = self.room.tilemap.tile_size
        is_strong = bool(self.dino.colossal_mode or self.fever.is_active)
        reward, shattered = self.room.tilemap.bump_block(col, row, strong=is_strong)
        self.blocks_bumped += 1
        bx = col * ts + ts * 0.5
        by = row * ts

        # Hất tung mọi quái đang đứng ngay trên đỉnh khối gạch vừa bị húc kiểu Mario!
        top_zone = pygame.Rect(col * ts - 4, row * ts - 22, ts + 8, 24)
        for en in list(self.room.enemies):
            if en.alive and top_zone.colliderect(en.get_rect()):
                pts = en.on_killed_by_attack()
                self._add_score(pts)
                self.obstacles_destroyed += 1
                self._increment_combo(en.is_aerial)
                self._spawn_burst(en.x + en.width * 0.5, en.y + en.height * 0.5, [(255, 215, 75), (255, 255, 255)], count=14)
                self.floating_texts.append(FloatingText(en.x, en.y - 20, f"+{pts}", (255, 225, 85)))

        if shattered:
            self._spawn_brick_debris(col, row)
            self._add_score(5)
            self.obstacles_destroyed += 1
            self.shake_timer = max(self.shake_timer, 0.10)
            play_sound("brick_break", volume=0.75)
        else:
            play_sound("block_bump", volume=0.7)

        if reward == "coin":
            mult = 2 if (self.x2_timer > 0.0 or self.fever.is_active) else 1
            self.coins_earned += 1 * mult
            self._add_score(4 * mult)
            self.skill.add_energy(gs.SKILL_COIN_CHARGE)
            if self.fever.add_gauge(gs.FEVER_COIN_GAIN):
                self._trigger_fever_fx()
            self._spawn_burst(bx, by - 12, [(255, 220, 48), (255, 250, 170)], count=10, speed_scale=0.8)
            self.floating_texts.append(FloatingText(bx - 14, by - 28, f"+{mult} {t('coins_label')}", (255, 225, 70)))
            play_sound("coin", volume=0.72)
        elif reward and reward != "none":
            it = create_powerup_by_kind(reward, col * ts + 2, 0.0, ground_y=row * ts + ts, world_static=True)
            it.x = float(col * ts + (ts - it.width) * 0.5)
            it.base_y = float(row * ts - 4)
            it.y = it.base_y
            it.start_pop_out(float(row * ts - it.height - 6))
            self.room.items.append(it)
            self._spawn_burst(bx, by - 12, [(115, 240, 255), (255, 230, 110)], count=12, speed_scale=0.85)
            play_sound("item_pickup", volume=0.65)

    def _start_pipe_warp(self, pipe: WarpPipe) -> None:
        if self._pipe_anim_phase != "none":
            return
        if pipe.target_room == "bonus" and self.built_level.bonus_room is None:
            return
        self._pipe_anim_phase = "entering"
        self._pipe_anim_timer = 0.34
        self._pipe_target = pipe
        self.dino.vel_x = 0.0
        self.dino.vel_y = 0.0
        self.dino.is_ducking = True
        self.dino.x = float(pipe.x + (pipe.width - self.dino.width) * 0.5)
        play_sound("pipe_warp", volume=0.85)

    def _update_pipe_transition(self, dt: float) -> bool:
        if self._pipe_anim_phase == "none":
            return False
        self._pipe_anim_timer -= dt
        if self._pipe_anim_phase == "entering":
            self.dino.y += 140.0 * dt
            if self._pipe_anim_timer <= 0.0 and self._pipe_target is not None:
                pipe = self._pipe_target
                if pipe.target_room == "bonus" and self.built_level.bonus_room is not None:
                    self.room = self.built_level.bonus_room
                    self.floating_texts.append(
                        FloatingText(pipe.exit_x, pipe.exit_y - 34, t("float_secret_room"), (255, 225, 85))
                    )
                else:
                    self.room = self.built_level.main_room
                self.dino.x = float(pipe.exit_x)
                self.dino.y = float(pipe.exit_y + 26.0)
                self.dino.is_ducking = False
                self.dino.last_safe_pos = (pipe.exit_x, pipe.exit_y)
                self.camera.set_bounds(
                    self.room.tilemap.pixel_width,
                    self.room.tilemap.pixel_height,
                    auto_scroll_speed=(0.0 if self.room.is_underground else self.built_level.auto_scroll_speed),
                )
                self.camera.snap_to(
                    self.dino.x + self.dino.width * 0.5,
                    self.dino.y + self.dino.height * 0.5,
                    facing=self.dino.facing,
                )
                self._pipe_anim_phase = "exiting"
                self._pipe_anim_timer = 0.24
        elif self._pipe_anim_phase == "exiting":
            self.dino.y -= 110.0 * dt
            if self._pipe_anim_timer <= 0.0:
                self._pipe_anim_phase = "none"
                self._pipe_target = None
                self.dino.invuln_timer = max(self.dino.invuln_timer, 0.5)
        return True

    # ==================== KIẾM, KỸ NĂNG CHỦ ĐỘNG & VẬT PHẨM ====================

    def _apply_active_sword_slash(self) -> bool:
        slash_rect = self.dino.get_slash_rect()
        if slash_rect is None:
            return False
        if self._upg_sword_lv > 0:
            slash_rect = slash_rect.inflate(self._upg_sword_lv * 24, self._upg_sword_lv * 8)
        hit_any = False
        dino_cx = self.dino.x + self.dino.width * 0.5

        # Chém gục quái vật trong tầm kiếm (Kỵ Sĩ Khiên chặn chém trực diện!)
        for en in list(self.room.enemies):
            if en.alive and slash_rect.colliderect(en.get_rect()):
                if self._upg_sword_lv < 5 and en.blocks_frontal_attack(dino_cx):
                    self._spawn_burst(en.x + en.width * 0.5, en.y + 18, [(135, 232, 255), (255, 255, 255)], count=10)
                    self.floating_texts.append(FloatingText(en.x - 10, en.y - 22, "CHẶN KHIÊN!", (145, 232, 255)))
                    play_sound("block_bump", volume=0.75)
                    hit_any = True
                    continue
                pts = en.on_killed_by_attack()
                self._add_style(14.0)
                self._add_score(pts)
                self.obstacles_destroyed += 1
                self._increment_combo(en.is_aerial)
                self._spawn_burst(
                    en.x + en.width * 0.5, en.y + en.height * 0.5,
                    [(255, 220, 90), (255, 140, 50), (255, 255, 255)], count=14,
                )
                hit_any = True

        # Chém vỡ gạch nứt BRICK ngay trước mặt!
        for c, r, tt, _ in self.room.tilemap.query_solid_tiles(slash_rect):
            if tt == TileType.BRICK and self.room.tilemap.smash_brick_at(c, r):
                self._spawn_brick_debris(c, r)
                self._add_style(6.0)
                self._add_score(4)
                self.obstacles_destroyed += 1
                play_sound("brick_break", volume=0.7)
                hit_any = True

        # Phản đòn (Sword Parry!) đạn từ Quái Pháo hoặc Boss!
        for bp in list(self.enemy_projectiles):
            if not bp.parriable or not bp.is_active_hazard():
                continue
            if slash_rect.colliderect(bp.get_rect().inflate(20, 20)):
                bp.alive = False
                dmg = int(round(44 * self._upg_boss_dmg_mult))
                self.hero_projectiles.append(
                    HeroProjectile(
                        bp.x + bp.width * 0.5,
                        bp.y + bp.height * 0.5,
                        vx=880.0 * self.dino.facing,
                        vy=0.0,
                        radius=18,
                        damage=dmg,
                        color=(255, 225, 80),
                        kind="parried_bolt",
                        pierce=False,
                        world_space=True,
                    )
                )
                self._add_style(26.0)
                self._add_score(16)
                if self.fever.add_gauge(gs.FEVER_PARRY_GAIN):
                    self._trigger_fever_fx()
                self.skill.add_energy(gs.SKILL_NEAR_MISS_CHARGE)
                self._spawn_burst(bp.x + bp.width * 0.5, bp.y + bp.height * 0.5, [(255, 235, 95), (255, 255, 255)], count=18)
                self.floating_texts.append(FloatingText(bp.x, bp.y - 24, f"PARRY! +{dmg}", (255, 230, 80)))
                play_sound("boss_hit", volume=0.7)
                hit_any = True

        if hit_any:
            self.shake_timer = max(self.shake_timer, 0.14)
        return hit_any

    def try_sword_slash(self) -> bool:
        if self.game_over or self.game_won or self.paused or self.dino.sword_charges <= 0:
            return False
        self.dino.sword_charges -= 1
        self.dino.start_sword_slash()
        play_sound("sword_slash", volume=0.85)
        # Đặc quyền Kiếm Thuật Lv.5: Phóng sóng kiếm xuyên phá tầm xa!
        if self._upg_sword_lv >= 5:
            sx = self.dino.x + (self.dino.width if self.dino.facing >= 0 else -12)
            sy = self.dino.y + self.dino.height * 0.45
            self.hero_projectiles.append(
                HeroProjectile(
                    sx, sy, vx=760.0 * self.dino.facing, vy=0.0,
                    radius=16, damage=int(round(24 * self._upg_boss_dmg_mult)),
                    color=(145, 235, 255), kind="sword_wave", pierce=True, world_space=True,
                )
            )
        return self._apply_active_sword_slash()

    def try_activate_skill(self) -> bool:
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

    def _get_projectile_target(self) -> tuple[float, float] | None:
        return None

    def _on_counter_orb_collected(self, ix: float, iy: float) -> None:
        self.skill.add_energy(20.0)
        self._add_score(10)

    def _on_heart_collected(self, ix: float, iy: float) -> None:
        if self.hp < self.max_hp:
            self.hp += 1
            self.floating_texts.append(FloatingText(ix - 24, iy - 24, "+1 HP!", (255, 105, 135)))
        else:
            self._add_score(20)
            self.skill.add_energy(20.0)
            self.floating_texts.append(FloatingText(ix - 24, iy - 24, "MAX HP +20", (255, 195, 120)))

    def _on_lethal_hit(self, source_obj=None) -> bool:
        """Mất 1 Tim + bất tử ngắn (tăng theo Vảy Giáp); thua khi HP về 0."""
        self.hp = max(0, self.hp - 1)
        self.hits_taken += 1
        self.dino.invuln_timer = gs.STORY_HIT_INVULN_SEC + 0.25 * self._upg_armor_lv
        self.style_points *= 0.45
        if self._upg_buff_lv >= 5 and not self._combo_shield_used:
            self._combo_shield_used = True
        else:
            self.combo_count = 0
            self.combo_multiplier = 1
        self.shake_timer = 0.28
        self.flash_timer = 0.24
        play_sound("hit", volume=0.8)
        self.floating_texts.append(FloatingText(self.dino.x, self.dino.y - 28, "-1 HP!", (255, 85, 95)))
        if self.hp <= 0:
            self.game_over = True
            return True
        return False

    def _try_absorb_or_take_hit(self, source_obj=None) -> bool:
        if self.dino.has_shield:
            self.dino.trigger_shield_break()
            self.shield_timer = 0.0
            cx = self.dino.x + self.dino.width * 0.5
            cy = self.dino.y + self.dino.height * 0.5
            self._spawn_burst(cx, cy, [(90, 225, 255), (255, 255, 255)], count=18)
            self.shake_timer = 0.22
            return False
        return self._on_lethal_hit(source_obj)

    def _handle_pit_rescue(self) -> bool:
        """Rơi hố vực / dung nham: mất 1 Tim và dịch chuyển an toàn về bệ gần nhất hoặc Checkpoint!"""
        if self._try_absorb_or_take_hit():
            self._finalize_run(won=False, timeout=False)
            return True
        # Hồi vị trí lên bệ an toàn gần nhất hoặc Checkpoint
        rx, ry = self.dino.last_safe_pos
        if ry > self.room.tilemap.pixel_height - 96:
            rx, ry = self.checkpoint_pos
        self.dino.x = float(rx)
        self.dino.y = float(ry - 18.0)
        self.dino.vel_x = 0.0
        self.dino.vel_y = -240.0
        self.dino.is_ground_pounding = False
        self.dino.is_climbing = False
        self.dino.invuln_timer = max(self.dino.invuln_timer, 1.6)
        self.camera.snap_to(self.dino.x + self.dino.width * 0.5, self.dino.y + self.dino.height * 0.5, self.dino.facing)
        return False

    # ==================== CẬP NHẬT VẬT PHẨM, QUÁI & BẪY ====================

    def _apply_magnet_pull(self, dt: float) -> None:
        if self.magnet_timer > 0.0:
            radius = gs.MAGNET_RADIUS + float(self.dino.passive.get("magnet_radius_bonus", 0.0)) + self._upg_passive_magnet
            pull_spd = gs.MAGNET_PULL_SPEED
        elif self._upg_passive_magnet > 0.0:
            radius = max(gs.COIN_MICRO_MAGNET_RADIUS, self._upg_passive_magnet + 36.0)
            pull_spd = gs.MAGNET_PULL_SPEED * 0.6
        else:
            # Nam châm thụ động nhỏ (micro-magnet 54px) giúp nhặt xu mượt tay ở mọi trạng thái!
            radius = gs.COIN_MICRO_MAGNET_RADIUS
            pull_spd = 260.0
        hb = self.dino.get_rect()
        cx = float(hb.centerx)
        cy = float(hb.centery)
        r2 = radius * radius
        for it in self.room.items:
            if not isinstance(it, Coin) and self._upg_magnet_lv < 5:
                continue
            dx = cx - (it.x + it.width * 0.5)
            dy = cy - (it.y + it.height * 0.5)
            dist2 = dx * dx + dy * dy
            if 1.0 < dist2 <= r2:
                dist = dist2**0.5
                pull = pull_spd * dt
                it.x += (dx / dist) * pull
                it.base_y += (dy / dist) * pull
                it.y = it.base_y

    def check_items(self) -> None:
        dino_rect = self.dino.get_rect()
        passive = self.dino.passive
        dur_mult = self._upg_buff_dur_mult
        coin_pad = gs.COIN_PICKUP_MARGIN * 2
        for it in list(self.room.items):
            item_rect = it.get_rect().inflate(coin_pad, coin_pad) if isinstance(it, Coin) else it.get_rect()
            if not dino_rect.colliderect(item_rect):
                continue
            mult = 2 if (self.x2_timer > 0.0 or self.fever.is_active) else 1
            ix = it.x + it.width * 0.5
            iy = it.y + it.height * 0.5
            if isinstance(it, Coin):
                bonus_coin = (
                    1
                    if (passive.get("bonus_coin_chance", 0.0) > 0.0 and random.random() < float(passive["bonus_coin_chance"]))
                    else 0
                )
                # Mốc Lv.5 Kho Báu Cổ Đại: 15% cơ hội Xu Vàng x3!
                if self._upg_coin_lv >= 5 and random.random() < 0.15:
                    bonus_coin += 2
                self._add_score(it.bonus_points * mult)
                self.coins_earned += (1 + bonus_coin) * mult
                self.skill.add_energy(gs.SKILL_COIN_CHARGE)
                if self.fever.add_gauge(gs.FEVER_COIN_GAIN):
                    self._trigger_fever_fx()
                self._spawn_burst(ix, iy, [(255, 215, 0), (255, 245, 140)], count=7, speed_scale=0.6)
                play_sound("coin", volume=0.68)
            elif isinstance(it, FossilRelicItem):
                is_new = get_profile().collect_fossil(it.fossil_id)
                self._add_style(28.0)
                self._add_score(it.bonus_points)
                self.coins_earned += 12 if is_new else 5
                lbl = "HÓA THẠCH MỚI!" if is_new else "HÓA THẠCH +5 XU"
                self._spawn_burst(ix, iy, [(255, 205, 65), (255, 142, 36), (255, 250, 205)], count=24, speed_scale=1.2)
                self.floating_texts.append(FloatingText(ix - 56, iy - 32, lbl, (255, 224, 92)))
                play_sound("achievement", volume=0.88)
            elif isinstance(it, Shield):
                self.dino.has_shield = True
                self.shield_timer = (gs.SHIELD_BUFF_DURATION + float(passive.get("shield_bonus_sec", 0.0))) * dur_mult
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(70, 210, 255), (200, 245, 255)], count=12)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, SpeedItem):
                self.speed_timer = (gs.SPEED_BUFF_DURATION + float(passive.get("speed_bonus_sec", 0.0))) * dur_mult
                self.slowmo_timer = 0.0
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(255, 120, 40), (255, 220, 80)], count=12)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, X2Item):
                self.x2_timer = (gs.X2_BUFF_DURATION + float(passive.get("x2_bonus_sec", 0.0))) * dur_mult
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(185, 95, 255), (240, 175, 255)], count=12)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, SwordItem):
                self.dino.sword_charges += gs.PLUS_COUNT_SWORD
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(220, 230, 250), (255, 215, 90)], count=12)
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, MagnetItem):
                self.magnet_timer = gs.MAGNET_BUFF_DURATION * dur_mult
                self.dino.magnet_active = True
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(255, 200, 60), (235, 65, 75)], count=14)
                self.floating_texts.append(FloatingText(ix - 36, iy - 24, t("float_magnet"), (255, 220, 80)))
                play_sound("magnet_pickup", volume=0.8)
            elif isinstance(it, SlowMoItem):
                self.slowmo_timer = (gs.SLOWMO_BUFF_DURATION + float(passive.get("slowmo_bonus_sec", 0.0))) * dur_mult
                self.speed_timer = 0.0
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(95, 225, 255), (210, 248, 255)], count=14)
                self.floating_texts.append(FloatingText(ix - 36, iy - 24, t("float_slowmo"), (115, 235, 255)))
                play_sound("slowmo_start", volume=0.8)
            elif isinstance(it, DoubleJumpItem):
                self.double_jump_timer = (
                    gs.DOUBLE_JUMP_BUFF_DURATION + float(passive.get("double_jump_bonus_sec", 0.0))
                ) * dur_mult
                self.dino.double_jump_enabled = True
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(120, 245, 210), (240, 255, 255)], count=14)
                self.floating_texts.append(FloatingText(ix - 40, iy - 24, t("float_double_jump"), (125, 250, 210)))
                play_sound("item_pickup", volume=0.8)
            elif isinstance(it, EnergyOrbItem):
                self.skill.add_energy(gs.SKILL_ORB_CHARGE)
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(85, 235, 255), (255, 255, 255)], count=14)
                self.floating_texts.append(FloatingText(ix - 38, iy - 24, t("float_energy"), (95, 240, 255)))
                play_sound("item_pickup", volume=0.85)
            elif isinstance(it, FeverStarItem):
                self._add_score(it.bonus_points)
                self._spawn_burst(ix, iy, [(255, 220, 75), (255, 115, 195), (255, 255, 255)], count=16)
                if self.fever.add_gauge(gs.FEVER_STAR_GAIN):
                    self._trigger_fever_fx()
                else:
                    self.floating_texts.append(FloatingText(ix - 34, iy - 24, "+FEVER!", (255, 215, 85)))
                play_sound("item_pickup", volume=0.85)
            elif isinstance(it, HeartItem):
                self._spawn_burst(ix, iy, [(255, 85, 115), (255, 200, 215)], count=14)
                self._on_heart_collected(ix, iy)
                play_sound("item_pickup", volume=0.85)
            elif isinstance(it, CounterOrbItem):
                self._spawn_burst(ix, iy, [(255, 190, 60), (255, 95, 65), (255, 255, 255)], count=16)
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
                    msg, col = f"+{gain} {t('coins_label')}!", (255, 225, 75)
                elif roll == "swords":
                    self.dino.sword_charges += 2
                    msg, col = t("float_chest_swords"), (230, 238, 255)
                else:
                    self.dino.has_shield = True
                    self.shield_timer = max(self.shield_timer, 8.0)
                    self.magnet_timer = max(self.magnet_timer, 8.0)
                    self.dino.magnet_active = True
                    msg, col = t("float_chest_combo"), (95, 235, 255)
                self._spawn_burst(ix, iy, [(255, 215, 60), (255, 130, 50), (255, 255, 255)], count=22, speed_scale=1.1)
                self.floating_texts.append(FloatingText(ix - 50, iy - 30, msg, col))
                play_sound("chest_open", volume=0.85)
            self.room.items.remove(it)

        # Kiểm tra 3 Đồng Xu Ngôi Sao (Star Coins!)
        for sc in self.room.star_coins:
            if not sc.collected and dino_rect.colliderect(sc.get_rect()):
                sc.collected = True
                if 0 <= sc.index < 3:
                    self.star_coins_collected[sc.index] = True
                self.coins_earned += 10
                self._add_score(35)
                self.skill.add_energy(25.0)
                self._spawn_burst(sc.x, sc.y, [(255, 225, 60), (255, 255, 210), (255, 155, 50)], count=22, speed_scale=1.15)
                self.floating_texts.append(FloatingText(sc.x - 42, sc.y - 30, t("float_star_coin"), (255, 228, 72)))
                play_sound("achievement", volume=0.8)

    def _update_hazards_and_world(self, dt: float) -> bool:
        """Cập nhật Bẫy Biome, Bệ di chuyển, Cầu sập, Checkpoint, Star Coins & Ô gai/dung nham."""
        self.wind_gust.update(dt, enabled=(self.map_id == "desert" and not self.room.is_underground))
        if self._ice_boost_timer > 0.0:
            self._ice_boost_timer = max(0.0, self._ice_boost_timer - dt)

        for mp in self.room.moving_platforms:
            mp.update(dt)
        for cp in self.room.crumbling_platforms:
            cp.update(dt)
        for chp in self.room.checkpoints:
            chp.update(dt)
        for sc in self.room.star_coins:
            sc.update(dt)

        self._quicksand_slow = False
        in_low_grav = False
        dino_rect = self.dino.get_rect()
        dino_cx = dino_rect.centerx

        # Checkpoint giữa màn (Mốc Lv.5 Trái Tim Khủng Long: hồi +1 HP mỗi khi qua Checkpoint!)
        for chp in self.room.checkpoints:
            if not chp.activated and dino_rect.colliderect(chp.get_rect()):
                chp.activated = True
                self.checkpoint_reached = True
                self.checkpoint_pos = (chp.x - self.dino.width * 0.5, chp.ground_y - self.dino.height)
                if self._upg_max_hp_lv >= 5 and self.hp < self.max_hp:
                    self.hp = min(self.max_hp, self.hp + 1)
                    self.floating_texts.append(FloatingText(chp.x - 36, chp.ground_y - 142, "+1 HP CHECKPOINT!", (255, 118, 145)))
                self._add_score(20)
                self._spawn_burst(chp.x, chp.ground_y - 70, [(85, 245, 155), (255, 230, 85), (255, 255, 255)], count=22)
                self.floating_texts.append(FloatingText(chp.x - 42, chp.ground_y - 115, t("float_checkpoint"), (95, 250, 165)))
                play_sound("checkpoint", volume=0.85)

        for hz in list(self.room.hazards):
            if isinstance(hz, FallingHazard):
                hz.trigger_proximity(dino_cx)
            hz.update(dt)
            hr = hz.get_rect()

            if isinstance(hz, BouncePad):
                if not hz.triggered and dino_rect.colliderect(hr) and self.dino.vel_y >= -40.0:
                    hz.trigger_bounce()
                    boost = -1080.0 if self.dino.is_ground_pounding else -940.0
                    self.dino.trigger_platformer_bounce(boost)
                    play_sound("bounce_pad", volume=0.82)
                    self._spawn_burst(hz.x + hz.width * 0.5, hz.y + 8, [(255, 95, 110), (255, 230, 120)], count=14)
                    self.floating_texts.append(FloatingText(hz.x - 10, hz.y - 24, "BOUNCE!", (255, 215, 95)))
            elif isinstance(hz, QuicksandZone):
                if self.dino.is_on_ground and dino_rect.colliderect(hr.inflate(0, 12)):
                    self._quicksand_slow = True
            elif isinstance(hz, IceBoostPad):
                if not hz.triggered and dino_rect.colliderect(hr.inflate(0, 10)):
                    hz.triggered = True
                    self._ice_boost_timer = 1.6
                    self.dino.vel_x = gs.PLAT_SPRINT_SPEED * 1.18 * self.dino.facing
                    self.dino.invuln_timer = max(self.dino.invuln_timer, 0.45)
                    self._add_score(6)
                    self._spawn_burst(hz.x + hz.width * 0.5, hz.y, [(100, 235, 255), (255, 255, 255)], count=14)
                    self.floating_texts.append(FloatingText(hz.x, hz.y - 26, "ICE BOOST!", (120, 240, 255)))
                    play_sound("item_pickup", volume=0.7)
            elif isinstance(hz, LowGravityZone):
                if dino_rect.colliderect(hr):
                    in_low_grav = True
            elif isinstance(hz, WindTunnelZone):
                if dino_rect.colliderect(hr):
                    self.dino.vel_y = max(hz.lift_vy, self.dino.vel_y - 1650.0 * dt)
                    self.dino.is_on_ground = False
                    self.dino.is_jumping = True
                    self.dino.air_dash_used = False
            elif isinstance(hz, VoidPortal):
                if not hz.triggered and dino_rect.colliderect(hr):
                    hz.triggered = True
                    hz.cooldown = 1.4
                    if hz.target_pos is not None:
                        tx, ty = hz.target_pos
                        self.dino.x = float(tx)
                        self.dino.y = float(ty)
                    else:
                        self.dino.y -= 210.0
                    self.dino.vel_y = -280.0
                    self.dino.is_jumping = True
                    self.dino.is_on_ground = False
                    self.dino.invuln_timer = max(self.dino.invuln_timer, 0.55)
                    self.skill.add_energy(15.0)
                    self._spawn_burst(self.dino.x + 40, self.dino.y + 40, [(195, 95, 255), (255, 215, 85)], count=20)
                    self.floating_texts.append(FloatingText(self.dino.x - 10, self.dino.y - 24, "WARP!", (220, 150, 255)))
                    play_sound("skill_activate", volume=0.72)
            elif hz.damaging:
                if (
                    not self.fever.is_active
                    and not self.skill.is_invincible
                    and not self.skill.is_phantom_mode
                    and self.dino.invuln_timer <= 0.0
                    and dino_rect.colliderect(hr)
                ):
                    if self._try_absorb_or_take_hit(hz):
                        self._finalize_run(won=False, timeout=False)
                        return True

        self.dino.zone_gravity_mult = 0.52 if in_low_grav else 1.0

        # Kiểm tra ô gai (SPIKES) hoặc dung nham (LAVA) trong TileMap
        dmg_tiles = self.room.tilemap.query_damaging_tiles(dino_rect)
        if dmg_tiles:
            is_lava = any(tt == TileType.LAVA for _, _, tt, _ in dmg_tiles)
            if is_lava:
                if self._handle_pit_rescue():
                    return True
            elif (
                not self.fever.is_active
                and not self.skill.is_invincible
                and not self.skill.is_phantom_mode
                and self.dino.invuln_timer <= 0.0
            ):
                if self._try_absorb_or_take_hit():
                    self._finalize_run(won=False, timeout=False)
                    return True
                self.dino.vel_y = -420.0
        return False

    def _update_enemies_and_combat(self, dt: float, inp: PlatformerInput) -> bool:
        """Cập nhật toàn bộ Quái Mario, xử lý Dẫm đầu (Stomp Combo), Đá Mai Rùa & Đạn Quái."""
        world_dt = dt * (0.35 if self.skill.is_frozen_world else (gs.SLOWMO_SPEED_MULTIPLIER if self.slowmo_timer > 0.0 else 1.0))
        player_pos = (self.dino.x + self.dino.width * 0.5, self.dino.y + self.dino.height * 0.5)

        for en in list(self.room.enemies):
            # Chỉ mô phỏng quái nằm gần camera (tối ưu hiệu năng 60 FPS & không rơi vực sớm trước khi thấy!)
            if abs(en.x - self.dino.x) > 1450.0 and not en.is_sliding_shell():
                continue
            shots = en.update(world_dt, self.room.tilemap, player_pos=player_pos)
            if shots:
                self.enemy_projectiles.extend(shots)

        # Mai Rùa trượt tốc độ cao (Shell Bowling!) húc văng mọi quái khác trên đường!
        sliding_shells = [e for e in self.room.enemies if isinstance(e, ShellEnemy) and e.is_sliding_shell()]
        for sh in sliding_shells:
            sr = sh.get_rect()
            for other in list(self.room.enemies):
                if other is sh or not other.alive or other.squashed_timer > 0.0:
                    continue
                if sr.colliderect(other.get_rect()):
                    pts = other.on_killed_by_attack()
                    sh.shell_combo_kills += 1
                    bonus = pts * sh.shell_combo_kills
                    self._add_score(bonus)
                    self.coins_earned += min(4, sh.shell_combo_kills)
                    self.obstacles_destroyed += 1
                    self._increment_combo(other.is_aerial)
                    self.skill.add_energy(10.0)
                    if self.fever.add_gauge(12.0):
                        self._trigger_fever_fx()
                    self._spawn_burst(other.x + other.width * 0.5, other.y + other.height * 0.5, [(255, 225, 70), (95, 240, 165)], count=14)
                    self.floating_texts.append(
                        FloatingText(other.x, other.y - 24, f"{t('float_shell_combo')} x{sh.shell_combo_kills}!", (255, 225, 75))
                    )
                    play_sound("stomp", volume=0.75)

        # Va chạm Dino với Quái + Ghi nhận né vượt an toàn cho nhiệm vụ dodge_obstacles / dodge_aerial!
        dino_rect = self.dino.get_rect()
        for en in list(self.room.enemies):
            if not en.alive or en.squashed_timer > 0.0:
                continue
            er = en.get_rect()
            oid_pass = id(en)
            if oid_pass not in self._passed_enemy_ids and dino_rect.left > er.right + 16:
                self._passed_enemy_ids.add(oid_pass)
                self._increment_combo(en.is_aerial)
                self._add_style(8.0)
                self._add_score(5)
            # Near-miss kiểm tra cho quái gần sát
            if not self.fever.is_active and not self.skill.is_invincible and self.fever.check_near_miss(dino_rect, en):
                self._add_style(14.0)
                self._add_score(6)
                self.skill.add_energy(gs.SKILL_NEAR_MISS_CHARGE)
                if self.fever.add_gauge(gs.FEVER_NEAR_MISS_GAIN):
                    self._trigger_fever_fx()
                else:
                    self.floating_texts.append(FloatingText(self.dino.x + 10, self.dino.y - 26, t("float_near_miss"), (255, 165, 230)))

            if not dino_rect.colliderect(er):
                continue

            # FEVER / Kỹ năng bất tử / Đóng băng -> húc tan quái lấy Xu!
            if self.fever.is_active or self.skill.is_invincible or self.skill.is_frozen_world:
                pts = en.on_killed_by_attack()
                self._add_score(pts)
                self.coins_earned += 2
                self.obstacles_destroyed += 1
                self._increment_combo(en.is_aerial)
                self._spawn_burst(en.x + en.width * 0.5, en.y + en.height * 0.5, [(255, 225, 75), (255, 255, 255)], count=14)
                continue

            if self.skill.is_phantom_mode:
                oid = id(en)
                if oid not in self.skill._phased_obs_ids:
                    self.skill._phased_obs_ids.add(oid)
                    self._add_score(15)
                    self.coins_earned += 3
                    self.floating_texts.append(FloatingText(en.x, en.y - 16, "PHASE +15!", (200, 130, 255)))
                continue

            # Mai Rùa đang nằm yên -> chạm vào là ĐÁ MAI TRƯỢT CỰC ĐÃ!
            if isinstance(en, ShellEnemy) and en.state == "shell_idle":
                kick_dir = 1 if (en.x + en.width * 0.5) >= dino_rect.centerx else -1
                en.kick(kick_dir)
                self._add_score(8)
                self.floating_texts.append(FloatingText(en.x, en.y - 22, "KICK!", (110, 245, 155)))
                play_sound("stomp", volume=0.78)
                continue

            # DẪM ĐẦU QUÁI KIỂU MARIO (Stomp!)
            is_above = (
                (self.dino.vel_y >= -20.0 or self.dino.is_ground_pounding)
                and (not self.dino.is_on_ground or self.dino.is_ground_pounding)
                and (dino_rect.bottom <= er.top + int(er.height * 0.68))
            )
            if is_above:
                strong_stomp = self.dino.is_ground_pounding
                ok, pts = en.on_stomped(strong=strong_stomp)
                if ok:
                    self.dino.stomp_combo += 1
                    self.enemies_stomped += 1
                    self.obstacles_destroyed += 1
                    self._increment_combo(en.is_aerial)
                    self._add_style(16.0)
                    stomp_mult = 2 if (self._upg_stomp_lv >= 5 and self.dino.stomp_combo >= 2) else 1
                    total_pts = pts * min(4, self.dino.stomp_combo) * (2 if strong_stomp else 1) * stomp_mult
                    self._add_score(total_pts)
                    if self.dino.stomp_combo >= 2:
                        self.coins_earned += self.dino.stomp_combo
                    # Sóng chấn động Dẫm Đầu (stomp_shockwave): hất gục quái kế bên!
                    if self._upg_stomp_lv > 0:
                        rad = 36 + 16 * self._upg_stomp_lv
                        shock_r = er.inflate(rad * 2, rad)
                        for near_en in list(self.room.enemies):
                            if near_en is en or not near_en.alive or near_en.squashed_timer > 0.0:
                                continue
                            if shock_r.colliderect(near_en.get_rect()):
                                spts = near_en.on_killed_by_attack()
                                self.obstacles_destroyed += 1
                                self._add_score(spts)
                                self._spawn_burst(near_en.x + near_en.width * 0.5, near_en.y + 18, [(255, 200, 68), (255, 118, 52)], count=10)
                    self.skill.add_energy(gs.SKILL_DODGE_CHARGE)
                    if self.fever.add_gauge(gs.FEVER_DODGE_GAIN):
                        self._trigger_fever_fx()
                    self.dino.trigger_stomp_bounce(jump_held=inp.jump_held)
                    self.dino.air_dash_used = False
                    lbl = f"{t('float_stomp')} x{self.dino.stomp_combo}!" if self.dino.stomp_combo > 1 else f"{t('float_stomp')} +{total_pts}"
                    self._spawn_burst(en.x + en.width * 0.5, er.top, [(255, 225, 75), (255, 255, 255)], count=14)
                    self.floating_texts.append(FloatingText(en.x - 10, er.top - 26, lbl, (255, 228, 75)))
                    play_sound("stomp", volume=0.82)
                    self.shake_timer = max(self.shake_timer, 0.12 if strong_stomp else 0.07)
                    continue

            # Chạm hông / quái gai -> mất máu hoặc vỡ Khiên
            if en.is_hazardous() and self.dino.invuln_timer <= 0.0:
                if self._try_absorb_or_take_hit(en):
                    self._finalize_run(won=False, timeout=False)
                    return True
                # Đẩy nhẹ lùi tránh kẹt hitbox
                push_dir = -1 if dino_rect.centerx < er.centerx else 1
                self.dino.vel_x = 240.0 * push_dir
                self.dino.vel_y = -320.0

        self.room.enemies = [e for e in self.room.enemies if e.alive]

        # Cập nhật đạn Quái Pháo & kiểm tra trúng Dino
        for bp in list(self.enemy_projectiles):
            bp.update(world_dt)
            if not bp.alive or not bp.is_active_hazard():
                continue
            if dino_rect.colliderect(bp.get_rect()):
                if self.fever.is_active or self.skill.is_invincible or self.skill.is_phantom_mode or (self._upg_dash_lv >= 5 and self.dino.dash_timer > 0.0):
                    bp.alive = False
                    if self.fever.is_active and self._upg_fever_lv >= 5:
                        self.coins_earned += 2
                    self._spawn_burst(bp.x, bp.y, [(255, 225, 85), (255, 255, 255)], count=10)
                    continue
                if self.dino.invuln_timer <= 0.0:
                    bp.alive = False
                    if self._try_absorb_or_take_hit(bp):
                        self._finalize_run(won=False, timeout=False)
                        return True
        self.enemy_projectiles = [bp for bp in self.enemy_projectiles if bp.alive]
        return False

    def _update_skill_and_projectiles(self, dt: float) -> None:
        new_projs = self.skill.update(dt, self.dino, camera_x=self.camera.x)
        if new_projs:
            self.hero_projectiles.extend(new_projs)
        self.fever.update(dt)

        self.dino.phantom_mode = self.skill.is_phantom_mode
        if self.skill.is_colossal_mode != self.dino.colossal_mode or self.dino.pending_colossal:
            self.dino.set_colossal_mode(self.skill.is_colossal_mode, self.room.tilemap)
        self.dino.flight_mode = self.skill.is_flight_mode

        # Vùng sát thương kỹ năng quét quái + đập gạch nứt!
        dmg_zone = self.skill.get_damage_zone(self.dino)
        if dmg_zone is not None:
            for en in list(self.room.enemies):
                if en.alive and dmg_zone.colliderect(en.get_rect()):
                    pts = en.on_killed_by_attack()
                    self._add_score(pts)
                    self.coins_earned += 1
                    self.obstacles_destroyed += 1
                    self._increment_combo(en.is_aerial)
                    self._spawn_burst(en.x + en.width * 0.5, en.y + en.height * 0.5, [self.skill.skill_color, (255, 255, 255)], count=14)
            if self.skill.skill_id in ("plasma_beam", "colossal_slime", "inferno_dash", "primal_roar"):
                for c, r, tt, _ in self.room.tilemap.query_solid_tiles(dmg_zone):
                    if tt == TileType.BRICK and self.room.tilemap.smash_brick_at(c, r):
                        self._spawn_brick_debris(c, r)
                        self.obstacles_destroyed += 1

        # Đạn Hero
        target_pos = self._get_projectile_target()
        for proj in list(self.hero_projectiles):
            proj.update(dt, target_pos=target_pos)
            if not proj.alive:
                continue
            pr = proj.get_rect()
            for en in list(self.room.enemies):
                if en.alive and pr.colliderect(en.get_rect()):
                    pts = en.on_killed_by_attack()
                    self._add_score(pts)
                    self.coins_earned += 1
                    self.obstacles_destroyed += 1
                    self._increment_combo(en.is_aerial)
                    self._spawn_burst(en.x + en.width * 0.5, en.y + en.height * 0.5, [proj.color, (255, 255, 255)], count=12)
                    if not proj.pierce:
                        proj.alive = False
                        break
        self.hero_projectiles = [p for p in self.hero_projectiles if p.alive]

    # ==================== VÒNG LẶP MÔ PHỎNG & HOÀN THÀNH ====================

    def _can_grab_flagpole(self) -> tuple[bool, str]:
        """Hook để StoryGameSession khóa Cột Cờ Đích khi chưa hoàn thành nhiệm vụ màn chơi!"""
        return True, ""

    def _on_flagpole_victory(self) -> None:
        self._finalize_run(won=True, timeout=False)

    def _update_extra(self, dt: float, inp: PlatformerInput) -> bool:
        """Hook cho StoryGameSession (Boss 2D Arena, đồng hồ đếm ngược, cắt cảnh)."""
        return False

    def _finalize_run(self, won: bool = False, timeout: bool = False) -> None:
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
                self.dino.x + 40, self.dino.y + 30,
                [(255, 215, 0), (100, 255, 140), (80, 210, 255)], count=34, speed_scale=1.3,
            )
        elif timeout:
            play_sound("score", volume=0.8)
        else:
            self.shake_timer = 0.30
            self.flash_timer = gs.GAME_OVER_FLASH_DURATION
            play_sound("gameover", volume=0.85)
            self._spawn_burst(
                self.dino.x + 40, self.dino.y + 40, PARTICLE_COLORS, count=26, speed_scale=1.1
            )

        if self.mode != "story":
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

    def update(self, inp: Optional[PlatformerInput] = None, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        if inp is None:
            inp = PlatformerInput()

        self.particle_pool.update(dt)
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

        # Hoạt ảnh trượt Cột Cờ Về Đích kiểu Mario!
        if self._flagpole_sliding and self.room.goal_flagpole is not None:
            flag = self.room.goal_flagpole
            flag.update(dt)
            target_y = flag.ground_y - self.dino.height
            self.dino.x = flag.x - self.dino.width * 0.5
            self.dino.y = min(target_y, self.dino.y + 340.0 * dt)
            self.dino.vel_x = 0.0
            self.dino.vel_y = 0.0
            self._flagpole_done_timer -= dt
            self.camera.update(self.dino.x + 40, self.dino.y + 40, 1, True, False, dt)
            if flag.crossed and self._flagpole_done_timer <= 0.0:
                self._flagpole_sliding = False
                self._on_flagpole_victory()
            return

        # Hoạt ảnh chui Ống Warp Pipe
        if self._update_pipe_transition(dt):
            self.room.tilemap.update(dt)
            self.ui.update(0.0, dt=dt)
            return

        # Buff timers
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
        if self.double_jump_timer > 0.0:
            self.double_jump_timer = max(0.0, self.double_jump_timer - dt)
            if self.double_jump_timer <= 0.0:
                self.dino.double_jump_enabled = False

        # Tính hệ số tốc độ cho Dino
        spd_mult = self._dash_speed_bonus
        if self.speed_timer > 0.0:
            spd_mult *= gs.SPEED_BUFF_MULTIPLIER
        if self.fever.is_active:
            spd_mult *= gs.FEVER_SPEED_MULTIPLIER
        if self.skill.speed_multiplier > 1.0:
            spd_mult *= min(1.25, self.skill.speed_multiplier)
        if self._ice_boost_timer > 0.0:
            spd_mult *= 1.18
        if self._quicksand_slow:
            spd_mult *= 0.62
        inp.speed_mult = spd_mult
        inp.dash_cooldown_sec = self._dash_cooldown_sec
        if self.wind_gust.active_timer > 0.0:
            inp.wind_vx = 180.0 * self.wind_gust.direction

        if self.style_points > 0.0:
            self.style_points = max(0.0, self.style_points - 4.2 * dt)
        if self._flag_lock_toast_cd > 0.0:
            self._flag_lock_toast_cd = max(0.0, self._flag_lock_toast_cd - dt)

        self._sim_tick += 1
        self.elapsed_time += dt
        self.room.tilemap.update(dt)

        # Kiểm tra người chơi đứng trên miệng Ống Warp Pipe & bấm Xuống!
        dino_rect = self.dino.get_rect()
        if self.dino.is_on_ground and (inp.down_pressed or inp.move_y > 0):
            for pipe in self.room.warp_pipes:
                if pipe.can_enter(dino_rect):
                    self._start_pipe_warp(pipe)
                    return

        # Mô phỏng vật lý Mario Platformer
        step_ev = self.dino.step_platformer(
            inp,
            self.room.tilemap,
            moving_platforms=self.room.moving_platforms,
            crumbling_platforms=self.room.crumbling_platforms,
            warp_pipes=self.room.warp_pipes,
            dt=dt,
        )

        # Chế độ Auto-Scroll (turbo_run): đẩy nhẹ nếu Dino tụt sát mép trái Camera
        if self.camera.auto_scroll_speed > 0.0 and self.dino.x < self.camera.x + 12.0:
            self.dino.x = self.camera.x + 12.0
            self.dino.vel_x = max(self.dino.vel_x, self.camera.auto_scroll_speed)

        # Phản hồi sự kiện vật lý (húc gạch ?, đập vỡ Brick, bật tường, bụi phanh/chân)
        for col, row in step_ev.bumped_blocks:
            self._handle_bumped_block(col, row)
        for col, row in step_ev.smashed_bricks:
            self._spawn_brick_debris(col, row)
            self._add_score(5)
            self.obstacles_destroyed += 1
            play_sound("brick_break", volume=0.78)
        if step_ev.landed_from_pound:
            self.shake_timer = max(self.shake_timer, 0.16)
            self._spawn_burst(self.dino.x + 40, self.dino.y + self.dino.height, [(255, 225, 110), self.map_cfg.dust_color], count=16)
            self.floating_texts.append(FloatingText(self.dino.x - 6, self.dino.y - 24, t("float_ground_pound"), (255, 215, 75)))
        if step_ev.wall_jumped:
            self._spawn_burst(self.dino.x + 40, self.dino.y + 44, [(235, 242, 255), *self.dino.trail_colors], count=10, speed_scale=0.7)
        if step_ev.double_jumped:
            self.double_jumps_used += 1
            self._spawn_burst(self.dino.x + 40, self.dino.y + self.dino.height - 6, [(120, 245, 255), (255, 255, 255)], count=12, speed_scale=0.65)
        if step_ev.dashed:
            self._add_style(10.0)
            self._spawn_burst(self.dino.x + 40, self.dino.y + 44, [(95, 245, 195), (255, 255, 255), *self.dino.trail_colors], count=14, speed_scale=0.9)
        if step_ev.landed or step_ev.skidded:
            col = random.choice([self.map_cfg.dust_color, *self.dino.trail_colors])
            self.particle_pool.emit_dust(self.dino.x + 40, self.dino.y + self.dino.height - 4, color=col, vx_dir=-self.dino.facing, count=4)
        elif self.dino.is_on_ground and abs(self.dino.vel_x) > 120.0:
            self._dust_accum += dt
            if self._dust_accum >= 0.11:
                self._dust_accum = 0.0
                col = random.choice(self.dino.trail_colors) if self.dino.folder != "dino" else self.map_cfg.dust_color
                self.particle_pool.emit_dust(self.dino.x + 40, self.dino.y + self.dino.height - 4, color=col, vx_dir=-self.dino.facing, count=1)

        # Ghi nhận quãng đường tiến về trước -> cộng điểm khám phá mượt mà!
        if self.dino.x > self._max_x_reached:
            delta_x = self.dino.x - self._max_x_reached
            self._max_x_reached = self.dino.x
            self.distance_traveled += delta_x
            if int(self.distance_traveled // 48) > int((self.distance_traveled - delta_x) // 48):
                self._add_score(1)

        # Streaming vô tận cho Solo Endless / Time Attack!
        if self.mode in ("endless", "time_attack") and not self.room.is_underground:
            if self.dino.x > self.room.tilemap.pixel_width - 1500.0:
                append_endless_chunk(self.room, self.map_id, self._rng)
                self.camera.world_w = self.room.tilemap.pixel_width

        # Rơi xuống hố vực
        if self.dino.y > self.room.tilemap.pixel_height + 44:
            if self._handle_pit_rescue():
                return

        # Vật phẩm, Nam châm, Bẫy, Quái, Skill & Kiếm
        for it in self.room.items:
            it.update(dt=dt)
        self._apply_magnet_pull(dt)
        self.check_items()

        if self._update_hazards_and_world(dt):
            return
        self._update_skill_and_projectiles(dt)
        self._apply_active_sword_slash()
        if self._update_enemies_and_combat(dt, inp):
            return

        # Chạm Cột Cờ Về Đích (kiểm tra khóa nhiệm vụ nếu là màn Cốt Truyện!)
        if self.room.goal_flagpole is not None and not self.room.goal_flagpole.reached:
            flag = self.room.goal_flagpole
            if self.dino.get_rect().colliderect(flag.get_pole_rect()):
                can_win, lock_reason = self._can_grab_flagpole()
                if not can_win:
                    if self._flag_lock_toast_cd <= 0.0:
                        self._flag_lock_toast_cd = 1.4
                        self.floating_texts.append(
                            FloatingText(flag.x - 86, self.dino.y - 36, lock_reason or "CHƯA ĐỦ NHIỆM VỤ!", (255, 118, 118))
                        )
                        play_sound("block_bump", volume=0.72)
                else:
                    ratio = flag.trigger_grab(self.dino.y + self.dino.height * 0.5)
                    bonus_pts = int(round(30 + ratio * 90))
                    bonus_coins = int(round(8 + ratio * 18))
                    self._add_score(bonus_pts, charge_gauges=False)
                    self.coins_earned += bonus_coins
                    self._flagpole_sliding = True
                    self._flagpole_done_timer = 0.65
                    lbl = t("float_top_flag") if ratio >= 0.85 else f"FLAG +{bonus_pts}!"
                    self._spawn_burst(flag.x, self.dino.y + 20, [(255, 220, 60), (95, 245, 165), (255, 85, 110)], count=36, speed_scale=1.35)
                    self.floating_texts.append(FloatingText(flag.x - 56, self.dino.y - 30, lbl, (255, 228, 75)))
                    play_sound("flagpole", volume=0.88)
                    return

        # Hook mở rộng cho Story Boss Arena
        if self._update_extra(dt, inp):
            return

        # Cập nhật Camera2D & HUD
        self.camera.update(
            self.dino.x + self.dino.width * 0.5,
            self.dino.y + self.dino.height * 0.5,
            self.dino.facing,
            self.dino.is_on_ground,
            self.dino.is_climbing,
            dt,
        )
        self.ui.update(0.0, dt=dt)

    # ==================== RENDER THẾ GIỚI & HUD ====================

    def _draw_extra_world(self, cam_offset: tuple[int, int]) -> None:
        return

    def _draw_world_lighting(self, cam_offset: tuple[int, int]) -> None:
        return

    def _draw_extra_hud(self, mouse_pos: Optional[tuple[int, int]] = None) -> None:
        return

    def _find_shadow_floor_y(self) -> Optional[int]:
        """Dò nhanh mặt gạch gần nhất bên dưới chân Dino để vẽ bóng đổ chính xác."""
        r = self.dino.get_rect()
        ts = self.room.tilemap.tile_size
        col = max(0, min(self.room.tilemap.cols - 1, r.centerx // ts))
        start_row = max(0, r.bottom // ts)
        for row in range(start_row, min(self.room.tilemap.rows, start_row + 6)):
            tt = self.room.tilemap.get_tile(col, row)
            if tt in (TileType.SOLID, TileType.ICE, TileType.CONVEYOR_R, TileType.CONVEYOR_L, TileType.ONE_WAY, TileType.BRICK, TileType.QUESTION, TileType.QUESTION_MULTI, TileType.USED_BLOCK):
                return row * ts
        return None

    def _get_course_progress(self) -> float:
        if self.room.goal_flagpole is not None:
            return max(0.0, min(1.0, self.dino.x / max(1.0, self.room.goal_flagpole.x)))
        return max(0.0, min(1.0, self.dino.x / max(1.0, float(self.room.tilemap.pixel_width))))

    def _draw_debug_hitboxes(self, cam_offset: tuple[int, int]) -> None:
        """Chế độ Debug Hitbox (F3): vẽ khung hitbox thật, tile rắn, khối ?, coin, quái & thông số."""
        if not self.debug_hitboxes:
            return
        from src.core.utils import get_cached_font

        ox, oy = cam_offset
        tm = self.room.tilemap
        ts = tm.tile_size
        c0 = max(0, ox // ts - 1)
        c1 = min(tm.cols - 1, (ox + gs.SCREEN_WIDTH) // ts + 1)
        r0 = max(0, oy // ts - 1)
        r1 = min(tm.rows - 1, (oy + gs.SCREEN_HEIGHT) // ts + 1)
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                tt = tm.get_tile(c, r)
                if tt == TileType.EMPTY:
                    continue
                sx, sy = c * ts - ox, r * ts - oy
                if tt in (TileType.QUESTION, TileType.QUESTION_MULTI, TileType.BRICK):
                    pygame.draw.rect(self.screen, (255, 225, 60), (sx, sy, ts, ts), 2)
                elif tt == TileType.ONE_WAY:
                    pygame.draw.rect(self.screen, (95, 195, 255), (sx, sy, ts, 16), 1)
                elif tt in (TileType.SPIKES, TileType.LAVA):
                    pygame.draw.rect(self.screen, (255, 60, 80), (sx, sy, ts, ts), 2)
                elif tm.is_solid(c, r):
                    pygame.draw.rect(self.screen, (70, 145, 255), (sx, sy, ts, ts), 1)

        for it in self.room.items:
            ir = it.get_rect().move(-ox, -oy)
            if ir.right >= -20 and ir.left <= gs.SCREEN_WIDTH + 20:
                pygame.draw.rect(self.screen, (255, 235, 70), ir, 1)
        for en in self.room.enemies:
            er = en.get_rect().move(-ox, -oy)
            pygame.draw.rect(self.screen, (255, 75, 90), er, 2)
        for hz in self.room.hazards:
            hr = hz.get_rect().move(-ox, -oy)
            pygame.draw.rect(self.screen, (255, 110, 45), hr, 1)

        dr = self.dino.get_rect()
        pygame.draw.rect(self.screen, (60, 255, 115), dr.move(-ox, -oy), 2)

        f = get_cached_font("vn", 15, bold=True)
        lines = [
            f"DEBUG F3 | tick={self._sim_tick} scale={self.dino.scale:.1f}x",
            f"hitbox={dr.w}x{dr.h} duck={int(self.dino.is_ducking)} big={int(self.dino.colossal_mode)} pend={int(self.dino.pending_colossal)} fvr={int(self.fever.is_active)}",
            f"pos=({dr.centerx},{dr.bottom}) vel=({self.dino.vel_x:.0f},{self.dino.vel_y:.0f})",
        ]
        bw, bh = 370, 18 * len(lines) + 12
        bx, by = gs.SCREEN_WIDTH - bw - 10, gs.SCREEN_HEIGHT - bh - 10
        panel = get_overlay_surface(bw, bh, (10, 14, 24, 200))
        self.screen.blit(panel, (bx, by))
        pygame.draw.rect(self.screen, (60, 255, 115), (bx, by, bw, bh), 1, border_radius=6)
        for i, line in enumerate(lines):
            self.screen.blit(f.render(line, True, (150, 255, 185)), (bx + 8, by + 6 + i * 18))

    def draw(self, mouse_pos: Optional[tuple[int, int]] = None) -> None:
        eff_shake = self.shake_timer if getattr(get_settings(), "screen_shake_enabled", True) else 0.0
        cam_ox, cam_oy = self.camera.get_offset(eff_shake)
        cam_offset = (int(round(cam_ox)), int(round(cam_oy)))

        # 1. Nền Parallax chuẩn Camera2D
        self.ui.draw_environment_camera(
            self.screen,
            camera_x=float(cam_ox),
            camera_y=float(cam_oy),
            map_id=self.map_id,
            is_underground=self.room.is_underground,
        )

        # 2. Lưới TileMap (Đất, Băng, Cầu 1 chiều, Thang, Gạch ?, Gạch vỡ, Gai, Dung nham)
        self.room.tilemap.draw(self.screen, cam_ox, cam_oy, time_sec=self.elapsed_time)

        # 3. Bệ di chuyển, Cầu sập, Cờ Checkpoint, Cột Cờ Đích, Ống Warp Pipe
        for mp in self.room.moving_platforms:
            mp.draw(self.screen, cam_offset)
        for cp in self.room.crumbling_platforms:
            cp.draw(self.screen, cam_offset)
        for chp in self.room.checkpoints:
            chp.draw(self.screen, cam_offset)
        if self.room.goal_flagpole is not None:
            can_win, lock_reason = self._can_grab_flagpole()
            self.room.goal_flagpole.draw(self.screen, cam_offset, locked_reason=("" if can_win else lock_reason))

        dino_rect = self.dino.get_rect()
        for pipe in self.room.warp_pipes:
            show_p = self.dino.is_on_ground and pipe.can_enter(dino_rect) and self._pipe_anim_phase == "none"
            prompt_lbl = t("prompt_pipe_up") if self.room.is_underground else t("prompt_pipe_down")
            pipe.draw(self.screen, cam_offset, show_prompt=show_p, prompt_text=prompt_lbl)

        # 4. Bẫy Biome, Hạt bụi, Vật phẩm, Star Coins, Quái Mario
        for hz in self.room.hazards:
            hz.draw(self.screen, cam_offset)
        for d in self.dust_particles:
            d.draw(self.screen, cam_offset)
        for it in self.room.items:
            it.draw(self.screen, cam_offset)
        for sc in self.room.star_coins:
            sc.draw(self.screen, cam_offset)
        for en in self.room.enemies:
            en.draw(self.screen, cam_offset)

        # 5. Boss & đạn Quái/Boss
        self._draw_extra_world(cam_offset)
        for bp in self.enemy_projectiles:
            bp.draw(self.screen, cam_offset)

        # 6. Nhân vật Dino, VFX Skill, Đạn Hero, Hạt nổ & Chữ nổi
        self.dino.draw(self.screen, cam_offset, shadow_floor_y=self._find_shadow_floor_y())
        self.skill.draw_vfx(self.screen, self.dino, cam_offset)
        for proj in self.hero_projectiles:
            proj.draw(self.screen, cam_offset)
        self.particle_pool.draw(self.screen, cam_offset)
        for p in self.particles:
            p.draw(self.screen, cam_offset)
        for ft in self.floating_texts:
            ft.draw(self.screen, cam_offset)
        self.wind_gust.draw(self.screen)

        if self.slowmo_timer > 0.0:
            self.ui.draw_slowmo_overlay(self.screen)
        self._draw_world_lighting(cam_offset)
        self.fever.draw_overlay(self.screen)

        if self.flash_timer > 0.0:
            self.screen.blit(get_overlay_surface(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, (255, 60, 40, 85)), (0, 0))

        # 7. HUD
        extra = None
        if self.mode == "time_attack":
            mins = int(self.time_remaining) // 60
            secs = int(self.time_remaining) % 60
            extra = f"{t('time')}: {mins:02d}:{secs:02d}"
        else:
            extra = t(self.map_cfg.name_key)

        s_rank, s_pct = self._get_style_rank()
        self.ui.draw_score(
            self.screen,
            score=self.score,
            highscore=self.highscore,
            coins_run=self.coins_earned,
            combo_mult=self.combo_multiplier,
            extra_line=extra,
            style_rank=s_rank if self.style_points >= 18.0 else "",
            style_bonus_pct=s_pct,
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
            origin_y=84 if self.mode == "story" else 56,
        )
        self.ui.draw_platformer_hud(
            self.screen,
            hp=self.hp,
            max_hp=self.max_hp,
            star_coins=self.star_coins_collected,
            show_hearts=(self.mode != "story"),
            show_star_coins=(self.mode in ("story", "classic")),
            stomp_combo=self.dino.stomp_combo,
            checkpoint_reached=self.checkpoint_reached,
            is_autoscroll=(self.camera.auto_scroll_speed > 0.0),
        )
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
                self.fever.active_timer / max(0.01, self.fever.duration)
                if self.fever.is_active
                else 0.0
            ),
            skill_max_energy=self.skill.max_energy,
            fever_max_gauge=self.fever.max_gauge,
            dash_cd=self.dino.dash_cooldown,
            dash_max_cd=self._dash_cooldown_sec,
        )
        self._draw_extra_hud(mouse_pos=mouse_pos)
        self._draw_debug_hitboxes(cam_offset)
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
        elif self.game_won and self.mode != "story":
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
        elif self.game_over and self.mode != "story":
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

    # ==================== ĐỌC BÀN PHÍM + CẢM ỨNG 4 HƯỚNG ====================

    def _gather_input(
        self,
        jump_pressed: bool,
        jump_released: bool,
        down_pressed: bool,
        dash_pressed: bool = False,
    ) -> PlatformerInput:
        keys = pygame.key.get_pressed()
        left = bool(keys[pygame.K_LEFT] or keys[pygame.K_a] or self.touch.is_left)
        right = bool(keys[pygame.K_RIGHT] or keys[pygame.K_d] or self.touch.is_right)
        up = bool(keys[pygame.K_UP] or keys[pygame.K_w] or self.touch.is_up)
        down = bool(keys[pygame.K_DOWN] or keys[pygame.K_s] or self.touch.is_down)
        jump_held = bool(keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w] or self.touch.is_jumping_held)

        mx = (1 if right else 0) - (1 if left else 0)
        my = (1 if down else 0) - (1 if up else 0)
        return PlatformerInput(
            move_x=mx,
            move_y=my,
            jump_pressed=(jump_pressed or self.touch.jump_just_pressed),
            jump_held=jump_held,
            jump_released=(jump_released or self.touch.jump_just_released),
            down_pressed=(down_pressed or self.touch.down_just_pressed),
            dash_pressed=dash_pressed,
            dash_cooldown_sec=self._dash_cooldown_sec,
        )

    async def run(self) -> str:
        """Vòng lặp Solo DinoRacer Platformer chuẩn async (Pygbag + Desktop + Mobile)."""
        self.reset()
        running = True

        while running:
            dt = min(self.clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
            self.touch.reset_frame_flags()
            mouse_pos = get_virtual_mouse_pos()
            jump_pressed = False
            jump_released = False
            down_pressed = False
            dash_pressed = False

            for event in pygame.event.get():
                if self.dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    return "quit_app"

                if self.show_tutorial:
                    dismiss = False
                    if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE):
                        dismiss = True
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        if self.ui.tutorial_btn_rect.collidepoint(map_event_pos(event.pos)):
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
                    elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN):
                        if event.type == pygame.MOUSEBUTTONDOWN and event.button != 1:
                            continue
                        pos = (
                            map_event_pos(event.pos)
                            if event.type == pygame.MOUSEBUTTONDOWN
                            else self.dm.finger_to_virtual(event.x, event.y)
                        )
                        act = self.ui.hit_test_pause(pos)
                        if act == "resume":
                            self.paused = False
                        elif act == "restart":
                            self.reset()
                        elif act == "menu":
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
                    elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN):
                        if event.type == pygame.MOUSEBUTTONDOWN and event.button != 1:
                            continue
                        pos = (
                            map_event_pos(event.pos)
                            if event.type == pygame.MOUSEBUTTONDOWN
                            else self.dm.finger_to_virtual(event.x, event.y)
                        )
                        act = self.ui.hit_test_gameover(pos)
                        if act == "restart":
                            self.reset()
                        elif act == "menu":
                            return "menu"
                    continue

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.ui.is_pause_button_clicked(map_event_pos(event.pos)):
                        self.paused = True
                        self.touch.clear_all()
                        play_sound("pause", volume=0.7)
                        continue
                elif event.type == pygame.FINGERDOWN:
                    if self.ui.is_pause_button_clicked(self.dm.finger_to_virtual(event.x, event.y)):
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
                    if event.key == pygame.K_F3:
                        self.debug_hitboxes = not self.debug_hitboxes
                    elif event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        jump_pressed = True
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        down_pressed = True
                    elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_l):
                        dash_pressed = True
                    elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                        tap_dir = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
                        if tap_dir == self._last_tap_dir and (self.elapsed_time - self._last_tap_time) <= 0.24:
                            dash_pressed = True
                            self._last_tap_time = -10.0
                        else:
                            self._last_tap_dir = tap_dir
                            self._last_tap_time = self.elapsed_time
                    elif event.key in (pygame.K_t, pygame.K_j, pygame.K_f):
                        self.try_sword_slash()
                    elif event.key in (pygame.K_q, pygame.K_e):
                        self.try_activate_skill()
                    elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                        self.paused = True
                        self.touch.clear_all()
                        play_sound("pause", volume=0.7)
                elif event.type == pygame.KEYUP:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        jump_released = True

            if not self.paused and not self.game_over and not self.game_won and not self.show_tutorial:
                if self.touch.sword_just_pressed:
                    self.try_sword_slash()
                if self.touch.skill_just_pressed:
                    self.try_activate_skill()

            inp = self._gather_input(jump_pressed, jump_released, down_pressed, dash_pressed=dash_pressed)
            # Fixed-timestep 60Hz accumulator để vật lý deterministic
            from src.sim.constants import SIM_DT
            self._sim_accum = min(0.1, self._sim_accum + dt)
            stepped = False
            while self._sim_accum + 1e-9 >= SIM_DT:
                self.update(inp=inp, dt=SIM_DT)
                # Edge-triggered flags chỉ áp dụng cho tick đầu tiên trong frame
                inp = PlatformerInput(
                    move_x=inp.move_x,
                    move_y=inp.move_y,
                    jump_pressed=False,
                    jump_held=inp.jump_held,
                    jump_released=False,
                    down_pressed=False,
                    dash_pressed=False,
                    dash_cooldown_sec=self._dash_cooldown_sec,
                )
                self._sim_accum = max(0.0, self._sim_accum - SIM_DT)
                stepped = True
            if not stepped:
                self.ui.update(0.0, dt=dt)
            self.draw(mouse_pos=mouse_pos)
            present_frame()
            await asyncio.sleep(0)

        return "menu"


class SoloPlatformerSession(PlatformerSession):
    """Phiên chơi đơn Phiêu Lưu Mario (Classic / Time Attack / Endless)."""
    pass


async def run_platformer_classic(screen: pygame.Surface, map_id: Optional[str] = None) -> str:
    return await SoloPlatformerSession(screen, mode="classic", map_id=map_id).run()


async def run_platformer_endless(screen: pygame.Surface, map_id: Optional[str] = None) -> str:
    return await SoloPlatformerSession(screen, mode="endless", map_id=map_id).run()


async def run_platformer_time_attack(
    screen: pygame.Surface,
    difficulty: Optional[str] = None,
    map_id: Optional[str] = None,
) -> str:
    diff = difficulty or get_settings().difficulty
    limit = gs.TIME_ATTACK_LIMITS.get(diff, 90.0)
    return await SoloPlatformerSession(screen, mode="time_attack", time_limit=limit, map_id=map_id).run()
