"""
Story Campaign & 2D Boss Arena Session (Mario Platformer Edition):
- 6 Chương × 10 Màn = 60 Màn Mario 2D Action-Platformer (180 Sao, 3 Star Coins mỗi màn,
  Ống Warp Pipe bí mật, Checkpoint, Cột Cờ Về Đích & 6 Đấu Trường Boss 2D Đa Tầng + Boss Rush!).
- Kế thừa PlatformerSession, bảo toàn 100% hộp thoại Intro/Outro, 3-5 Tim + Workshop Upgrades,
  Hồi sinh 1 lần (QC / 5 Gem), Nhân đôi Xu, mở khóa Cosmic Rex ở 6-10 và tương thích file save cũ!
"""
from __future__ import annotations

import asyncio
import random
from typing import Optional

import pygame

import config.settings as gs
from config.campaign import (
    ARCHETYPE_COLORS,
    BOSS_STAGE_IDS,
    FINAL_STAGE_ID,
    StageConfig,
    get_next_stage_id,
    get_stage,
)
from config.skins import get_skin_meta
from config.upgrades import get_upgrade_bonus_hearts
from src.core.display import get_virtual_mouse_pos, map_event_pos, present_frame
from src.core.i18n import t
from src.core.monetization import get_monetization
from src.core.resources import play_music, play_sound
from src.core.storage import get_profile, get_settings
from src.entities.boss import BossEntity
from src.entities.dino import PlatformerInput
from src.entities.enemies import ChargerEnemy, FlyerEnemy, WalkerEnemy
from src.entities.items import Coin, CounterOrbItem, FeverStarItem, HeartItem
from src.entities.particles import FloatingText
from src.entities.projectiles import BossProjectile, HeroProjectile
from src.gameplay.level_builder import GROUND_ROW, TS, BuiltLevel, build_campaign_level
from src.gameplay.platformer_session import PlatformerSession


class StoryGameSession(PlatformerSession):
    """Phiên chơi 1 màn Cốt Truyện Mario Platformer (khóa đi cảnh Cột Cờ hoặc Đấu Trường Boss 2D)."""

    def __init__(
        self,
        screen: pygame.Surface,
        stage_id: str = "1-1",
        boss_rush_mode: bool = False,
        carry_hp: Optional[int] = None,
    ) -> None:
        self.stage_id = stage_id
        self.stage: StageConfig = get_stage(stage_id)
        self.boss_rush_mode = boss_rush_mode
        self._carry_hp = carry_hp
        super().__init__(screen, mode="story", map_id=self.stage.map_id)

    @property
    def items(self) -> list:
        return self.room.items

    @items.setter
    def items(self, value: list) -> None:
        self.room.items = list(value)

    @property
    def finish_gate(self):
        return self.room.goal_flagpole

    def _build_level_data(self) -> BuiltLevel:
        return build_campaign_level(self.stage)

    def reset(self) -> None:
        self._explicit_map_id = self.stage.map_id
        super().reset()
        mods = self.stage.modifiers
        self.show_tutorial = False
        self._rng = random.Random(self.stage.seed)
        self.hazard_spawn_rate = self.stage.hazard_rate
        self._aerial_bias = mods.aerial_bias
        self._gap_mult = mods.gap_mult
        self._coin_rate_mult = mods.coin_rate_mult
        self._powerup_bias = mods.powerup_bias
        self.fever.gain_mult = mods.fever_gain_mult

        profile = get_profile()
        base_hp = gs.STORY_BASE_MAX_HP + get_upgrade_bonus_hearts(profile.get_upgrade_level("max_hp"))
        self.max_hp = int(mods.hp_override) if (mods.hp_override is not None and not self.boss_rush_mode) else base_hp
        if self._carry_hp is not None and self.boss_rush_mode:
            self.hp = max(1, min(self.max_hp, int(self._carry_hp)))
        else:
            self.hp = self.max_hp

        if mods.start_shield:
            self.dino.has_shield = True
            self.shield_timer = max(self.shield_timer, 12.0)
        if mods.start_swords > 0:
            self.dino.sword_charges = max(self.dino.sword_charges, mods.start_swords)
        if mods.start_skill_energy > 0.0:
            target_e = self.skill.max_energy * (min(100.0, float(mods.start_skill_energy)) / 100.0)
            self.skill.energy = max(self.skill.energy, target_e)

        # Đồng hồ đếm ngược cho màn Đua Giờ (time_rush) & Bộ tiếp viện chống kẹt nhiệm vụ cuối màn
        self.stage_time_limit: float = float(mods.time_limit_sec)
        self.stage_time_remaining: float = self.stage_time_limit
        self._night_surface: Optional[pygame.Surface] = None
        self._goal_supply_timer: float = 2.0
        self._boss_hearts_dropped: int = 0
        self._revive_gem_cost: int = max(2, 5 - self._upg_relic_lv)

        self.hits_taken = 0
        self.revive_used: bool = False
        self.x2_coins_claimed: bool = False
        self.stars_earned: int = 0
        self.total_stage_coins: int = 0
        self.total_stage_gems: int = 0
        self.unlocked_skin_name: Optional[str] = None
        self._outro_done: bool = False

        # Cắt cảnh thoại mở đầu ngắn gọn (chỉ ở X-1, X-5, X-10; bỏ qua khi Boss Rush)
        if not self.boss_rush_mode and self.stage.intro_dialogue:
            self.dialogue_queue: list[tuple[str, str]] = list(self.stage.intro_dialogue)
            self.dialogue_phase: str = "intro"
        else:
            self.dialogue_queue = []
            self.dialogue_phase = "none"
        self.dialogue_idx: int = 0

        # Khởi tạo Đấu Trường Boss 2D (Mini-Boss X-5 hoặc Chapter Boss X-10)
        self.boss: Optional[BossEntity] = None
        self.boss_projectiles: list[BossProjectile] = []
        self._counter_orb_timer: float = 4.6 if mods.is_mini_boss else 5.4
        self._heart_drop_timer: float = 28.0
        if self.stage.boss_id:
            arena_gy = GROUND_ROW * TS
            self.boss = BossEntity(
                self.stage.boss_id,
                ground_y=arena_gy,
                hp_scale=mods.boss_hp_scale,
                single_phase=mods.boss_single_phase,
                size_scale=0.84 if mods.is_mini_boss else 1.0,
                is_mini=mods.is_mini_boss,
                arena_mode=True,
                arena_left=float(TS + 12),
                arena_right=float(self.room.tilemap.pixel_width - TS - 12),
            )
            self.dino.sword_charges = max(self.dino.sword_charges, 2)
            play_music("music_boss", loop=True)
        else:
            play_music("music_gameplay", loop=True)

    def _compute_target_speed(self, proposed_speed: float) -> float:
        """Hàm cân bằng tốc độ tương thích công thức kiểm thử độ khó từng archetype."""
        if self.boss is not None:
            boss_cap = gs.OBSTACLE_SPEED_MIN * 1.12 * self.stage.speed_scale
            return min(proposed_speed, boss_cap)
        if self.stage.archetype == "turbo_run":
            turbo_min = gs.OBSTACLE_SPEED_MIN * 1.18 * self.stage.speed_scale
            turbo_cap = gs.OBSTACLE_SPEED_MIN * 1.56 * self.stage.speed_scale
            return max(turbo_min, min(proposed_speed, turbo_cap))
        stage_cap = gs.OBSTACLE_SPEED_MIN * 1.46 * self.stage.speed_scale
        return min(proposed_speed, stage_cap)

    def _get_projectile_target(self) -> tuple[float, float] | None:
        if self.boss is not None and not self.boss.defeated:
            return self.boss.center
        return None

    def _apply_active_sword_slash(self) -> bool:
        hit_any = super()._apply_active_sword_slash()
        slash_rect = self.dino.get_slash_rect()
        if slash_rect is None or self.boss is None:
            return hit_any

        # PHẢN ĐÒN KIẾM (Sword Parry) đạn Boss 2 hướng!
        for bp in list(self.boss_projectiles):
            if not bp.parriable or not bp.is_active_hazard():
                continue
            if slash_rect.colliderect(bp.get_rect().inflate(22, 22)):
                bp.alive = False
                dmg = int(round(36 * self._upg_boss_dmg_mult))
                self.hero_projectiles.append(
                    HeroProjectile(
                        bp.x + bp.width * 0.5,
                        bp.y + bp.height * 0.5,
                        vx=860.0 * self.dino.facing,
                        vy=0.0,
                        radius=18,
                        damage=dmg,
                        color=(255, 225, 80),
                        kind="parried_bolt",
                        pierce=False,
                        world_space=True,
                    )
                )
                self.skill.add_energy(18.0)
                self._spawn_burst(
                    bp.x + bp.width * 0.5, bp.y + bp.height * 0.5,
                    [(255, 235, 95), (255, 255, 255), (105, 235, 255)], count=20, speed_scale=1.2,
                )
                self.floating_texts.append(FloatingText(bp.x - 10, bp.y - 26, f"PARRY! +{dmg}", (255, 230, 80)))
                play_sound("boss_hit", volume=0.7)
                self.shake_timer = max(self.shake_timer, 0.18)
                hit_any = True

        # Cận chiến Kiếm trực tiếp vào Boss (Giáp Hộ Thể giảm 60% nếu Boss chưa bị Choáng!)
        if not self.boss.defeated and slash_rect.colliderect(self.boss.get_rect()):
            dmg = int(round(26 * self._upg_boss_dmg_mult))
            dealt = self.boss.take_damage(dmg, source="melee")
            bx, by = self.boss.center
            self._spawn_burst(bx, by, [(255, 235, 95), (255, 255, 255)], count=14)
            lbl = f"-{dealt} (GIÁP)" if not self.boss.is_stomp_vulnerable else f"-{dealt}!"
            self.floating_texts.append(FloatingText(bx - 28, by - 36, lbl, (220, 225, 245) if not self.boss.is_stomp_vulnerable else (255, 225, 75)))
            self.shake_timer = max(self.shake_timer, 0.14)
            hit_any = True
        return hit_any

    def _on_counter_orb_collected(self, ix: float, iy: float) -> None:
        dmg = int(round(28 * self._upg_boss_dmg_mult))
        self.skill.add_energy(16.0)
        if self.boss is not None and not self.boss.defeated:
            self.hero_projectiles.append(
                HeroProjectile(
                    ix, iy, vx=680.0 * self.dino.facing, vy=-40.0, radius=16, damage=dmg,
                    color=(255, 195, 65), kind="counter_orb", pierce=False, world_space=True,
                )
            )
            self.floating_texts.append(FloatingText(ix - 25, iy - 28, t("float_counter_shot"), (255, 210, 75)))
        else:
            self._add_score(15)

    def revive_player(self) -> bool:
        """Hồi sinh 1 lần giữa trận với 2 Tim + 2.4s bất tử tại Checkpoint / vị trí an toàn!"""
        if self.revive_used or not self.game_over:
            return False
        self.revive_used = True
        self.game_over = False
        self._result_recorded = False
        self.hp = max(1, min(self.max_hp, 2))
        if self.stage_time_limit > 0.0 and self.stage_time_remaining <= 5.0:
            self.stage_time_remaining += 18.0
        self.dino.invuln_timer = 2.4
        self.dino.has_shield = True
        self.shield_timer = max(self.shield_timer, 4.0)
        rx, ry = self.dino.last_safe_pos
        if ry > self.room.tilemap.pixel_height - 96:
            rx, ry = self.checkpoint_pos
        self.dino.x = float(rx)
        self.dino.y = float(ry - 16.0)
        self.dino.vel_x = 0.0
        self.dino.vel_y = 0.0
        self.boss_projectiles.clear()
        self.enemy_projectiles.clear()
        self._spawn_burst(
            self.dino.x + 40, self.dino.y + 40,
            [(90, 245, 165), (255, 225, 85), (255, 255, 255)], count=26, speed_scale=1.2,
        )
        self.floating_texts.append(FloatingText(self.dino.x, self.dino.y - 36, t("float_revived"), (100, 255, 165)))
        play_sound("victory", volume=0.7)
        return True

    def compute_stars(self) -> int:
        """Tính 1-3 Sao: Sao 1 qua màn | Sao 2 mục tiêu phụ hoặc 3/3 Star Coins | Sao 3 giữ sạch máu!"""
        stars = 1
        st = self.stage
        star2_ok = all(self.star_coins_collected)
        if not star2_ok:
            if st.star2_type == "coins":
                star2_ok = self.coins_earned >= st.star2_target
            elif st.star2_type == "near_miss":
                star2_ok = (self.fever.near_miss_count + self.enemies_stomped) >= st.star2_target
            elif st.star2_type == "skills_used":
                star2_ok = self.skill.uses_count >= st.star2_target
            elif st.star2_type == "boss_fast":
                star2_ok = self.elapsed_time <= float(st.star2_target)
            elif st.star2_type == "time_left":
                star2_ok = self.stage_time_remaining >= float(st.star2_target)
        if star2_ok:
            stars += 1

        max_hits_for_3star = 1 if st.boss_id else 0
        if self.hits_taken <= max_hits_for_3star:
            stars += 1
        return min(3, stars)

    def _get_objective_current(self) -> int:
        ot = self.stage.objective_type
        if ot == "score":
            return int(self.score)
        if ot == "collect_coins":
            return int(self.coins_earned)
        if ot == "dodge_aerial":
            return int(self.aerials_dodged)
        if ot == "destroy_obstacles":
            return int(self.obstacles_destroyed)
        if ot == "dodge_obstacles":
            return int(self.obstacles_dodged)
        if ot == "fever_trigger":
            return int(self.fever.triggers_count)
        return 0

    def _is_mission_objective_met(self) -> bool:
        st = self.stage
        if st.objective_type in ("boss", "mini_boss"):
            return self.boss is not None and self.boss.defeated
        return self._get_objective_current() >= st.target_value

    def _get_objective_short_desc(self) -> tuple[str, int, int]:
        st = self.stage
        cur = self._get_objective_current()
        tgt = max(1, int(st.target_value))
        names = {
            "score": "Điểm",
            "collect_coins": "Xu",
            "dodge_aerial": "Quái Bay",
            "destroy_obstacles": "Hạ Quái/Gạch",
            "dodge_obstacles": "Vượt Quái",
            "fever_trigger": "FEVER",
        }
        return names.get(st.objective_type, "Mục Tiêu"), cur, tgt

    def _can_grab_flagpole(self) -> tuple[bool, str]:
        if self._is_mission_objective_met():
            return True, ""
        name, cur, tgt = self._get_objective_short_desc()
        remain = max(1, tgt - cur)
        return False, f"Thiếu {remain} {name}!"

    def _get_progress_ratio(self) -> float:
        st = self.stage
        if st.objective_type in ("boss", "mini_boss") and self.boss is not None:
            return max(0.0, min(1.0, 1.0 - (self.boss.hp / max(1, self.boss.max_hp))))
        return max(0.0, min(1.0, self._get_objective_current() / max(1.0, float(st.target_value))))

    def _is_goal_reached(self) -> bool:
        if self.stage.objective_type in ("boss", "mini_boss"):
            return self.boss is not None and self.boss.defeated
        if self.room.goal_flagpole is not None:
            return self.room.goal_flagpole.reached and self._is_mission_objective_met()
        return self._is_mission_objective_met()

    def _on_flagpole_victory(self) -> None:
        if not self.boss_rush_mode and not self._outro_done and self.stage.outro_dialogue:
            self._outro_done = True
            self.dialogue_queue = list(self.stage.outro_dialogue)
            self.dialogue_idx = 0
            self.dialogue_phase = "outro"
            self.boss_projectiles.clear()
            return
        self._finalize_run(won=True, timeout=False)

    def _finalize_run(self, won: bool = False, timeout: bool = False) -> None:
        if self._result_recorded:
            return
        self._result_recorded = True
        self.game_won = won
        self.ended_by_timeout = timeout

        if not won:
            self.shake_timer = 0.30
            self.flash_timer = gs.GAME_OVER_FLASH_DURATION
            play_sound("gameover", volume=0.85)
            return

        play_sound("victory", volume=0.9)
        self._spawn_burst(
            self.dino.x + 40, self.dino.y + 30,
            [(255, 215, 0), (100, 255, 140), (80, 210, 255)], count=36, speed_scale=1.3,
        )
        self.stars_earned = self.compute_stars()

        if self.boss_rush_mode:
            self.total_stage_coins = self.coins_earned + 60
            self.total_stage_gems = 10
            return

        profile = get_profile()
        first_clear = profile.get_stage_stars(self.stage.id) == 0
        stage_bonus_coins = self.stage.reward_coins if first_clear else max(20, int(self.stage.reward_coins * 0.45))
        stage_bonus_gems = self.stage.reward_gems if first_clear else max(2, int(self.stage.reward_gems * 0.25))
        raw_coins = self.coins_earned + stage_bonus_coins
        if self._upg_coin_bonus_mult > 1.0:
            raw_coins = int(round(raw_coins * self._upg_coin_bonus_mult))
        self.total_stage_coins = raw_coins
        self.total_stage_gems = stage_bonus_gems

        _, newly, skin_unlocked = profile.record_story_stage_clear(
            stage_id=self.stage.id,
            stars=self.stars_earned,
            coins_earned=self.total_stage_coins,
            gems_earned=self.total_stage_gems,
            boss_id=self.stage.boss_id,
            is_mini_boss=self.stage.modifiers.is_mini_boss,
            unlock_skin_id=self.stage.unlock_skin_id,
            obstacles_dodged=self.obstacles_dodged,
            skills_used=self.skill.uses_count,
            near_misses=self.fever.near_miss_count,
            fevers=self.fever.triggers_count,
            map_id=self.map_id,
            star_coins=list(self.star_coins_collected),
        )
        if skin_unlocked and self.stage.unlock_skin_id:
            meta = get_skin_meta(self.stage.unlock_skin_id)
            self.unlocked_skin_name = t(meta["name_key"])
        if newly:
            self.ui.queue_achievements(newly)

    def _update_extra(self, dt: float, inp: PlatformerInput) -> bool:
        # Đồng hồ đếm ngược cho màn Đua Giờ (time_rush)
        if self.stage_time_limit > 0.0 and not self.game_over and not self.game_won:
            self.stage_time_remaining = max(0.0, self.stage_time_remaining - dt)
            if self.stage_time_remaining <= 0.0 and not self._flagpole_sliding:
                self.game_over = True
                self._finalize_run(won=False, timeout=True)
                return True

        # Bộ tiếp viện chống kẹt (Anti-Softlock): Nếu Dino gần Cột Cờ mà chưa đủ nhiệm vụ, thả thêm tài nguyên mục tiêu!
        if (
            self.boss is None
            and self.room.goal_flagpole is not None
            and not self._is_mission_objective_met()
            and abs(self.room.goal_flagpole.x - self.dino.x) <= 620.0
        ):
            self._goal_supply_timer -= dt
            if self._goal_supply_timer <= 0.0:
                self._goal_supply_timer = 3.2
                gx = max(240.0, self.room.goal_flagpole.x - 360.0)
                gy = float(GROUND_ROW * TS)
                ot = self.stage.objective_type
                if ot == "collect_coins":
                    for k in range(5):
                        c = Coin(gx + k * 48.0, 0.0, ground_y=int(gy), y_offset=54.0 + (k % 2) * 32.0, world_static=True)
                        self.room.items.append(c)
                elif ot == "dodge_aerial":
                    if len(self.room.enemies) < 5:
                        self.room.enemies.append(FlyerEnemy(gx + 140.0, gy - 165.0, map_id=self.map_id, patrol_range=170.0))
                        self.room.enemies.append(FlyerEnemy(gx + 260.0, gy - 210.0, map_id=self.map_id, patrol_range=150.0))
                elif ot == "fever_trigger":
                    fs = FeverStarItem(gx + 110.0, 0.0, ground_y=int(gy))
                    fs.world_static = True
                    self.room.items.append(fs)
                    if len(self.room.enemies) < 4:
                        self.room.enemies.append(WalkerEnemy(gx + 200.0, gy - 42.0, map_id=self.map_id))
                else:
                    if len(self.room.enemies) < 5:
                        self.room.enemies.append(WalkerEnemy(gx + 120.0, gy - 42.0, map_id=self.map_id))
                        self.room.enemies.append(ChargerEnemy(gx + 260.0, gy - 42.0, map_id=self.map_id))
                self.floating_texts.append(FloatingText(gx, gy - 150.0, "ĐỢT TIẾP VIỆN NHIỆM VỤ!", (115, 240, 255)))

        # Logic Đấu Trường Boss 2D Đa Tầng (3 Phase + Giáp + Triệu hồi Quái Con!)
        if self.boss is not None and not self.boss.defeated:
            if self.skill.boss_damage_pending > 0:
                dmg = self.boss.take_damage(self.skill.boss_damage_pending, source="skill")
                self.skill.boss_damage_pending = 0
                bx, by = self.boss.center
                self._spawn_burst(bx, by, [self.skill.skill_color, (255, 255, 255)], count=24, speed_scale=1.2)
                self.floating_texts.append(FloatingText(bx - 30, by - 40, f"-{dmg}!", (255, 225, 80)))
                self.shake_timer = max(self.shake_timer, 0.22)

            player_pos = (self.dino.x + self.dino.width * 0.5, self.dino.y + self.dino.height * 0.5)
            new_boss_projs = self.boss.update(dt, self.game_speed, player_pos=player_pos)
            if new_boss_projs:
                self.boss_projectiles.extend(new_boss_projs)

            # Boss triệu hồi quái con theo Biome (tối đa 3 con trên sân cùng lúc)
            if self.boss.pending_minion_summon > 0:
                to_spawn = self.boss.pending_minion_summon
                self.boss.pending_minion_summon = 0
                active_minions = sum(1 for e in self.room.enemies if e.alive)
                gy = float(GROUND_ROW * TS)
                for k in range(min(to_spawn, max(0, 3 - active_minions))):
                    mx = max(float(3 * TS), min(float(28 * TS), self.boss.x + (-90.0 if k % 2 == 0 else 90.0)))
                    if k % 2 == 0:
                        self.room.enemies.append(WalkerEnemy(mx, gy - 42.0, map_id=self.map_id))
                    else:
                        self.room.enemies.append(FlyerEnemy(mx, gy - 175.0, map_id=self.map_id, patrol_range=180.0))
                self.floating_texts.append(FloatingText(self.boss.x - 20, self.boss.y - 34, "TRIỆU HỒI QUÁI CON!", (255, 138, 72)))

            # Đạn Hero bắn trúng Boss (Parry đánh vỡ Giáp Boss sau 2 lần!)
            boss_rect = self.boss.get_rect()
            for proj in list(self.hero_projectiles):
                if not proj.alive:
                    continue
                if boss_rect.colliderect(proj.get_rect()):
                    bx, by = self.boss.center
                    if proj.kind == "parried_bolt":
                        dmg, broke = self.boss.on_parry_hit(proj.damage)
                        lbl = f"PHÁ GIÁP! -{dmg}!" if broke else f"PARRY -{dmg}"
                        self.floating_texts.append(FloatingText(bx - 40, by - 38, lbl, (255, 232, 72)))
                    else:
                        dmg = self.boss.take_damage(proj.damage, source="projectile")
                        self.floating_texts.append(FloatingText(bx - 24, by - 34, f"-{dmg}", (255, 215, 75)))
                    self._spawn_burst(bx, by, [proj.color, (255, 240, 150), (255, 255, 255)], count=18)
                    self.shake_timer = max(self.shake_timer, 0.16)
                    if not proj.pierce:
                        proj.alive = False
            self.hero_projectiles = [p for p in self.hero_projectiles if p.alive]

            # DẪM ĐẦU BOSS khi Boss bị Choáng (Mốc Lv.5 Sát Thương Boss: +25% Chí mạng Dẫm Đầu!)
            dino_rect = self.dino.get_rect()
            if self.boss.is_stomp_vulnerable:
                if (self.dino.vel_y > 0.0 or self.dino.is_ground_pounding) and dino_rect.colliderect(self.boss.get_stomp_rect()):
                    base_stomp = 74 if self.dino.is_ground_pounding else 46
                    crit_mult = 1.25 if self._upg_boss_lv >= 5 else 1.0
                    dmg = int(round(base_stomp * self._upg_boss_dmg_mult * crit_mult))
                    dealt = self.boss.on_stomped(dmg)
                    self.dino.trigger_stomp_bounce(jump_held=True)
                    self.dino.air_dash_used = False
                    self.dino.invuln_timer = max(self.dino.invuln_timer, 0.55)
                    self._add_style(24.0)
                    self._add_score(25)
                    bx, by = self.boss.center
                    self._spawn_burst(bx, self.boss.y + 12, [(255, 228, 70), (255, 110, 75), (255, 255, 255)], count=28, speed_scale=1.25)
                    self.floating_texts.append(FloatingText(bx - 42, self.boss.y - 32, f"{t('float_boss_stomp')} -{dealt}!", (255, 230, 75)))
                    play_sound("stomp", volume=0.9)
                    self.shake_timer = max(self.shake_timer, 0.24)
            elif (
                not self.boss.entering
                and not self.fever.is_active
                and not self.skill.is_invincible
                and not self.skill.is_phantom_mode
                and self.dino.invuln_timer <= 0.0
                and dino_rect.colliderect(boss_rect)
            ):
                if self._try_absorb_or_take_hit(self.boss):
                    self._finalize_run(won=False, timeout=False)
                    return True
                push = -1 if dino_rect.centerx < boss_rect.centerx else 1
                self.dino.vel_x = 320.0 * push
                self.dino.vel_y = -340.0

            # Đạn Boss & va chạm Dino (Mốc Lv.5 Dash xuyên đạn thường, Lv.5 FEVER hóa đạn thành Xu!)
            for bp in list(self.boss_projectiles):
                bp.update(dt)
                if not bp.alive or not bp.is_active_hazard():
                    continue
                if dino_rect.colliderect(bp.get_rect()):
                    dash_dodge = (self._upg_dash_lv >= 5 and self.dino.dash_timer > 0.0 and bp.kind != "laser_sweep")
                    if self.fever.is_active or self.skill.is_invincible or self.skill.is_phantom_mode or dash_dodge:
                        bp.alive = False
                        if self.fever.is_active and self._upg_fever_lv >= 5:
                            self.coins_earned += 3
                        self._spawn_burst(bp.x, bp.y, [(255, 225, 85), (255, 255, 255)], count=10)
                        continue
                    if self.dino.invuln_timer <= 0.0:
                        bp.alive = False
                        if self._try_absorb_or_take_hit(bp):
                            self._finalize_run(won=False, timeout=False)
                            return True
            self.boss_projectiles = [bp for bp in self.boss_projectiles if bp.alive]

            # Sinh Lõi Phản Công (CounterOrb) chậm hơn (5.2s, tối đa 1 quả trên bệ cao buộc người chơi di chuyển!)
            self._counter_orb_timer -= dt
            active_orbs = sum(1 for it in self.room.items if isinstance(it, CounterOrbItem))
            if self._counter_orb_timer <= 0.0 and active_orbs < 1:
                self._counter_orb_timer = 4.8 if self.stage.modifiers.is_mini_boss else 5.5
                spots = [
                    (float(7 * TS), float(9 * TS)),
                    (float(16 * TS), float(7 * TS)),
                    (float(24 * TS), float(9 * TS)),
                ]
                ox, oy = self._rng.choice(spots)
                orb = CounterOrbItem(ox, 0.0, ground_y=int(oy + 64), y_offset=0.0)
                orb.world_static = True
                orb.base_y = oy - 24.0
                orb.y = orb.base_y
                self.room.items.append(orb)

            # Giới hạn hồi Tim: tối đa 2 lần cả trận Boss (cách nhau 28s) để giữ độ căng thẳng!
            if self.hp < self.max_hp and self.max_hp > 1 and self._boss_hearts_dropped < 2:
                self._heart_drop_timer -= dt
                if self._heart_drop_timer <= 0.0:
                    self._heart_drop_timer = 28.0
                    self._boss_hearts_dropped += 1
                    h_item = HeartItem(float(16 * TS), 0.0, ground_y=GROUND_ROW * TS, y_pad=32)
                    h_item.world_static = True
                    h_item.base_y = float(7 * TS - 24)
                    h_item.y = h_item.base_y
                    self.room.items.append(h_item)

        # Kiểm tra hạ gục Boss!
        if self.boss is not None and self.boss.defeated:
            if not self.boss_rush_mode and not self._outro_done and self.stage.outro_dialogue:
                self._outro_done = True
                self.dialogue_queue = list(self.stage.outro_dialogue)
                self.dialogue_idx = 0
                self.dialogue_phase = "outro"
                self.boss_projectiles.clear()
                return True
            self._finalize_run(won=True, timeout=False)
            return True
        return False

    def update(self, inp: Optional[PlatformerInput] = None, dt: float = 1.0 / 60.0) -> None:
        if self.dialogue_phase != "none":
            self.particles = [p for p in self.particles if p.update(dt)]
            self.ui.update(0.0, dt=dt)
            return
        super().update(inp=inp, dt=dt)

    def advance_dialogue(self) -> None:
        if self.dialogue_phase == "none":
            return
        play_sound("menu_click", volume=0.6)
        self.dialogue_idx += 1
        if self.dialogue_idx >= len(self.dialogue_queue):
            prev_phase = self.dialogue_phase
            self.dialogue_phase = "none"
            self.dialogue_queue = []
            if prev_phase == "outro":
                self._finalize_run(won=True, timeout=False)

    def skip_dialogue(self) -> None:
        if self.dialogue_phase == "none":
            return
        play_sound("menu_click", volume=0.6)
        prev_phase = self.dialogue_phase
        self.dialogue_phase = "none"
        self.dialogue_queue = []
        self.dialogue_idx = 0
        if prev_phase == "outro":
            self._finalize_run(won=True, timeout=False)

    def _draw_night_spotlight(self, cam_offset: tuple[int, int]) -> None:
        """Hiệu ứng Đêm Tối (night_raid) với chùm đèn pha xoay theo hướng mặt Trái/Phải của Dino!"""
        if self._night_surface is None:
            self._night_surface = pygame.Surface((gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT), pygame.SRCALPHA)
        surf = self._night_surface
        surf.fill((6, 8, 22, 168))

        cam_ox, cam_oy = cam_offset
        sx = int(self.dino.x + self.dino.width * 0.5 - cam_ox)
        sy = int(self.dino.y + self.dino.height * 0.45 - cam_oy)
        d = 1 if self.dino.facing >= 0 else -1
        far_x = gs.SCREEN_WIDTH + 40 if d > 0 else -40

        outer_cone = [
            (sx - d * 48, sy - 76),
            (far_x, sy - 270),
            (far_x, sy + 240),
            (sx - d * 48, sy + 92),
        ]
        pygame.draw.polygon(surf, (6, 8, 22, 68), outer_cone)
        inner_cone = [
            (sx - d * 12, sy - 44),
            (far_x, sy - 190),
            (far_x, sy + 170),
            (sx - d * 12, sy + 64),
        ]
        pygame.draw.polygon(surf, (0, 0, 0, 0), inner_cone)
        pygame.draw.circle(surf, (0, 0, 0, 0), (sx, sy), 115)
        self.screen.blit(surf, (0, 0))

    def _draw_extra_world(self, cam_offset: tuple[int, int]) -> None:
        if self.boss is not None:
            self.boss.draw(self.screen, cam_offset)
        for bp in self.boss_projectiles:
            bp.draw(self.screen, cam_offset)

    def _draw_world_lighting(self, cam_offset: tuple[int, int]) -> None:
        if self.stage.modifiers.night_mode:
            self._draw_night_spotlight(cam_offset)

    def _format_short_hud_label(self) -> str:
        st = self.stage
        name, cur, tgt = self._get_objective_short_desc()
        if self._is_mission_objective_met():
            base = f"{st.id} • ĐẠT! Về Cột Cờ Đích!"
        else:
            base = f"{st.id} • {name}: {cur}/{tgt}"
        if self.stage_time_limit > 0.0:
            sec = max(0, int(self.stage_time_remaining + 0.99))
            return f"{base}  |  {sec}s"
        return base

    def _draw_extra_hud(self, mouse_pos: Optional[tuple[int, int]] = None) -> None:
        boss_name = None
        if self.boss is not None:
            prefix = "MINI-BOSS " if self.boss.is_mini else f"P{self.boss.phase} "
            boss_name = f"{prefix}{t(self.boss.spec.name_key)}"
            if self.boss.is_stomp_vulnerable:
                boss_name = f"{boss_name} — {t('hud_boss_stomp_hint')}"
        accent = (82, 245, 152) if self._is_mission_objective_met() else ARCHETYPE_COLORS.get(self.stage.archetype, (85, 225, 145))
        if self.stage_time_limit > 0.0 and self.stage_time_remaining <= 10.0:
            accent = (255, 78, 90)
        self.ui.draw_story_hud(
            self.screen,
            hp=self.hp,
            max_hp=self.max_hp,
            stage_label=self._format_short_hud_label(),
            progress_ratio=self._get_progress_ratio(),
            boss_name=boss_name,
            boss_hp=self.boss.hp if self.boss is not None else 0,
            boss_max_hp=self.boss.max_hp if self.boss is not None else 1,
            boss_enraged=self.boss.enraged if self.boss is not None else False,
            bar_color=accent,
        )

    def draw(self, mouse_pos: Optional[tuple[int, int]] = None) -> None:
        super().draw(mouse_pos=mouse_pos)
        stage_lbl = f"{t('story_stage_short')} {self.stage.id} - {t(self.stage.name_key)}"

        if self.dialogue_phase != "none" and self.dialogue_idx < len(self.dialogue_queue):
            spk_key, dlg_key = self.dialogue_queue[self.dialogue_idx]
            step_lbl = f"{self.dialogue_idx + 1}/{len(self.dialogue_queue)}"
            self.ui.draw_dialogue_box(
                self.screen,
                speaker=t(spk_key),
                line_text=t(dlg_key),
                accent_color=self.map_cfg.accent_color,
                step_label=step_lbl,
                mouse_pos=mouse_pos,
            )
        elif self.game_won and not self.boss_rush_mode:
            monet = get_monetization()
            self.ui.draw_story_victory(
                self.screen,
                stage_label=stage_lbl,
                stars=self.stars_earned,
                coins_earned=self.total_stage_coins,
                gems_earned=self.total_stage_gems,
                has_next=(get_next_stage_id(self.stage.id) is not None),
                can_double_coins=not self.x2_coins_claimed,
                has_remove_ads=monet.has_removed_ads(),
                unlocked_skin_name=self.unlocked_skin_name,
                is_true_ending=(self.stage.id == FINAL_STAGE_ID),
                mouse_pos=mouse_pos,
            )
        elif self.game_over:
            monet = get_monetization()
            free_boss_rev = (self.boss is not None and self._upg_relic_lv >= 5 and not self._free_boss_revive_used)
            self.ui.draw_story_defeat(
                self.screen,
                stage_label=stage_lbl,
                can_revive=not self.revive_used,
                gems_balance=get_profile().gems,
                revive_gem_cost=(0 if free_boss_rev else self._revive_gem_cost),
                has_remove_ads=monet.has_removed_ads(),
                mouse_pos=mouse_pos,
            )

    async def run(self) -> str:
        """Vòng lặp chơi 1 màn Cốt Truyện DinoRacer Platformer chuẩn Async."""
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

                if self.dialogue_phase != "none":
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            self.skip_dialogue()
                        elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                            self.advance_dialogue()
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        pos = map_event_pos(event.pos)
                        if self.ui.is_dialogue_skip_clicked(pos):
                            self.skip_dialogue()
                        else:
                            self.advance_dialogue()
                    elif event.type == pygame.FINGERDOWN:
                        pos = self.dm.finger_to_virtual(event.x, event.y)
                        if self.ui.is_dialogue_skip_clicked(pos):
                            self.skip_dialogue()
                        else:
                            self.advance_dialogue()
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
                            return "campaign"
                    continue

                if self.game_won:
                    if self.boss_rush_mode:
                        return "boss_rush_next"
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            nxt = get_next_stage_id(self.stage.id)
                            return f"next:{nxt}" if nxt else "campaign"
                        elif event.key == pygame.K_r:
                            self.reset()
                        elif event.key == pygame.K_ESCAPE:
                            return "campaign"
                    elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN):
                        if event.type == pygame.MOUSEBUTTONDOWN and event.button != 1:
                            continue
                        pos = (
                            map_event_pos(event.pos)
                            if event.type == pygame.MOUSEBUTTONDOWN
                            else self.dm.finger_to_virtual(event.x, event.y)
                        )
                        act = self.ui.hit_test_story_victory(pos)
                        if act == "next":
                            play_sound("menu_click", volume=0.7)
                            nxt = get_next_stage_id(self.stage.id)
                            return f"next:{nxt}" if nxt else "campaign"
                        elif act == "double_coins" and not self.x2_coins_claimed:
                            res = get_monetization().show_rewarded_ad("double_coins")
                            if res.rewarded:
                                self.x2_coins_claimed = True
                                extra = self.total_stage_coins
                                get_profile().add_coins(extra)
                                self.total_stage_coins += extra
                                play_sound("coin", volume=0.85)
                        elif act == "restart":
                            play_sound("menu_click", volume=0.7)
                            self.reset()
                        elif act == "campaign":
                            play_sound("menu_click", volume=0.7)
                            return "campaign"
                    continue

                if self.game_over:
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_r:
                            self.reset()
                        elif event.key == pygame.K_ESCAPE:
                            return "campaign"
                    elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN):
                        if event.type == pygame.MOUSEBUTTONDOWN and event.button != 1:
                            continue
                        pos = (
                            map_event_pos(event.pos)
                            if event.type == pygame.MOUSEBUTTONDOWN
                            else self.dm.finger_to_virtual(event.x, event.y)
                        )
                        act = self.ui.hit_test_story_defeat(pos)
                        if act == "revive_ad" and not self.revive_used:
                            res = get_monetization().show_rewarded_ad("boss_revive")
                            if res.rewarded:
                                self.revive_player()
                        elif act == "revive_gem" and not self.revive_used:
                            free_boss_rev = (self.boss is not None and self._upg_relic_lv >= 5 and not self._free_boss_revive_used)
                            if free_boss_rev:
                                self._free_boss_revive_used = True
                                self.revive_player()
                            elif get_profile().spend_gems(self._revive_gem_cost):
                                self.revive_player()
                        elif act == "restart":
                            play_sound("menu_click", volume=0.7)
                            self.reset()
                        elif act == "campaign":
                            play_sound("menu_click", volume=0.7)
                            return "campaign"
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

            if not self.paused and not self.game_over and not self.game_won and self.dialogue_phase == "none":
                if self.touch.sword_just_pressed:
                    self.try_sword_slash()
                if self.touch.skill_just_pressed:
                    self.try_activate_skill()

            inp = self._gather_input(jump_pressed, jump_released, down_pressed, dash_pressed=dash_pressed)
            self.update(inp=inp, dt=dt)
            if self.boss_rush_mode and self.game_won:
                return "boss_rush_next"
            self.draw(mouse_pos=mouse_pos)
            present_frame()
            await asyncio.sleep(0)

        return "campaign"


async def run_story_stage(screen: pygame.Surface, stage_id: str) -> str:
    """Chạy 1 màn Cốt Truyện Mario Platformer theo stage_id ('1-1'..'6-10')."""
    cur_id = stage_id
    while True:
        res = await StoryGameSession(screen, stage_id=cur_id).run()
        if res.startswith("next:"):
            cur_id = res.split(":", 1)[1]
            continue
        return res


async def run_boss_rush(screen: pygame.Surface) -> str:
    """Chế độ Boss Rush: đánh liên tiếp 6 Đấu Trường Boss 2D từ Storm Roc đến Chrono Rex!"""
    boss_stages = BOSS_STAGE_IDS
    profile = get_profile()
    cur_hp = gs.STORY_BASE_MAX_HP + get_upgrade_bonus_hearts(profile.get_upgrade_level("max_hp"))
    cleared = 0
    for sid in boss_stages:
        sess = StoryGameSession(screen, stage_id=sid, boss_rush_mode=True, carry_hp=cur_hp)
        res = await sess.run()
        if res == "quit_app":
            return "quit_app"
        if res == "boss_rush_next":
            cleared += 1
            cur_hp = min(sess.max_hp, sess.hp + 1)
            continue
        break

    if cleared > 0:
        profile.update_highscore("boss_rush", cleared)
        profile.add_coins(cleared * 75)
        profile.add_gems(cleared * 8)
    return "campaign"
