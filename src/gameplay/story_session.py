"""
Story Campaign & Boss Arena Session - Động cơ Chế Độ Cốt Truyện 60 Màn (6×10) + 12 Kiểu Chơi + 6 Mini-Boss + 6 Boss + Boss Rush!
Kế thừa SoloGameSession để tái sử dụng toàn bộ vật lý, 10 Active Skills, FEVER Mode và Biome Hazards,
đồng thời bổ sung:
- Hệ thống Máu 3-5 Tim (Story HP + Workshop Max HP, hỗ trợ hp_override ở Cửa Tử)
- Hộp thoại cắt cảnh Intro/Outro siêu ngắn kèm nút BỎ QUA (ESC)
- Mini-Boss 1 Phase (X-5) & Boss 2 Phase (X-10) với Lõi Phản Công & Chém Kiếm Phản Đòn (Sword Parry!)
- Đánh giá 1-3 Sao vector, mở khóa tuần tự 1-1 -> 6-10 và mở khóa Cosmic Rex khi Phá Đảo!
- Tích hợp MonetizationService cho Hồi Sinh 1 lần (QC / 5 Gem) & Nhân đôi Xu sau trận.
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
from src.core.utils import get_cached_font
from src.entities.boss import BossEntity
from src.entities.items import CounterOrbItem, HeartItem
from src.entities.particles import FloatingText
from src.entities.projectiles import BossProjectile, HeroProjectile
from src.gameplay.solo_session import SoloGameSession


class FinishLineGate:
    """Cổng Về Đích kẻ ô cờ đua xuất hiện khi người chơi đạt đủ điểm mục tiêu của màn Cốt Truyện!"""
    __slots__ = ("x", "ground_y", "width", "height", "crossed", "_anim")

    def __init__(self, x: float, ground_y: int = gs.GROUND_Y) -> None:
        self.x = float(x)
        self.ground_y = int(ground_y)
        self.width = 92
        self.height = 230
        self.crossed = False
        self._anim = 0.0

    def update(self, game_speed: float, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._anim += dt
        self.x -= game_speed * (dt * gs.REF_FPS)

    def draw(self, screen: pygame.Surface) -> None:
        x = int(self.x)
        top_y = self.ground_y - self.height
        # Hai cột cổng đỏ-vàng sắc nét
        for px in (x, x + self.width - 14):
            pygame.draw.rect(screen, (215, 45, 58), (px, top_y, 14, self.height))
            pygame.draw.rect(screen, (255, 220, 75), (px, top_y, 14, self.height), 2)
            # Đỉnh cờ vàng
            pygame.draw.polygon(screen, (255, 215, 65), [(px + 7, top_y - 16), (px - 2, top_y), (px + 16, top_y)])
            pygame.draw.polygon(screen, (30, 18, 12), [(px + 7, top_y - 16), (px - 2, top_y), (px + 16, top_y)], 2)

        # Thanh ngang kẻ caro trắng-đen kiểu vạch đích đường đua
        bar_rect = pygame.Rect(x - 16, top_y + 10, self.width + 32, 34)
        pygame.draw.rect(screen, (20, 22, 30), bar_rect)
        sq = 11
        cols = (bar_rect.width + sq - 1) // sq
        for r in range(3):
            for c in range(cols):
                if (r + c) % 2 == 0:
                    rx = bar_rect.x + c * sq
                    ry = bar_rect.y + r * sq
                    rw = min(sq, bar_rect.right - rx)
                    rh = min(sq, bar_rect.bottom - ry)
                    pygame.draw.rect(screen, (248, 250, 255), (rx, ry, rw, rh))
        pygame.draw.rect(screen, (255, 215, 65), bar_rect, 3)

        # Biển báo "ĐÍCH!" phía trên
        banner = pygame.Rect(x - 24, top_y - 42, self.width + 48, 30)
        pygame.draw.rect(screen, (26, 32, 54), banner, border_radius=6)
        pygame.draw.rect(screen, (255, 215, 65), banner, 2, border_radius=6)
        lbl = get_cached_font("vn", 18, bold=True).render(t("story_finish_gate"), True, (255, 225, 85))
        screen.blit(lbl, lbl.get_rect(center=banner.center))

        # Dải ruy-băng đỏ ngang đường (đứt tung khi Dino chạm qua!)
        if not self.crossed:
            ry = self.ground_y - 54
            pygame.draw.rect(screen, (245, 52, 72), (x + 12, ry, self.width - 24, 12))
            pygame.draw.rect(screen, (255, 230, 120), (x + 12, ry + 3, self.width - 24, 4))


class StoryGameSession(SoloGameSession):
    """Phiên chơi 1 màn Cốt Truyện (chạy mục tiêu hoặc đấu Boss Cuối Chương)."""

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
        super().__init__(screen, is_ai_mode=False, mode="story", map_id=self.stage.map_id)

    def reset(self) -> None:
        self._explicit_map_id = self.stage.map_id
        super().reset()
        mods = self.stage.modifiers
        self.show_tutorial = False
        self._rng = random.Random(self.stage.seed)
        self._speed_scale_override = self.stage.speed_scale
        self.hazard_spawn_rate = self.stage.hazard_rate
        self.hazards_enabled = True
        self._aerial_bias = mods.aerial_bias
        self._gap_mult = mods.gap_mult
        self._coin_rate_mult = mods.coin_rate_mult
        self._powerup_bias = mods.powerup_bias
        self.fever.gain_mult = mods.fever_gain_mult
        if mods.coin_rate_mult > 1.0:
            self.next_coin_distance = min(self.next_coin_distance, 420.0)
        if mods.powerup_bias:
            self.powerup_cooldown = min(self.powerup_cooldown, 2.6)
            self.next_powerup_distance = min(self.next_powerup_distance, 1200.0)

        profile = get_profile()
        base_hp = gs.STORY_BASE_MAX_HP + get_upgrade_bonus_hearts(profile.get_upgrade_level("max_hp"))
        self.max_hp: int = int(mods.hp_override) if (mods.hp_override is not None and not self.boss_rush_mode) else base_hp
        if self._carry_hp is not None and self.boss_rush_mode:
            self.hp: int = max(1, min(self.max_hp, int(self._carry_hp)))
        else:
            self.hp = self.max_hp
        if mods.start_shield:
            self.dino.has_shield = True
            self.shield_timer = max(self.shield_timer, 12.0)
        if mods.start_swords > 0:
            self.dino.sword_charges = max(self.dino.sword_charges, mods.start_swords)
        self.skill.energy = max(self.skill.energy, min(gs.SKILL_MAX_ENERGY, float(mods.start_skill_energy)))

        # Đồng hồ đếm ngược cho màn Đua Giờ (time_rush)
        self.stage_time_limit: float = float(mods.time_limit_sec)
        self.stage_time_remaining: float = self.stage_time_limit
        # Lớp phủ màn đêm có đèn pha chiếu sáng rộng phía trước (night_raid)
        self._night_surface: Optional[pygame.Surface] = None

        self.hits_taken: int = 0
        self.revive_used: bool = False
        self.x2_coins_claimed: bool = False
        self.stars_earned: int = 0
        self.total_stage_coins: int = 0
        self.total_stage_gems: int = 0
        self.unlocked_skin_name: Optional[str] = None
        self._outro_done: bool = False
        self.finish_gate: Optional[FinishLineGate] = None

        # Cắt cảnh thoại mở đầu ngắn gọn (chỉ ở X-1, X-5, X-10; bỏ qua khi Boss Rush)
        if not self.boss_rush_mode and self.stage.intro_dialogue:
            self.dialogue_queue: list[tuple[str, str]] = list(self.stage.intro_dialogue)
            self.dialogue_phase: str = "intro"
        else:
            self.dialogue_queue = []
            self.dialogue_phase = "none"
        self.dialogue_idx: int = 0

        # Khởi tạo Mini-Boss (X-5) hoặc Trùm Cuối Chương (X-10)
        self.boss: Optional[BossEntity] = None
        self.boss_projectiles: list[BossProjectile] = []
        self._counter_orb_timer: float = 2.6 if mods.is_mini_boss else 3.2
        self._heart_drop_timer: float = 15.0
        if self.stage.boss_id:
            self.boss = BossEntity(
                self.stage.boss_id,
                ground_y=gs.GROUND_Y,
                hp_scale=mods.boss_hp_scale,
                single_phase=mods.boss_single_phase,
                size_scale=0.84 if mods.is_mini_boss else 1.0,
                is_mini=mods.is_mini_boss,
            )
            self.dino.sword_charges = max(self.dino.sword_charges, 2)
            play_music("music_boss", loop=True)
        else:
            play_music("music_game", loop=True)

    @property
    def distance_meters(self) -> int:
        return int(self.distance_traveled / 14.0)

    def _get_projectile_target(self) -> tuple[float, float] | None:
        if self.boss is not None and not self.boss.defeated:
            return self.boss.center
        return None

    def _apply_active_sword_slash(self) -> bool:
        hit_any = super()._apply_active_sword_slash()
        slash_rect = self.dino.get_slash_rect()
        if slash_rect is None or self.boss is None:
            return hit_any

        # PHẢN ĐÒN KIẾM (Sword Parry): Chém dội ngược đạn Boss gây sát thương cực lớn!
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
                        vx=860.0,
                        vy=0.0,
                        radius=18,
                        damage=dmg,
                        color=(255, 225, 80),
                        kind="parried_bolt",
                        pierce=False,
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
        return hit_any

    def _on_counter_orb_collected(self, ix: float, iy: float) -> None:
        dmg = int(round(28 * self._upg_boss_dmg_mult))
        self.skill.add_energy(16.0)
        if self.boss is not None and not self.boss.defeated:
            self.hero_projectiles.append(
                HeroProjectile(
                    ix, iy, vx=680.0, vy=-40.0, radius=16, damage=dmg,
                    color=(255, 195, 65), kind="counter_orb", pierce=False,
                )
            )
            self.floating_texts.append(FloatingText(ix - 25, iy - 28, t("float_counter_shot"), (255, 210, 75)))
        else:
            self._add_score(15)

    def _on_heart_collected(self, ix: float, iy: float) -> None:
        if self.hp < self.max_hp:
            self.hp += 1
            self.floating_texts.append(FloatingText(ix - 28, iy - 24, "+1 HP!", (255, 105, 135)))
        else:
            self._add_score(20)
            self.skill.add_energy(20.0)
            self.floating_texts.append(FloatingText(ix - 28, iy - 24, "MAX HP +20", (255, 195, 120)))

    def _on_lethal_hit(self, source_obj=None) -> bool:
        """Mất 1 Tim thay vì chết ngay lập tức; chỉ thua khi HP về 0."""
        self.hp = max(0, self.hp - 1)
        self.hits_taken += 1
        self.dino.invuln_timer = gs.STORY_HIT_INVULN_SEC
        self.shake_timer = 0.28
        self.flash_timer = 0.24
        play_sound("hit", volume=0.8)
        if source_obj in self.obstacles:
            self.obstacles.remove(source_obj)
        self.floating_texts.append(
            FloatingText(self.dino.x, self.dino.y - 28, "-1 HP!", (255, 85, 95))
        )
        if self.hp <= 0:
            self.game_over = True
            return True
        return False

    def revive_player(self) -> bool:
        """Hồi sinh 1 lần giữa trận với 2 Tim + 2.4s bất tử và dọn vật cản trước mặt."""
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
        # Xóa vật cản & đạn gần người chơi để hồi sinh không bị đụng lại ngay lập tức
        self.obstacles = [o for o in self.obstacles if o.x > self.dino.x + 320]
        self.boss_projectiles = [bp for bp in self.boss_projectiles if bp.x > self.dino.x + 340]
        self._spawn_burst(
            self.dino.x + 40, self.dino.y + 40,
            [(90, 245, 165), (255, 225, 85), (255, 255, 255)], count=26, speed_scale=1.2,
        )
        self.floating_texts.append(FloatingText(self.dino.x, self.dino.y - 36, t("float_revived"), (100, 255, 165)))
        play_sound("victory", volume=0.7)
        return True

    def compute_stars(self) -> int:
        """Tính 1-3 Sao sau khi thắng màn dựa trên mục tiêu phụ (star2) và số lần mất máu."""
        stars = 1
        st = self.stage
        star2_ok = False
        if st.star2_type == "coins":
            star2_ok = self.coins_earned >= st.star2_target
        elif st.star2_type == "near_miss":
            star2_ok = self.fever.near_miss_count >= st.star2_target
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

    def _compute_target_speed(self, proposed_speed: float) -> float:
        """Giữ tốc độ mượt và ổn định trong trận Boss / Turbo để người chơi dễ đọc chiêu thức."""
        if self.boss is not None:
            boss_cap = gs.OBSTACLE_SPEED_MIN * 1.12 * self.stage.speed_scale
            return min(proposed_speed, boss_cap)
        if self.stage.archetype == "turbo_run":
            turbo_min = gs.OBSTACLE_SPEED_MIN * 1.18 * self.stage.speed_scale
            turbo_cap = gs.OBSTACLE_SPEED_MIN * 1.56 * self.stage.speed_scale
            return max(turbo_min, min(proposed_speed, turbo_cap))
        stage_cap = gs.OBSTACLE_SPEED_MIN * 1.46 * self.stage.speed_scale
        return min(proposed_speed, stage_cap)

    def _spawn_obstacle(self) -> None:
        if self.finish_gate is not None:
            return
        super()._spawn_obstacle()

    def _spawn_hazard(self) -> None:
        if self.finish_gate is not None:
            return
        super()._spawn_hazard()

    def _get_objective_current(self) -> int:
        ot = self.stage.objective_type
        if ot == "score":
            return int(self.score)
        if ot == "distance":
            return int(self.distance_meters)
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

    def _get_progress_ratio(self) -> float:
        st = self.stage
        if st.objective_type in ("boss", "mini_boss") and self.boss is not None:
            return max(0.0, min(1.0, 1.0 - (self.boss.hp / max(1, self.boss.max_hp))))
        return min(1.0, self._get_objective_current() / max(1, st.target_value))

    def _is_goal_reached(self) -> bool:
        if self.stage.objective_type in ("boss", "mini_boss"):
            return self.boss is not None and self.boss.defeated
        return self._get_objective_current() >= self.stage.target_value

    def _is_objective_complete(self) -> bool:
        if self.stage.objective_type in ("boss", "mini_boss"):
            return self.boss is not None and self.boss.defeated
        return self.finish_gate is not None and self.finish_gate.crossed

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
            # Boss Rush tự cộng thưởng tổng ở cuối chuỗi
            self.total_stage_coins = self.coins_earned + 60
            self.total_stage_gems = 10
            return

        # Thưởng lần đầu 100% + thưởng lặp lại 45% để cày lại hợp lý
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
        )
        if skin_unlocked and self.stage.unlock_skin_id:
            meta = get_skin_meta(self.stage.unlock_skin_id)
            self.unlocked_skin_name = t(meta["name_key"])
        if newly:
            self.ui.queue_achievements(newly)

    def _update_extra(self, dt: float) -> bool:
        """Cập nhật Boss, đạn Boss, Lõi Phản Công, Tim hồi máu và kiểm tra hoàn thành màn."""
        # Đồng hồ đếm ngược cho màn Đua Giờ (time_rush)
        if self.stage_time_limit > 0.0 and not self.game_over and not self.game_won:
            self.stage_time_remaining = max(0.0, self.stage_time_remaining - dt)
            if self.stage_time_remaining <= 0.0 and not (self.finish_gate and self.finish_gate.crossed):
                self.game_over = True
                self._finalize_run(won=False, timeout=True)
                return True

        # Trong màn Boss / Mini-Boss, sinh Lõi Phản Công (CounterOrb) định kỳ để bắn trả Boss!
        if self.boss is not None and not self.boss.defeated:
            if self.skill.boss_damage_pending > 0:
                dmg = self.boss.take_damage(self.skill.boss_damage_pending)
                self.skill.boss_damage_pending = 0
                bx, by = self.boss.center
                self._spawn_burst(bx, by, [self.skill.skill_color, (255, 255, 255)], count=24, speed_scale=1.2)
                self.floating_texts.append(FloatingText(bx - 30, by - 40, f"-{dmg}!", (255, 225, 80)))
                self.shake_timer = max(self.shake_timer, 0.22)

            new_boss_projs = self.boss.update(dt, self.game_speed)
            if new_boss_projs:
                self.boss_projectiles.extend(new_boss_projs)

            # Kiểm tra đạn Hero bắn trúng Boss
            boss_rect = self.boss.get_rect()
            for proj in list(self.hero_projectiles):
                if not proj.alive:
                    continue
                if boss_rect.colliderect(proj.get_rect()):
                    dmg = self.boss.take_damage(proj.damage)
                    bx, by = self.boss.center
                    self._spawn_burst(bx, by, [proj.color, (255, 240, 150), (255, 255, 255)], count=18)
                    self.floating_texts.append(FloatingText(bx - 24, by - 34, f"-{dmg}", (255, 215, 75)))
                    self.shake_timer = max(self.shake_timer, 0.14)
                    if not proj.pierce:
                        proj.alive = False
            self.hero_projectiles = [p for p in self.hero_projectiles if p.alive]

            # Cập nhật đạn Boss & kiểm tra va chạm với Dino
            dino_rect = self.dino.get_rect()
            for bp in list(self.boss_projectiles):
                bp.update(dt)
                if not bp.alive or not bp.is_active_hazard():
                    continue
                if dino_rect.colliderect(bp.get_rect()):
                    if self.fever.is_active or self.skill.is_invincible or self.skill.is_phantom_mode:
                        bp.alive = False
                        self._spawn_burst(bp.x, bp.y, [(255, 225, 85), (255, 255, 255)], count=10)
                        continue
                    if self.dino.invuln_timer <= 0.0:
                        bp.alive = False
                        if self._try_absorb_or_take_hit(bp):
                            self._finalize_run(won=False, timeout=False)
                            return True
            self.boss_projectiles = [bp for bp in self.boss_projectiles if bp.alive]

            # Sinh CounterOrb đều đặn (nhanh hơn cho Mini-Boss X-5!)
            self._counter_orb_timer -= dt
            if self._counter_orb_timer <= 0.0:
                self._counter_orb_timer = 2.5 if self.stage.modifiers.is_mini_boss else 3.2
                y_off = self._rng.choice([12.0, 58.0, 96.0])
                self.items.append(CounterOrbItem(float(gs.SCREEN_WIDTH + 60), self.game_speed, gs.GROUND_Y, y_offset=y_off))

        # Sinh vật phẩm Hồi Tim nếu người chơi đang mất máu (trừ màn Cửa Tử hp_override == 1)
        if self.hp < self.max_hp and self.max_hp > 1:
            self._heart_drop_timer -= dt
            if self._heart_drop_timer <= 0.0:
                self._heart_drop_timer = 16.0
                self.items.append(HeartItem(float(gs.SCREEN_WIDTH + 90), self.game_speed, gs.GROUND_Y))

        # Khi đạt đủ mục tiêu ở mọi màn không phải Boss -> thả Cổng Về Đích (FinishLineGate) & dừng sinh vật cản!
        if self.stage.objective_type not in ("boss", "mini_boss"):
            if self.finish_gate is None and self._is_goal_reached():
                self.finish_gate = FinishLineGate(float(gs.SCREEN_WIDTH + 120), ground_y=gs.GROUND_Y)
                self.obstacles = [o for o in self.obstacles if o.x < gs.SCREEN_WIDTH - 40]
                self.ui.trigger_biome_banner(t("story_finish_spawned"), (255, 220, 75), raw_text=True)
                play_sound("score", volume=0.85)
            elif self.finish_gate is not None and not self.finish_gate.crossed:
                self.finish_gate.update(self.game_speed, dt)
                if self.dino.x + self.dino.width >= self.finish_gate.x + 26:
                    self.finish_gate.crossed = True
                    self._spawn_burst(
                        self.finish_gate.x + 40,
                        self.ground_y - 70 if hasattr(self, "ground_y") else gs.GROUND_Y - 70,
                        [(255, 215, 55), (255, 75, 95), (90, 235, 165), (95, 220, 255)],
                        count=44,
                        speed_scale=1.4,
                    )

        if self._is_objective_complete():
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

    def update(self, action=None, jump_held: bool = False, dt: float = 1.0 / 60.0) -> None:
        if self.dialogue_phase != "none":
            self.particles = [p for p in self.particles if p.update(dt)]
            self.ui.update(0.0, dt=dt)
            return
        super().update(action=action, jump_held=jump_held, dt=dt)

    def advance_dialogue(self) -> None:
        """Chuyển sang câu thoại tiếp theo hoặc đóng cắt cảnh để vào trận / kết thúc màn."""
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
        """Bỏ qua toàn bộ hộp thoại hiện tại ngay lập tức."""
        if self.dialogue_phase == "none":
            return
        play_sound("menu_click", volume=0.6)
        prev_phase = self.dialogue_phase
        self.dialogue_phase = "none"
        self.dialogue_queue = []
        self.dialogue_idx = 0
        if prev_phase == "outro":
            self._finalize_run(won=True, timeout=False)

    def _draw_night_spotlight(self) -> None:
        """Hiệu ứng Đêm Tối (night_raid) với chùm đèn pha rộng phía trước Dino — kịch tính nhưng vẫn 100% dễ nhìn!"""
        if self._night_surface is None:
            self._night_surface = pygame.Surface((gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT), pygame.SRCALPHA)
        surf = self._night_surface
        surf.fill((6, 8, 22, 168))

        ox = int(self.dino.x + self.dino.width * 0.65)
        oy = int(self.dino.y + self.dino.height * 0.45)
        # Vùng sáng ngoài mở rộng mượt về bên phải (không bị cắt cạnh thẳng giữa màn hình)
        outer_cone = [
            (ox - 54, oy - 68),
            (gs.SCREEN_WIDTH + 20, gs.GROUND_Y - 340),
            (gs.SCREEN_WIDTH + 20, gs.GROUND_Y + 32),
            (ox - 54, gs.GROUND_Y + 32),
        ]
        pygame.draw.polygon(surf, (6, 8, 22, 68), outer_cone)
        # Lõi chùm đèn pha trong suốt hoàn toàn phủ kín hành lang nhảy/cúi phía trước
        inner_cone = [
            (ox - 16, oy - 42),
            (gs.SCREEN_WIDTH + 20, gs.GROUND_Y - 250),
            (gs.SCREEN_WIDTH + 20, gs.GROUND_Y + 14),
            (ox - 16, gs.GROUND_Y + 14),
        ]
        pygame.draw.polygon(surf, (0, 0, 0, 0), inner_cone)
        pygame.draw.circle(surf, (0, 0, 0, 0), (int(self.dino.x + self.dino.width * 0.5), oy), 82)
        self.screen.blit(surf, (0, 0))

    def _draw_extra_world(self) -> None:
        if self.finish_gate is not None:
            self.finish_gate.draw(self.screen)
        if self.boss is not None:
            self.boss.draw(self.screen)
        for bp in self.boss_projectiles:
            bp.draw(self.screen)

    def _format_short_hud_label(self) -> str:
        st = self.stage
        if self.finish_gate is not None:
            base = f"{st.id} • {t('story_finish_gate')}!"
        else:
            cur = min(st.target_value, self._get_objective_current())
            unit_key = {
                "score": "unit_pts",
                "collect_coins": "coins_label",
                "dodge_aerial": "unit_air",
                "destroy_obstacles": "unit_kill",
                "dodge_obstacles": "unit_dodge",
                "fever_trigger": "unit_fever",
            }.get(st.objective_type, "unit_pts")
            base = f"{st.id} • {cur}/{st.target_value} {t(unit_key)}"
        if self.stage_time_limit > 0.0:
            sec = max(0, int(self.stage_time_remaining + 0.99))
            return f"{base}  |  {sec}s"
        return base

    def _draw_world_lighting(self) -> None:
        if self.stage.modifiers.night_mode:
            self._draw_night_spotlight()

    def _draw_extra_hud(self, mouse_pos: Optional[tuple[int, int]] = None) -> None:
        boss_name = None
        if self.boss is not None:
            prefix = "MINI-BOSS " if self.boss.is_mini else ""
            boss_name = f"{prefix}{t(self.boss.spec.name_key)}"
        accent = ARCHETYPE_COLORS.get(self.stage.archetype, (85, 225, 145))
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
        # Vẽ nền, nhân vật, Boss & HUD mà chưa vẽ bảng Game Over mặc định của Solo
        saved_won, saved_over = self.game_won, self.game_over
        self.game_won, self.game_over = False, False
        super().draw(mouse_pos=mouse_pos)
        self.game_won, self.game_over = saved_won, saved_over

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
            self.ui.draw_story_defeat(
                self.screen,
                stage_label=stage_lbl,
                can_revive=not self.revive_used,
                gems_balance=get_profile().gems,
                revive_gem_cost=5,
                has_remove_ads=monet.has_removed_ads(),
                mouse_pos=mouse_pos,
            )

    async def run(self) -> str:
        """Vòng lặp chơi 1 màn Cốt Truyện chuẩn Async (Pygbag + Desktop + Mobile)."""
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
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        act = self.ui.hit_test_pause(map_event_pos(event.pos))
                        if act == "resume":
                            self.paused = False
                        elif act == "restart":
                            self.reset()
                        elif act == "menu":
                            return "campaign"
                    elif event.type == pygame.FINGERDOWN:
                        act = self.ui.hit_test_pause(self.dm.finger_to_virtual(event.x, event.y))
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
                            if get_profile().spend_gems(5):
                                self.revive_player()
                        elif act == "restart":
                            play_sound("menu_click", volume=0.7)
                            self.reset()
                        elif act == "campaign":
                            play_sound("menu_click", volume=0.7)
                            return "campaign"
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

            if not self.paused and not self.game_over and not self.game_won and self.dialogue_phase == "none":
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
            if self.boss_rush_mode and self.game_won:
                return "boss_rush_next"
            self.draw(mouse_pos=mouse_pos)
            present_frame()
            await asyncio.sleep(0)

        return "campaign"


async def run_story_stage(screen: pygame.Surface, stage_id: str) -> str:
    """Chạy 1 màn Cốt Truyện theo stage_id ('1-1'..'6-3'). Hỗ trợ chuyển thẳng màn kế tiếp."""
    cur_id = stage_id
    while True:
        res = await StoryGameSession(screen, stage_id=cur_id).run()
        if res.startswith("next:"):
            cur_id = res.split(":", 1)[1]
            continue
        return res


async def run_boss_rush(screen: pygame.Surface) -> str:
    """Chế độ Boss Rush sau khi phá đảo: đánh liên tiếp 6 Boss từ Storm Roc đến Chrono Rex!"""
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
            cur_hp = min(sess.max_hp, sess.hp + 1)  # Hồi +1 Tim sau mỗi Boss hạ gục
            continue
        break

    if cleared > 0:
        profile.update_highscore("boss_rush", cleared)
        profile.add_coins(cleared * 75)
        profile.add_gems(cleared * 8)
    return "campaign"
