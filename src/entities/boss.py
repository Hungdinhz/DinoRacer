"""
Boss Entity - Hệ thống 6 Boss Cuối Chương (Story Campaign & Boss Rush):
- Storm Roc, Pharaoh Scorp, Magma Wyrm, Frost Titan, OMEGA-99, và Trùm Cuối CHRONO REX!
- Hỗ trợ hoạt ảnh 4 frame (idle + enraged Phase 2), cảnh báo chiêu thức rõ ràng (telegraphing),
  nhận sát thương có flash trắng & nổ Slow-Mo khi bị hạ gục.
"""
from __future__ import annotations

import math
import random
import pygame

import config.settings as gs
from config.campaign import BossSpec, get_boss_spec
from src.core.resources import get_boss_sheet, play_sound
from src.entities.projectiles import BossProjectile


class BossEntity:
    """Thực thể Boss chiến đấu song song bên phải màn hình."""

    def __init__(
        self,
        boss_id: str,
        ground_y: int = gs.GROUND_Y,
        hp_scale: float = 1.0,
        single_phase: bool = False,
        size_scale: float = 1.0,
        is_mini: bool = False,
    ) -> None:
        self.spec: BossSpec = get_boss_spec(boss_id)
        self.boss_id: str = self.spec.id
        self.ground_y: int = ground_y
        self.is_mini: bool = bool(is_mini)
        self.single_phase: bool = bool(single_phase)
        bw, bh = self.spec.size
        self.width = max(72, int(round(bw * size_scale)))
        self.height = max(72, int(round(bh * size_scale)))

        self.max_hp: int = max(60, int(round(self.spec.max_hp * hp_scale)))
        self.hp: int = self.max_hp
        self.target_x: float = float(gs.SCREEN_WIDTH - self.width - 52)
        self.x: float = float(gs.SCREEN_WIDTH + 90)
        self.base_y: float = float(ground_y - self.height - 65)
        self.y: float = self.base_y

        self.enraged: bool = False
        self.defeated: bool = False
        self.entering: bool = True
        self.hit_flash: float = 0.0
        self.swoop_timer: float = 0.0
        self._attack_timer: float = 1.25 if self.is_mini else 1.6
        self._pattern_idx: int = 0
        self._anim_timer: float = 0.0
        self._anim_frame: int = 0
        self._bob_phase: float = 0.0

    @property
    def center(self) -> tuple[float, float]:
        return (self.x + self.width * 0.5, self.y + self.height * 0.5)

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x + 14), int(self.y + 14), self.width - 28, self.height - 28)

    def take_damage(self, amount: int) -> int:
        """Gây sát thương lên Boss; tự chuyển Phase 2 Enraged khi HP <= 50%."""
        if self.defeated:
            return 0
        dmg = max(1, int(amount))
        self.hp = max(0, self.hp - dmg)
        self.hit_flash = 0.16
        play_sound("boss_hit", volume=0.75)

        if not self.single_phase and not self.enraged and self.hp > 0 and self.hp <= self.max_hp * 0.5:
            self.enraged = True
            play_sound("boss_warning", volume=0.85)

        if self.hp <= 0:
            self.defeated = True
            play_sound("boss_defeat", volume=0.9)
        return dmg

    def update(self, dt: float, game_speed: float) -> list[BossProjectile]:
        """Cập nhật Boss và trả về danh sách đạn/chiêu mới vừa tung ra."""
        dt = max(0.0, min(dt, gs.MAX_DT))
        self._bob_phase += dt * (4.2 if self.enraged else 2.6)
        self._anim_timer += dt
        if self._anim_timer >= 0.14:
            self._anim_timer = 0.0
            self._anim_frame = (self._anim_frame + 1) % 4

        if self.hit_flash > 0.0:
            self.hit_flash = max(0.0, self.hit_flash - dt)

        if self.defeated:
            self.y += 120.0 * dt
            return []

        # Hoạt ảnh tiến vào đấu trường
        if self.entering:
            self.x -= 280.0 * dt
            if self.x <= self.target_x:
                self.x = self.target_x
                self.entering = False
                play_sound("boss_warning", volume=0.7)
            return []

        # Nhấp nhô hoặc lao sà ngắn
        if self.swoop_timer > 0.0:
            self.swoop_timer = max(0.0, self.swoop_timer - dt)
            self.y = self.base_y + math.sin(self.swoop_timer * math.pi * 1.4) * 55.0
        else:
            self.y = self.base_y + math.sin(self._bob_phase) * 24.0

        # Đếm ngược tung chiêu
        spawned: list[BossProjectile] = []
        self._attack_timer -= dt
        if self._attack_timer <= 0.0:
            interval = self.spec.enraged_interval if self.enraged else self.spec.attack_interval
            self._attack_timer = interval
            pattern = self.spec.pattern_kinds[self._pattern_idx % len(self.spec.pattern_kinds)]
            self._pattern_idx += 1
            spawned.extend(self._fire_pattern(pattern, game_speed))

        return spawned

    def _fire_pattern(self, pattern: str, game_speed: float) -> list[BossProjectile]:
        col = (255, 70, 95) if self.enraged else self.spec.accent_color
        spd = max(460.0, game_speed * 58.0) * (1.16 if self.enraged else 1.0)
        out: list[BossProjectile] = []

        if pattern == "low_wave":
            # Sóng xung kích mặt đất -> nhảy vượt qua (có thể dùng Kiếm chém phản đòn!)
            out.append(
                BossProjectile(
                    self.x - 10,
                    self.ground_y - 46,
                    vx=-spd,
                    width=52,
                    height=44,
                    color=col,
                    kind="low_wave",
                    parriable=True,
                )
            )
        elif pattern == "high_bolt":
            # Đạn năng lượng ngang đầu (đứng trúng, cúi chui lọt 100%, hoặc chém kiếm phản đòn!)
            out.append(
                BossProjectile(
                    self.x - 14,
                    self.ground_y - 98,
                    vx=-spd * 1.06,
                    width=54,
                    height=30,
                    color=col,
                    kind="high_bolt",
                    parriable=True,
                )
            )
        elif pattern == "meteor_rain":
            # 2-3 thiên thạch rơi XUỐNG PHÍA TRƯỚC XA (x >= 680) rồi lăn/trượt trên mặt đất để người chơi NHẢY QUA công bằng 100%!
            # KHÔNG BAO GIỜ rơi thẳng lên đầu Dino (x = 110)!
            count = 3 if self.enraged else 2
            ground_slide_vx = -max(390.0, game_speed * 54.0)
            for i in range(count):
                tx = 680.0 + i * 245.0 + random.uniform(-20, 20)
                out.append(
                    BossProjectile(
                        tx,
                        24.0,
                        vx=ground_slide_vx,
                        vy=980.0,
                        width=46,
                        height=46,
                        color=col,
                        kind="meteor",
                        parriable=True,
                        warn_timer=0.62 + i * 0.18,
                    )
                )
        elif pattern == "laser_sweep":
            # Tia laser quét ngang có cảnh báo rõ 0.85s: tầm thấp (nhảy vượt) hoặc tầm đầu (cúi chui lọt >= 32px!)
            low_beam = (self._pattern_idx % 2 == 0)
            by = (self.ground_y - 38) if low_beam else (self.ground_y - 110)
            out.append(
                BossProjectile(
                    0.0,
                    by,
                    vx=0.0,
                    width=gs.SCREEN_WIDTH - 140,
                    height=22,
                    color=col,
                    kind="laser_sweep",
                    parriable=False,
                    warn_timer=0.85,
                )
            )
        else:  # swoop
            self.swoop_timer = 0.7
            out.append(
                BossProjectile(
                    self.x - 16,
                    self.ground_y - 96,
                    vx=-spd * 1.15,
                    width=56,
                    height=32,
                    color=col,
                    kind="high_bolt",
                    parriable=True,
                )
            )
            if self.enraged:
                out.append(
                    BossProjectile(
                        self.x + 110,
                        self.ground_y - 44,
                        vx=-spd * 1.02,
                        width=48,
                        height=40,
                        color=col,
                        kind="low_wave",
                        parriable=True,
                    )
                )
        return out

    def draw(self, screen: pygame.Surface) -> None:
        # Bóng mặt đất
        shadow_r = pygame.Rect(int(self.x + 24), int(self.ground_y - 12), self.width - 48, 14)
        pygame.draw.ellipse(screen, (20, 14, 30), shadow_r)

        # Dấu hiệu Phase 2 Cuồng Nộ bằng góc tia năng lượng sắc cạnh (KHÔNG vẽ vòng tròn bóng!)
        if self.enraged and not self.defeated:
            bx, by, bw, bh = int(self.x - 4), int(self.y - 4), self.width + 8, self.height + 8
            col = (255, 68, 86) if int(self._bob_phase * 2.5) % 2 == 0 else (255, 205, 68)
            clen = 18
            for (px, py, dx, dy) in (
                (bx, by, 1, 1),
                (bx + bw, by, -1, 1),
                (bx, by + bh, 1, -1),
                (bx + bw, by + bh, -1, -1),
            ):
                pygame.draw.line(screen, col, (px, py), (px + dx * clen, py), 3)
                pygame.draw.line(screen, col, (px, py), (px, py + dy * clen), 3)

        frames = get_boss_sheet(self.boss_id, self.enraged, self.width, self.height)
        if frames:
            img = frames[self._anim_frame % len(frames)]
            if self.hit_flash > 0.0:
                flashed = img.copy()
                flashed.fill((120, 120, 120, 0), special_flags=pygame.BLEND_RGBA_ADD)
                screen.blit(flashed, (int(self.x), int(self.y)))
            else:
                screen.blit(img, (int(self.x), int(self.y)))
        else:
            pygame.draw.rect(screen, self.spec.accent_color, self.get_rect(), border_radius=16)
