"""
HUD Renderer - Hiển thị thông số trực tiếp trong trận:
- Bảng Điểm / Kỷ lục / Xu / Combo / Thông tin Map & Thời gian
- Thanh tiến độ 6 buff + Huy hiệu Kiếm (tự động xuống dòng, không đè nút Pause)
- Nút Pause, Viền Slow-Mo, Banner Cột mốc / Chuyển Map và hàng đợi Achievement Toast
"""
from __future__ import annotations

from typing import Any, Optional, Tuple

import pygame

import config.settings as gs
from src.core.i18n import t
from src.core.resources import get_item_sprite, play_sound
from src.core.utils import get_cached_font, get_hud_bg_surface, get_overlay_surface

_icon_cache: dict = {}


def clear_hud_cache() -> None:
    _icon_cache.clear()


def _get_small_icon(item_key: str, size: Tuple[int, int]) -> Optional[pygame.Surface]:
    key = (item_key, size)
    if key not in _icon_cache:
        sprite = get_item_sprite(item_key)
        _icon_cache[key] = pygame.transform.smoothscale(sprite, size) if sprite is not None else None
    return _icon_cache[key]


class HUDRenderer:
    """Render cụm điểm, thanh buff, nút tạm dừng, banner cột mốc và thông báo thành tựu."""

    def __init__(self, width: int = gs.SCREEN_WIDTH, height: int = gs.SCREEN_HEIGHT) -> None:
        self.width = width
        self.height = height
        self.font = get_cached_font("vn", 22, bold=True)
        self.font_medium = get_cached_font("vn", 30, bold=True)
        self.font_small = get_cached_font("vn", 20, bold=True)
        self.font_tiny = get_cached_font("vn", 16)

        self.pause_btn_rect = pygame.Rect(self.width - 66, 16, 48, 48)

        self._toast_queue: list[dict[str, Any]] = []
        self._current_toast: Optional[dict[str, Any]] = None
        self._toast_timer: float = 0.0

        self._milestone_text: Optional[str] = None
        self._milestone_timer: float = 0.0
        self._biome_banner_text: Optional[str] = None
        self._biome_banner_color: Tuple[int, int, int] = (255, 215, 70)
        self._biome_banner_timer: float = 0.0

    def reset_banners(self) -> None:
        self._milestone_text = None
        self._milestone_timer = 0.0
        self._biome_banner_text = None
        self._biome_banner_timer = 0.0

    def update(self, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        if self._milestone_timer > 0.0:
            self._milestone_timer = max(0.0, self._milestone_timer - dt)
            if self._milestone_timer <= 0.0:
                self._milestone_text = None

        if self._biome_banner_timer > 0.0:
            self._biome_banner_timer = max(0.0, self._biome_banner_timer - dt)
            if self._biome_banner_timer <= 0.0:
                self._biome_banner_text = None

        if self._current_toast is not None:
            self._toast_timer -= dt
            if self._toast_timer <= 0.0:
                self._current_toast = None

        if self._current_toast is None and self._toast_queue:
            self._current_toast = self._toast_queue.pop(0)
            self._toast_timer = gs.ACHIEVEMENT_POPUP_DURATION

    def queue_achievements(self, unlocked_list: list[dict[str, Any]]) -> None:
        if not unlocked_list:
            return
        self._toast_queue.extend(unlocked_list)
        play_sound("achievement", volume=0.85)

    def trigger_milestone(self, score_value: int) -> None:
        self._milestone_text = f"{t('milestone')} {score_value}!"
        self._milestone_timer = gs.MILESTONE_BANNER_DURATION

    def trigger_biome_banner(self, map_name: str, accent_color: Tuple[int, int, int] = (255, 215, 70)) -> None:
        self._biome_banner_text = f"{t('entering_map')}: {map_name}"
        self._biome_banner_color = accent_color
        self._biome_banner_timer = 2.4

    def draw_score(
        self,
        screen: pygame.Surface,
        score: int,
        highscore: int,
        coins_run: int = 0,
        combo_mult: int = 1,
        extra_line: Optional[str] = None,
    ) -> None:
        panel = get_hud_bg_surface()
        screen.blit(panel, (16, 14))

        score_txt = self.font.render(f"{t('score')}: {int(score):05d}", True, (255, 255, 255))
        best_txt = self.font_tiny.render(
            f"{t('best')}: {int(max(highscore, score)):05d}   |   {t('coins_label')}: +{coins_run}",
            True,
            (255, 220, 110),
        )
        screen.blit(score_txt, (28, 22))
        screen.blit(best_txt, (28, 52))

        y_cursor = 92
        if combo_mult > 1:
            combo_bg = get_overlay_surface(155, 32, (220, 115, 20, 210))
            screen.blit(combo_bg, (16, y_cursor))
            pygame.draw.rect(screen, (255, 230, 110), (16, y_cursor, 155, 32), 2, border_radius=8)
            ct = self.font_small.render(f"{t('combo')} x{combo_mult}", True, (255, 255, 255))
            screen.blit(ct, (26, y_cursor + 3))
            y_cursor += 38

        if extra_line:
            extra_bg = get_overlay_surface(230, 32, (20, 28, 52, 185))
            screen.blit(extra_bg, (16, y_cursor))
            et = self.font_small.render(extra_line, True, (255, 235, 160))
            screen.blit(et, (26, y_cursor + 4))

    def draw_pause_button(self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None) -> None:
        r = self.pause_btn_rect
        hovered = mouse_pos is not None and r.collidepoint(mouse_pos)
        bg = get_overlay_surface(r.width, r.height, (25, 35, 60, 205 if hovered else 155))
        screen.blit(bg, r.topleft)
        border_col = (255, 215, 70) if hovered else (220, 230, 255)
        pygame.draw.rect(screen, border_col, r, 2, border_radius=10)
        pygame.draw.rect(screen, (255, 255, 255), (r.x + 15, r.y + 13, 6, 22), border_radius=2)
        pygame.draw.rect(screen, (255, 255, 255), (r.x + 27, r.y + 13, 6, 22), border_radius=2)

    def is_pause_button_clicked(self, pos: Tuple[int, int]) -> bool:
        return self.pause_btn_rect.collidepoint(pos)

    def draw_buffs(
        self,
        screen: pygame.Surface,
        shield_timer: float = 0.0,
        speed_timer: float = 0.0,
        x2_timer: float = 0.0,
        sword_charges: int = 0,
        magnet_timer: float = 0.0,
        slowmo_timer: float = 0.0,
        double_jump_timer: float = 0.0,
        origin_x: int = 290,
        origin_y: int = 18,
    ) -> None:
        x = origin_x
        y = origin_y
        bar_w, bar_h = 104, 20
        slot_w = bar_w + 76
        max_x = self.width - 90

        buffs = [
            ("shield", shield_timer, gs.SHIELD_BUFF_DURATION, (60, 205, 255)),
            ("speed", speed_timer, gs.SPEED_BUFF_DURATION, (255, 120, 50)),
            ("x2", x2_timer, gs.X2_BUFF_DURATION, (185, 95, 255)),
            ("magnet", magnet_timer, gs.MAGNET_BUFF_DURATION, (255, 195, 55)),
            ("slowmo", slowmo_timer, gs.SLOWMO_BUFF_DURATION, (95, 220, 255)),
            ("double_jump", double_jump_timer, gs.DOUBLE_JUMP_BUFF_DURATION, (115, 245, 205)),
        ]
        for key, remaining, max_dur, color in buffs:
            if remaining <= 0.0:
                continue
            if x + slot_w > max_x:
                x = origin_x
                y += 30
            ratio = max(0.0, min(1.0, remaining / max(0.1, max_dur)))
            icon = _get_small_icon(key, (22, 22))
            if icon is not None:
                screen.blit(icon, (x, y - 1))
            bx = x + 26
            pygame.draw.rect(screen, (25, 28, 42), (bx, y + 2, bar_w, bar_h - 4), border_radius=6)
            fill_w = max(4, int(bar_w * ratio))
            pygame.draw.rect(screen, color, (bx, y + 2, fill_w, bar_h - 4), border_radius=6)
            pygame.draw.rect(screen, (240, 240, 255), (bx, y + 2, bar_w, bar_h - 4), 1, border_radius=6)
            sec_txt = self.font_tiny.render(f"{remaining:.1f}s", True, (255, 255, 255))
            screen.blit(sec_txt, (bx + bar_w + 5, y))
            x += slot_w

        if sword_charges > 0:
            if x + 150 > max_x:
                x = origin_x
                y += 30
            icon = _get_small_icon("sword", (24, 24))
            badge_bg = get_overlay_surface(146, 28, (25, 32, 54, 195))
            screen.blit(badge_bg, (x, y - 4))
            pygame.draw.rect(screen, (255, 215, 80), (x, y - 4, 146, 28), 2, border_radius=8)
            if icon is not None:
                screen.blit(icon, (x + 6, y - 2))
            st = self.font_tiny.render(f"{t('sword_ready')} x{sword_charges}", True, (255, 235, 130))
            screen.blit(st, (x + 34, y + 1))

    def draw_slowmo_overlay(self, screen: pygame.Surface) -> None:
        """Viền sáng xanh thời gian nhẹ khi kích hoạt Đồng Hồ Làm Chậm."""
        pygame.draw.rect(screen, (85, 225, 255), (0, 0, self.width, self.height), 6)

    def draw_skill_and_fever_bars(
        self,
        screen: pygame.Surface,
        skill_energy: float,
        skill_active_ratio: float,
        skill_name: str,
        skill_color: Tuple[int, int, int],
        fever_gauge: float,
        fever_active_ratio: float,
    ) -> None:
        """Vẽ thanh Kỹ Năng Chủ Động (Q) & thanh FEVER gọn đẹp ở mép dưới giữa màn hình."""
        bw, bh = 230, 22
        cx = self.width // 2

        # 1. Thanh Kỹ Năng Chủ Động (bên trái tâm)
        sx = cx - bw - 18
        sy = self.height - 46
        ready = skill_energy >= gs.SKILL_MAX_ENERGY and skill_active_ratio <= 0.0
        active = skill_active_ratio > 0.0
        ratio = skill_active_ratio if active else max(0.0, min(1.0, skill_energy / gs.SKILL_MAX_ENERGY))
        pygame.draw.rect(screen, (18, 22, 42), (sx, sy, bw, bh), border_radius=8)
        fill_w = max(0, int(bw * ratio))
        if fill_w > 0:
            col = (255, 235, 90) if ready else skill_color
            pygame.draw.rect(screen, col, (sx, sy, fill_w, bh), border_radius=8)
        border = (255, 240, 120) if (ready or active) else (130, 148, 195)
        pygame.draw.rect(screen, border, (sx, sy, bw, bh), 3 if (ready or active) else 1, border_radius=8)
        lbl_str = (
            f"[Q] {skill_name} — {t('skill_ready_tag')}"
            if ready
            else (f"{skill_name}!" if active else f"[Q] {skill_name} {int(ratio * 100)}%")
        )
        st = self.font_tiny.render(lbl_str, True, (255, 255, 255))
        screen.blit(st, st.get_rect(center=(sx + bw // 2, sy - 12)))

        # 2. Thanh FEVER Mode (bên phải tâm)
        fx = cx + 18
        fy = sy
        f_active = fever_active_ratio > 0.0
        f_ratio = fever_active_ratio if f_active else max(0.0, min(1.0, fever_gauge / gs.FEVER_MAX))
        pygame.draw.rect(screen, (18, 22, 42), (fx, fy, bw, bh), border_radius=8)
        ffill = max(0, int(bw * f_ratio))
        if ffill > 0:
            fcol = (255, 95, 195) if f_active else (255, 175, 45)
            pygame.draw.rect(screen, fcol, (fx, fy, ffill, bh), border_radius=8)
        pygame.draw.rect(screen, (255, 215, 85) if f_active else (130, 148, 195), (fx, fy, bw, bh), 2, border_radius=8)
        flbl = t("fever_active_tag") if f_active else f"FEVER {int(f_ratio * 100)}%"
        ft = self.font_tiny.render(flbl, True, (255, 230, 110) if f_active else (240, 242, 255))
        screen.blit(ft, ft.get_rect(center=(fx + bw // 2, fy - 12)))

    def draw_story_hud(
        self,
        screen: pygame.Surface,
        hp: int,
        max_hp: int,
        stage_label: str,
        progress_ratio: float,
        boss_name: Optional[str] = None,
        boss_hp: int = 0,
        boss_max_hp: int = 1,
        boss_enraged: bool = False,
    ) -> None:
        """HUD riêng cho Chế Độ Cốt Truyện: Tim HP, thanh tiến độ màn & thanh máu Boss."""
        # Tim HP ngay dưới bảng điểm (trái)
        hx = 20
        hy = 166
        heart_icon = _get_small_icon("heart", (24, 24))
        for i in range(max_hp):
            px = hx + i * 28
            if i < hp:
                if heart_icon is not None:
                    screen.blit(heart_icon, (px, hy))
                else:
                    pygame.draw.circle(screen, (240, 58, 86), (px + 12, hy + 12), 10)
            else:
                pygame.draw.circle(screen, (55, 48, 72), (px + 12, hy + 12), 9)
                pygame.draw.circle(screen, (110, 95, 130), (px + 12, hy + 12), 9, 2)

        # Thanh Boss HP hoặc Thanh Tiến Độ Màn Chơi ở giữa trên cùng
        cx = self.width // 2
        if boss_name is not None:
            bw, bh = 460, 24
            bx, by = cx - bw // 2, 46
            ratio = max(0.0, min(1.0, boss_hp / max(1, boss_max_hp)))
            pygame.draw.rect(screen, (22, 16, 36), (bx, by, bw, bh), border_radius=10)
            fill = max(0, int(bw * ratio))
            col = (255, 55, 80) if boss_enraged else (235, 125, 45)
            if fill > 0:
                pygame.draw.rect(screen, col, (bx, by, fill, bh), border_radius=10)
            pygame.draw.rect(screen, (255, 215, 85), (bx, by, bw, bh), 2, border_radius=10)
            tag = f"{boss_name}  ({boss_hp}/{boss_max_hp})" + (f"  [{t('boss_enraged')}]" if boss_enraged else "")
            nt = self.font_small.render(tag, True, (255, 225, 115) if not boss_enraged else (255, 120, 120))
            screen.blit(nt, nt.get_rect(center=(cx, by - 16)))
        else:
            bw, bh = 380, 18
            bx, by = cx - bw // 2, 46
            ratio = max(0.0, min(1.0, progress_ratio))
            pygame.draw.rect(screen, (20, 28, 52), (bx, by, bw, bh), border_radius=9)
            fill = max(4, int(bw * ratio))
            pygame.draw.rect(screen, (85, 225, 145), (bx, by, fill, bh), border_radius=9)
            pygame.draw.rect(screen, (220, 235, 255), (bx, by, bw, bh), 2, border_radius=9)
            lt = self.font_tiny.render(f"{stage_label}  —  {int(ratio * 100)}%", True, (245, 248, 255))
            screen.blit(lt, lt.get_rect(center=(cx, by - 14)))

    def draw_milestone_and_toasts(self, screen: pygame.Surface) -> None:
        if self._biome_banner_text:
            txt = self.font_medium.render(self._biome_banner_text, True, self._biome_banner_color)
            bg = get_overlay_surface(txt.get_width() + 52, 50, (16, 20, 40, 220))
            bx = self.width // 2 - bg.get_width() // 2
            by = 142
            screen.blit(bg, (bx, by))
            pygame.draw.rect(screen, self._biome_banner_color, (bx, by, bg.get_width(), 50), 2, border_radius=12)
            screen.blit(txt, (self.width // 2 - txt.get_width() // 2, by + 8))

        if self._milestone_text:
            txt = self.font_medium.render(self._milestone_text, True, (255, 230, 80))
            bg = get_overlay_surface(txt.get_width() + 44, 48, (20, 22, 42, 200))
            bx = self.width // 2 - bg.get_width() // 2
            by = 86
            screen.blit(bg, (bx, by))
            pygame.draw.rect(screen, (255, 215, 70), (bx, by, bg.get_width(), 48), 2, border_radius=12)
            screen.blit(txt, (self.width // 2 - txt.get_width() // 2, by + 7))

        if self._current_toast is not None:
            w, h = 410, 74
            x = self.width // 2 - w // 2
            y = 18
            screen.blit(get_overlay_surface(w, h, (18, 28, 48, 235)), (x, y))
            col = self._current_toast.get("color", (255, 215, 70))
            pygame.draw.rect(screen, col, (x, y, w, h), 3, border_radius=12)
            pygame.draw.circle(screen, col, (x + 38, y + h // 2), 24)
            badge = self.font_tiny.render(str(self._current_toast.get("badge", "*")), True, (18, 20, 32))
            screen.blit(badge, badge.get_rect(center=(x + 38, y + h // 2)))
            header = self.font_tiny.render(t("ach_banner"), True, col)
            name = self.font_small.render(str(self._current_toast.get("name", "")), True, (255, 255, 255))
            screen.blit(header, (x + 74, y + 10))
            screen.blit(name, (x + 74, y + 34))
