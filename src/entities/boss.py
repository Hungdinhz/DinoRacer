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
    """Thực thể Boss hỗ trợ cả đấu song song Runner VÀ Đấu Trường Platformer 2D (đổi cánh Trái/Phải + Stompable Dizzy!)."""

    def __init__(
        self,
        boss_id: str,
        ground_y: int = gs.GROUND_Y,
        hp_scale: float = 1.0,
        single_phase: bool = False,
        size_scale: float = 1.0,
        is_mini: bool = False,
        arena_mode: bool = False,
        arena_left: float = 72.0,
        arena_right: float = 1464.0,
    ) -> None:
        self.spec: BossSpec = get_boss_spec(boss_id)
        self.boss_id: str = self.spec.id
        self.ground_y: int = ground_y
        self.is_mini: bool = bool(is_mini)
        self.single_phase: bool = bool(single_phase)
        self.arena_mode: bool = bool(arena_mode)
        self.arena_left: float = float(arena_left)
        self.arena_right: float = float(arena_right)
        bw, bh = self.spec.size
        self.width = max(72, int(round(bw * size_scale)))
        self.height = max(72, int(round(bh * size_scale)))

        self.max_hp: int = max(60, int(round(self.spec.max_hp * hp_scale)))
        self.hp: int = self.max_hp
        if self.arena_mode:
            self.target_x: float = float(self.arena_right - self.width - 48.0)
            self.x: float = float(self.arena_right + 80.0)
        else:
            self.target_x = float(gs.SCREEN_WIDTH - self.width - 52)
            self.x = float(gs.SCREEN_WIDTH + 90)
        self.base_y: float = float(ground_y - self.height - 65)
        self.y: float = self.base_y
        self.facing: int = -1  # -1 nhìn trái, +1 nhìn phải
        self._arena_side: int = 1  # +1 ở cánh phải, -1 ở cánh trái
        self._reposition_timer: float = 5.5
        self._attacks_since_dizzy: int = 0
        self.dizzy_timer: float = 0.0  # > 0: Boss choáng thấp xuống -> người chơi NHẢY DẪM ĐẦU (Stomp) được!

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

    @property
    def is_stomp_vulnerable(self) -> bool:
        return self.arena_mode and (not self.defeated) and (not self.entering) and self.dizzy_timer > 0.0

    def get_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x + 14), int(self.y + 14), self.width - 28, self.height - 28)

    def get_stomp_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x + 12), int(self.y - 6), self.width - 24, 34)

    def on_stomped(self, damage: int) -> int:
        """Nhận cú dẫm đầu chí mạng từ Dino trong chế độ Đấu Trường 2D."""
        dealt = self.take_damage(damage)
        self.dizzy_timer = 0.0
        # Ngay sau khi bị dẫm, đổi sang cánh đối diện để tạo nhịp đấu kịch tính!
        if self.arena_mode and not self.defeated:
            self._arena_side *= -1
            self.target_x = (
                self.arena_right - self.width - 48.0
                if self._arena_side > 0
                else self.arena_left + 48.0
            )
        return dealt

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

    def update(
        self,
        dt: float,
        game_speed: float,
        player_pos: tuple[float, float] | None = None,
    ) -> list[BossProjectile]:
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

        if self.arena_mode:
            if player_pos is not None:
                self.facing = -1 if player_pos[0] < (self.x + self.width * 0.5) else 1

            # Nhịp choáng (Dizzy Stomp Window): hạ thấp gần mặt đất để người chơi nhảy dẫm đầu!
            if self.dizzy_timer > 0.0:
                self.dizzy_timer = max(0.0, self.dizzy_timer - dt)
                target_y = float(self.ground_y - self.height - 8)
                self.y += (target_y - self.y) * min(1.0, dt * 8.0)
                return []

            # Lướt đổi cánh Trái <-> Phải mượt mà trong Đấu Trường 2D
            dx = self.target_x - self.x
            if abs(dx) > 4.0:
                move_spd = 420.0 if self.enraged else 320.0
                step_x = max(-move_spd * dt, min(move_spd * dt, dx))
                self.x += step_x
            else:
                self._reposition_timer -= dt
                if self._reposition_timer <= 0.0:
                    self._reposition_timer = 4.6 if self.enraged else 6.0
                    self._arena_side *= -1
                    self.target_x = (
                        self.arena_right - self.width - 48.0
                        if self._arena_side > 0
                        else self.arena_left + 48.0
                    )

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
            spawned.extend(self._fire_pattern(pattern, game_speed, player_pos=player_pos))
            if self.arena_mode:
                self._attacks_since_dizzy += 1
                if self._attacks_since_dizzy >= (3 if self.enraged else 2):
                    self._attacks_since_dizzy = 0
                    self.dizzy_timer = 2.4 if not self.enraged else 2.0

        return spawned

    def _fire_pattern(
        self,
        pattern: str,
        game_speed: float,
        player_pos: tuple[float, float] | None = None,
    ) -> list[BossProjectile]:
        col = (255, 70, 95) if self.enraged else self.spec.accent_color
        spd = max(460.0, game_speed * 58.0) * (1.16 if self.enraged else 1.0)
        if self.arena_mode:
            spd = min(spd, 490.0 if not self.enraged else 560.0)
        d = self.facing if self.arena_mode else -1
        muzzle_x = (self.x + self.width + 8) if d > 0 else (self.x - 14)
        ws = self.arena_mode
        out: list[BossProjectile] = []

        if pattern == "low_wave":
            out.append(
                BossProjectile(
                    muzzle_x,
                    self.ground_y - 46,
                    vx=spd * d,
                    width=52,
                    height=44,
                    color=col,
                    kind="low_wave",
                    parriable=True,
                    world_space=ws,
                    ground_y=self.ground_y,
                )
            )
        elif pattern == "high_bolt":
            by = self.ground_y - 98
            if self.arena_mode and player_pos is not None:
                by = max(self.ground_y - 250.0, min(self.ground_y - 52.0, player_pos[1] - 12.0))
            out.append(
                BossProjectile(
                    muzzle_x,
                    by,
                    vx=spd * 1.02 * d,
                    width=54,
                    height=30,
                    color=col,
                    kind="high_bolt",
                    parriable=True,
                    world_space=ws,
                    ground_y=self.ground_y,
                )
            )
        elif pattern == "meteor_rain":
            count = 3 if self.enraged else 2
            ground_slide_vx = max(360.0, game_speed * 50.0) * d
            for i in range(count):
                if self.arena_mode:
                    span = max(320.0, (self.arena_right - self.arena_left) - 240.0)
                    tx = self.arena_left + 120.0 + (i + 0.5) * (span / count) + random.uniform(-30, 30)
                else:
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
                        world_space=ws,
                        ground_y=self.ground_y,
                    )
                )
        elif pattern == "laser_sweep":
            low_beam = (self._pattern_idx % 2 == 0)
            by = (self.ground_y - 38) if low_beam else (self.ground_y - 110)
            lx = self.arena_left if self.arena_mode else 0.0
            lw = int(self.arena_right - self.arena_left) if self.arena_mode else (gs.SCREEN_WIDTH - 140)
            out.append(
                BossProjectile(
                    lx,
                    by,
                    vx=0.0,
                    width=lw,
                    height=22,
                    color=col,
                    kind="laser_sweep",
                    parriable=False,
                    warn_timer=0.85,
                    world_space=ws,
                    ground_y=self.ground_y,
                )
            )
        else:  # swoop
            self.swoop_timer = 0.7
            out.append(
                BossProjectile(
                    muzzle_x,
                    self.ground_y - 96,
                    vx=spd * 1.10 * d,
                    width=56,
                    height=32,
                    color=col,
                    kind="high_bolt",
                    parriable=True,
                    world_space=ws,
                    ground_y=self.ground_y,
                )
            )
            if self.enraged:
                out.append(
                    BossProjectile(
                        muzzle_x - 90 * d,
                        self.ground_y - 44,
                        vx=spd * 0.98 * d,
                        width=48,
                        height=40,
                        color=col,
                        kind="low_wave",
                        parriable=True,
                        world_space=ws,
                        ground_y=self.ground_y,
                    )
                )
        return out

    def draw(self, screen: pygame.Surface, camera_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = camera_offset
        sx, sy = int(self.x - ox), int(self.y - oy)
        gy = int(self.ground_y - oy)
        shadow_r = pygame.Rect(sx + 24, gy - 12, self.width - 48, 14)
        pygame.draw.ellipse(screen, (20, 14, 30), shadow_r)

        if self.enraged and not self.defeated:
            bx, by, bw, bh = sx - 4, sy - 4, self.width + 8, self.height + 8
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

        frames = get_boss_sheet(self.boss_id, self.enraged, self.width, self.height, flip_x=(self.facing > 0))
        if frames:
            img = frames[self._anim_frame % len(frames)]
            if self.hit_flash > 0.0:
                flashed = img.copy()
                flashed.fill((120, 120, 120, 0), special_flags=pygame.BLEND_RGBA_ADD)
                screen.blit(flashed, (sx, sy))
            else:
                screen.blit(img, (sx, sy))
        else:
            pygame.draw.rect(screen, self.spec.accent_color, pygame.Rect(sx, sy, self.width, self.height), border_radius=16)

        # Báo hiệu trực quan khi Boss bị choáng & CÓ THỂ NHẢY DẪM ĐẦU (Stomp Vulnerable)!
        if self.is_stomp_vulnerable:
            cx = sx + self.width // 2
            arrow_y = sy - 20 + int(math.sin(self._bob_phase * 5.0) * 5)
            pts = [(cx, arrow_y + 14), (cx - 14, arrow_y - 4), (cx + 14, arrow_y - 4)]
            pygame.draw.polygon(screen, (255, 232, 68), pts)
            pygame.draw.polygon(screen, (24, 16, 28), pts, 2)
            # 3 ngôi sao xoay choáng váng trên đầu Boss
            for k in range(3):
                ang = self._bob_phase * 3.0 + k * (2.0 * math.pi / 3.0)
                stx = cx + int(math.cos(ang) * 34)
                sty = sy + 6 + int(math.sin(ang) * 8)
                pygame.draw.circle(screen, (255, 240, 110), (stx, sty), 5)
                pygame.draw.circle(screen, (24, 16, 28), (stx, sty), 5, 1)
