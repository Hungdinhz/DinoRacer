"""
Active Hero Skills & FEVER Mode Controller:
- SkillController: Nạp năng lượng (0..100%) và thực thi 10 Kỹ Năng Chủ Động hoàn toàn khác biệt!
- FeverController: Phát hiện Near-Miss (Né Sát Nút < 26px) và bùng nổ FEVER TIME (5s bất tử + hóa vật cản thành Xu!).
"""
from __future__ import annotations

import math
import random
import pygame

import config.settings as gs
from config.skins import get_skin_meta
from src.core.resources import play_sound
from src.entities.projectiles import HeroProjectile


class SkillController:
    """Điều khiển thanh năng lượng và thực thi 10 Chiêu Thức Chủ Động theo Skin hiện tại."""

    def __init__(self, skin_id: str, charge_mult: float = 1.0, boss_dmg_mult: float = 1.0) -> None:
        self.meta = get_skin_meta(skin_id)
        self.skin_id = self.meta["id"]
        self.skill_id: str = self.meta.get("skill_id", "primal_roar")
        self.skill_color: tuple[int, int, int] = self.meta.get("skill_color", (255, 215, 70))
        self.base_duration: float = float(self.meta.get("skill_duration", 2.0))
        self.base_boss_damage: int = int(self.meta.get("skill_boss_damage", 38))
        self.max_energy: float = float(self.meta.get("skill_point_cost", gs.SKILL_MAX_ENERGY))

        skin_charge = float(self.meta.get("passive", {}).get("skill_charge_mult", 1.0))
        self.charge_mult: float = float(charge_mult) * skin_charge
        self.boss_dmg_mult: float = float(boss_dmg_mult)

        self.energy: float = 0.0  # Phải tích điểm thực sự (~210-300 điểm tùy nhân vật, không tự đầy miễn phí!)
        self.active_timer: float = 0.0
        self.max_active_duration: float = self.base_duration
        self.uses_count: int = 0
        self._sub_timer: float = 0.0
        self._shots_remaining: int = 0
        self._roar_radius: float = 0.0
        self._lightning_xs: list[float] = []
        self._phased_obs_ids: set[int] = set()
        self.boss_damage_pending: int = 0

    @property
    def is_ready(self) -> bool:
        return self.energy >= self.max_energy and self.active_timer <= 0.0

    @property
    def is_active(self) -> bool:
        return self.active_timer > 0.0

    @property
    def is_invincible(self) -> bool:
        return self.is_active and self.skill_id in (
            "inferno_dash",
            "phantom_phase",
            "colossal_slime",
            "thunder_blink",
            "supernova",
            "cosmic_flight",
        )

    @property
    def is_frozen_world(self) -> bool:
        return self.is_active and self.skill_id == "absolute_zero"

    @property
    def is_flight_mode(self) -> bool:
        return self.is_active and self.skill_id == "cosmic_flight"

    @property
    def is_phantom_mode(self) -> bool:
        return self.is_active and self.skill_id == "phantom_phase"

    @property
    def is_colossal_mode(self) -> bool:
        return self.is_active and self.skill_id == "colossal_slime"

    @property
    def speed_multiplier(self) -> float:
        if not self.is_active:
            return 1.0
        if self.skill_id == "inferno_dash":
            return 1.42
        if self.skill_id == "thunder_blink":
            return 1.55
        return 1.0

    def add_energy(self, amount: float) -> None:
        if self.active_timer > 0.0 or amount <= 0.0:
            return
        self.energy = min(self.max_energy, self.energy + float(amount) * self.charge_mult)

    def set_start_ratio(self, pct: float) -> None:
        """Đặt điểm Skill khởi đầu theo tỷ lệ phần trăm (0..100)."""
        ratio = max(0.0, min(1.0, float(pct) / 100.0))
        self.energy = min(self.max_energy, self.max_energy * ratio)

    def scaled_boss_damage(self) -> int:
        return max(10, int(round(self.base_boss_damage * self.boss_dmg_mult)))

    def activate(self, dino) -> tuple[bool, list[HeroProjectile]]:
        """Kích hoạt kỹ năng chủ động khi thanh năng lượng đạt 100%."""
        if not self.is_ready:
            return False, []
        self.energy = 0.0
        self.active_timer = self.base_duration
        self.max_active_duration = self.base_duration
        self.uses_count += 1
        self._sub_timer = 0.0
        self._phased_obs_ids.clear()
        self._lightning_xs = []
        spawned: list[HeroProjectile] = []

        if self.skill_id == "plasma_beam":
            play_sound("laser_beam", volume=0.85)
        else:
            play_sound("skill_activate", volume=0.85)

        if self.skill_id == "primal_roar":
            self._roar_radius = 40.0
            self.boss_damage_pending += self.scaled_boss_damage()
        elif self.skill_id == "shuriken_storm":
            self._shots_remaining = 6
            self._sub_timer = 0.0
        elif self.skill_id == "thunder_blink":
            d = getattr(dino, "facing", 1)
            cx = dino.x + dino.width * 0.5
            self._lightning_xs = [cx + d * 170, cx + d * 360, cx + d * 560]
            self.boss_damage_pending += self.scaled_boss_damage()
        elif self.skill_id == "supernova":
            dino.has_shield = True
            self._shots_remaining = 8
            self._sub_timer = 0.0
        elif self.skill_id in ("inferno_dash", "absolute_zero", "cosmic_flight", "phantom_phase", "colossal_slime", "plasma_beam"):
            self.boss_damage_pending += self.scaled_boss_damage()

        return True, spawned

    def update(self, dt: float, dino, camera_x: float = 0.0) -> list[HeroProjectile]:
        dt = max(0.0, min(dt, gs.MAX_DT))
        spawned: list[HeroProjectile] = []

        if self.active_timer <= 0.0:
            if gs.SKILL_PASSIVE_CHARGE_PER_SEC > 0.0:
                self.add_energy(gs.SKILL_PASSIVE_CHARGE_PER_SEC * dt)
            return spawned

        self.active_timer = max(0.0, self.active_timer - dt)
        facing = getattr(dino, "facing", 1)
        ws = bool(getattr(dino, "platformer_mode", False))

        if self.skill_id == "primal_roar":
            self._roar_radius += 1350.0 * dt

        elif self.skill_id == "shuriken_storm" and self._shots_remaining > 0:
            self._sub_timer -= dt
            if self._sub_timer <= 0.0:
                self._sub_timer = 0.20
                self._shots_remaining -= 1
                sy = dino.y + 18 + (self._shots_remaining % 3) * 18
                sx = (dino.x + dino.width + 6) if facing > 0 else (dino.x - 6)
                per_dmg = max(6, self.scaled_boss_damage() // 6)
                spawned.append(
                    HeroProjectile(
                        sx,
                        sy,
                        vx=880.0 * facing,
                        vy=(-50.0 if self._shots_remaining % 2 == 0 else 25.0),
                        radius=14,
                        damage=per_dmg,
                        color=(245, 65, 85),
                        kind="shuriken",
                        pierce=False,
                        world_space=ws,
                    )
                )

        elif self.skill_id == "supernova" and self._shots_remaining > 0:
            self._sub_timer -= dt
            if self._sub_timer <= 0.0:
                self._sub_timer = 0.28
                self._shots_remaining -= 1
                mx = camera_x + 180.0 + (8 - self._shots_remaining) * 118.0
                per_dmg = max(8, self.scaled_boss_damage() // 8)
                spawned.append(
                    HeroProjectile(
                        mx,
                        -20.0,
                        vx=180.0 * facing,
                        vy=780.0,
                        radius=18,
                        damage=per_dmg,
                        color=(255, 205, 70),
                        kind="supernova_meteor",
                        pierce=True,
                        world_space=ws,
                    )
                )

        return spawned

    def get_damage_zone(self, dino) -> pygame.Rect | None:
        """Trả về vùng quét phá hủy chướng ngại vật/quái của kỹ năng đang kích hoạt (theo hướng mặt facing!)."""
        if not self.is_active:
            return None
        facing = getattr(dino, "facing", 1)
        if self.skill_id == "plasma_beam":
            if facing >= 0:
                return pygame.Rect(int(dino.x + dino.width - 10), int(dino.y - 26), gs.SCREEN_WIDTH, 118)
            return pygame.Rect(int(dino.x - gs.SCREEN_WIDTH + 10), int(dino.y - 26), gs.SCREEN_WIDTH, 118)
        if self.skill_id == "primal_roar":
            cx, cy = int(dino.x + dino.width * 0.5), int(dino.y + dino.height * 0.5)
            r = int(self._roar_radius)
            return pygame.Rect(cx - r, cy - r, r * 2, r * 2)
        if self.skill_id in ("inferno_dash", "colossal_slime"):
            return dino.get_rect().inflate(48, 36)
        if self.skill_id == "thunder_blink":
            base_y = int(dino.y + dino.height) if getattr(dino, "platformer_mode", False) else int(dino.ground_y)
            if facing >= 0:
                return pygame.Rect(int(dino.x), base_y - 280, 620, 300)
            return pygame.Rect(int(dino.x + dino.width - 620), base_y - 280, 620, 300)
        return None

    def draw_vfx(self, screen: pygame.Surface, dino, camera_offset: tuple[int, int] = (0, 0)) -> None:
        """Vẽ hiệu ứng hình ảnh toàn màn hình cực kỳ ấn tượng (hỗ trợ 2 hướng + Camera2D)."""
        if not self.is_active:
            return
        ox, oy = camera_offset
        facing = getattr(dino, "facing", 1)
        cx = int(dino.x + dino.width * 0.5 - ox)
        cy = int(dino.y + dino.height * 0.5 - oy)

        if self.skill_id == "primal_roar":
            r = max(12, int(self._roar_radius))
            pygame.draw.circle(screen, (255, 225, 85), (cx, cy), r, 8)
            if r > 28:
                pygame.draw.circle(screen, (255, 250, 195), (cx, cy), r - 18, 4)

        elif self.skill_id == "inferno_dash":
            for k in range(3):
                pygame.draw.circle(screen, (255, 95 + k * 45, 30), (cx - facing * k * 14, cy), 48 - k * 8, 5)
            pygame.draw.polygon(
                screen,
                (255, 160, 45),
                [(cx - facing * 25, cy - 30), (cx - facing * 115, cy), (cx - facing * 25, cy + 30)],
            )

        elif self.skill_id == "absolute_zero":
            pygame.draw.rect(screen, (125, 235, 255), (0, 0, gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT), 10)
            pygame.draw.circle(screen, (175, 245, 255), (cx, cy), 56, 3)

        elif self.skill_id == "plasma_beam":
            by = int(dino.y + 18 - oy)
            pulse = int(math.sin(self.active_timer * 40.0) * 6)
            if facing >= 0:
                bx = int(dino.x + dino.width - 6 - ox)
                pygame.draw.rect(screen, (55, 225, 255), (bx, by - 28 - pulse // 2, gs.SCREEN_WIDTH, 76 + pulse))
                pygame.draw.rect(screen, (230, 252, 255), (bx, by - 10, gs.SCREEN_WIDTH, 34))
                pygame.draw.circle(screen, (255, 255, 255), (bx + 10, by + 8), 32)
            else:
                bx = int(dino.x + 6 - ox)
                pygame.draw.rect(screen, (55, 225, 255), (bx - gs.SCREEN_WIDTH, by - 28 - pulse // 2, gs.SCREEN_WIDTH, 76 + pulse))
                pygame.draw.rect(screen, (230, 252, 255), (bx - gs.SCREEN_WIDTH, by - 10, gs.SCREEN_WIDTH, 34))
                pygame.draw.circle(screen, (255, 255, 255), (bx - 10, by + 8), 32)

        elif self.skill_id == "cosmic_flight":
            pygame.draw.circle(screen, (255, 210, 95), (cx, cy), 52, 3)
            pygame.draw.ellipse(screen, (185, 130, 255), (cx - 64, cy - 18, 128, 36), 3)

        elif self.skill_id == "phantom_phase":
            pygame.draw.circle(screen, (190, 115, 255), (cx, cy), 48, 3)
            pygame.draw.circle(screen, (115, 240, 230), (cx - facing * 16, cy), 38, 2)

        elif self.skill_id == "colossal_slime":
            pygame.draw.circle(screen, (75, 245, 175), (cx, cy - 22), 78, 5)
            pygame.draw.circle(screen, (255, 220, 75), (cx, cy - 22), 68, 2)

        elif self.skill_id == "thunder_blink":
            gy = int((dino.y + dino.height) - oy) if getattr(dino, "platformer_mode", False) else int(dino.ground_y - oy)
            for lx_world in self._lightning_xs:
                lx = int(lx_world - ox)
                pts = [(lx, 0)]
                for step_y in range(80, max(120, gy), 75):
                    pts.append((int(lx + random.randint(-18, 18)), step_y))
                pts.append((lx, max(120, gy)))
                pygame.draw.lines(screen, (255, 238, 90), False, pts, 5)
                pygame.draw.lines(screen, (255, 255, 255), False, pts, 2)

        elif self.skill_id == "supernova":
            pygame.draw.rect(screen, (255, 205, 75), (0, 0, gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT), 8)
            pygame.draw.circle(screen, (255, 225, 95), (cx, cy), 62, 4)


class FeverController:
    """Quản lý thanh FEVER (0..500 điểm!) & phát hiện Né Sát Nút (Near-Miss)."""

    def __init__(
        self,
        gain_mult: float = 1.0,
        max_gauge: float = gs.FEVER_MAX,
        duration: float = gs.FEVER_DURATION,
    ) -> None:
        self.gauge: float = 0.0
        self.max_gauge: float = max(100.0, float(max_gauge))
        self.duration: float = max(3.0, float(duration))
        self.active_timer: float = 0.0
        self.triggers_count: int = 0
        self.near_miss_count: int = 0
        self.gain_mult: float = max(0.5, float(gain_mult))
        self._near_missed_ids: set[int] = set()
        self._rainbow_phase: float = 0.0

    @property
    def is_active(self) -> bool:
        return self.active_timer > 0.0

    def reset(self) -> None:
        self.gauge = 0.0
        self.active_timer = 0.0
        self.triggers_count = 0
        self.near_miss_count = 0
        self._near_missed_ids.clear()

    def add_gauge(self, amount: float) -> bool:
        """Cộng điểm thanh FEVER; trả về True đúng frame vừa bùng nổ FEVER TIME!"""
        if self.is_active or amount <= 0.0:
            return False
        self.gauge = min(self.max_gauge, self.gauge + float(amount) * self.gain_mult)
        if self.gauge >= self.max_gauge:
            self.gauge = 0.0
            self.active_timer = self.duration
            self.triggers_count += 1
            play_sound("fever_start", volume=0.85)
            return True
        return False

    def check_near_miss(self, dino_rect: pygame.Rect, obs) -> bool:
        """True nếu người chơi vừa né sát chướng ngại vật trong khoảng < 26px."""
        oid = id(obs)
        if oid in self._near_missed_ids:
            return False
        obs_r = obs.get_rect()
        if obs_r.right < dino_rect.left - 8 or obs_r.left > dino_rect.right + 8:
            return False
        # Đang vượt sát ngay trên đầu hoặc ngay bên dưới vật cản
        inflated = obs_r.inflate(gs.NEAR_MISS_MARGIN_PX * 2, gs.NEAR_MISS_MARGIN_PX * 2)
        if dino_rect.colliderect(inflated) and not dino_rect.colliderect(obs_r):
            self._near_missed_ids.add(oid)
            if len(self._near_missed_ids) > 128:
                self._near_missed_ids.clear()
            self.near_miss_count += 1
            play_sound("near_miss", volume=0.6)
            return True
        return False

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._rainbow_phase += dt * 7.0
        if self.active_timer > 0.0:
            self.active_timer = max(0.0, self.active_timer - dt)

    def draw_overlay(self, screen: pygame.Surface) -> None:
        if not self.is_active:
            return
        r = int(180 + 75 * math.sin(self._rainbow_phase))
        g = int(180 + 75 * math.sin(self._rainbow_phase + 2.1))
        b = int(180 + 75 * math.sin(self._rainbow_phase + 4.2))
        pygame.draw.rect(screen, (r, g, b), (0, 0, gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT), 10)
