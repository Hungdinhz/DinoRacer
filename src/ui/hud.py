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
        _icon_cache[key] = pygame.transform.scale(sprite, size) if sprite is not None else None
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

    def trigger_biome_banner(
        self,
        map_name: str,
        accent_color: Tuple[int, int, int] = (255, 215, 70),
        raw_text: bool = False,
    ) -> None:
        self._biome_banner_text = map_name if raw_text else f"{t('entering_map')}: {map_name}"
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
        style_rank: str = "",
        style_bonus_pct: int = 0,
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
        if combo_mult > 1 or style_rank in ("C", "B", "A", "S"):
            rank_colors = {
                "D": (140, 152, 178),
                "C": (95, 220, 145),
                "B": (88, 198, 255),
                "A": (205, 115, 255),
                "S": (255, 198, 55),
            }
            col = rank_colors.get(style_rank, (220, 115, 20))
            badge_w = 212 if style_rank else 155
            combo_bg = get_overlay_surface(badge_w, 32, (24, 22, 46, 215))
            screen.blit(combo_bg, (16, y_cursor))
            pygame.draw.rect(screen, col, (16, y_cursor, badge_w, 32), 2, border_radius=8)
            if style_rank:
                txt = f"RANK {style_rank} (+{style_bonus_pct}%) | x{combo_mult}"
            else:
                txt = f"{t('combo')} x{combo_mult}"
            ct = self.font_tiny.render(txt, True, (255, 250, 235))
            screen.blit(ct, (26, y_cursor + 6))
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
        skill_max_energy: float = gs.SKILL_MAX_ENERGY,
        fever_max_gauge: float = gs.FEVER_MAX,
        dash_cd: float = 0.0,
        dash_max_cd: float = gs.PLAT_DASH_COOLDOWN,
    ) -> None:
        """Vẽ thanh Kỹ Năng Chủ Động (Q, điểm riêng theo hero), FEVER (/500 điểm) và huy hiệu Lướt Gió (Shift)."""
        bw, bh = 248, 20
        cx = self.width // 2
        sy = self.height - 38

        # Khay nền tối gọn sắc nét
        dock_w = bw * 2 + 186
        dock_h = 56
        dock_x = cx - dock_w // 2
        dock_y = sy - 28
        screen.blit(get_overlay_surface(dock_w, dock_h, (12, 16, 30, 218)), (dock_x, dock_y))
        pygame.draw.rect(screen, (78, 96, 138), (dock_x, dock_y, dock_w, dock_h), 1, border_radius=10)

        # 1. Thanh Kỹ Năng Chủ Động (bên trái)
        sx = dock_x + 16
        s_max = max(1.0, float(skill_max_energy))
        ready = skill_energy >= s_max and skill_active_ratio <= 0.0
        active = skill_active_ratio > 0.0
        ratio = skill_active_ratio if active else max(0.0, min(1.0, skill_energy / s_max))
        pygame.draw.rect(screen, (22, 28, 48), (sx, sy, bw, bh), border_radius=6)
        fill_w = max(0, int(bw * ratio))
        if fill_w > 0:
            col = (255, 226, 78) if ready else skill_color
            pygame.draw.rect(screen, col, (sx, sy, fill_w, bh), border_radius=6)
        border = (255, 235, 110) if (ready or active) else (120, 140, 185)
        pygame.draw.rect(screen, border, (sx, sy, bw, bh), 2 if (ready or active) else 1, border_radius=6)
        lbl_str = (
            f"[Q] {skill_name} — {t('skill_ready_tag')}"
            if ready
            else (f"{skill_name}!" if active else f"[Q] {skill_name} {int(skill_energy)}/{int(s_max)}")
        )
        st = self.font_tiny.render(lbl_str, True, (255, 240, 155) if ready else (240, 245, 255))
        if st.get_width() > bw + 14:
            st = get_cached_font("vn", 14, bold=True).render(lbl_str, True, (255, 240, 155) if ready else (240, 245, 255))
        screen.blit(st, st.get_rect(center=(sx + bw // 2, sy - 12)))

        # 2. Huy hiệu Lướt Gió (Dino Dash [Shift]) ở chính giữa
        dx = sx + bw + 14
        dw = 126
        d_ready = dash_cd <= 0.01
        d_ratio = 1.0 if d_ready else max(0.0, min(1.0, 1.0 - dash_cd / max(0.1, dash_max_cd)))
        pygame.draw.rect(screen, (20, 32, 48), (dx, sy, dw, bh), border_radius=6)
        if d_ratio > 0.0:
            dcol = (85, 242, 185) if d_ready else (72, 158, 178)
            pygame.draw.rect(screen, dcol, (dx, sy, max(4, int(dw * d_ratio)), bh), border_radius=6)
        pygame.draw.rect(screen, (125, 250, 205) if d_ready else (98, 122, 156), (dx, sy, dw, bh), 2 if d_ready else 1, border_radius=6)
        dlbl = "[Shift] LƯỚT!" if d_ready else f"Lướt {dash_cd:.1f}s"
        dt_surf = get_cached_font("vn", 14, bold=True).render(dlbl, True, (145, 255, 215) if d_ready else (195, 215, 238))
        screen.blit(dt_surf, dt_surf.get_rect(center=(dx + dw // 2, sy - 12)))

        # 3. Thanh FEVER Mode (bên phải, 0..500 điểm)
        fx = dx + dw + 14
        fy = sy
        f_max = max(1.0, float(fever_max_gauge))
        f_active = fever_active_ratio > 0.0
        f_ratio = fever_active_ratio if f_active else max(0.0, min(1.0, fever_gauge / f_max))
        pygame.draw.rect(screen, (22, 28, 48), (fx, fy, bw, bh), border_radius=6)
        ffill = max(0, int(bw * f_ratio))
        if ffill > 0:
            fcol = (255, 95, 195) if f_active else (255, 175, 45)
            pygame.draw.rect(screen, fcol, (fx, fy, ffill, bh), border_radius=6)
        pygame.draw.rect(screen, (255, 215, 85) if f_active else (120, 140, 185), (fx, fy, bw, bh), 2 if f_active else 1, border_radius=6)
        flbl = t("fever_active_tag") if f_active else f"FEVER {int(fever_gauge)}/{int(f_max)}"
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
        bar_color: Tuple[int, int, int] = (80, 225, 145),
    ) -> None:
        """HUD riêng cho Chế Độ Cốt Truyện: khay Tim HP rõ nét, thanh tiến độ điểm / thanh máu Boss có nền tương phản cao."""
        # Khay Tim HP ngay dưới bảng điểm (trái — chừa khoảng thoáng cho huy hiệu Style Rank + Map)
        hx = 18
        hy = 172
        hp_w = max(108, max_hp * 28 + 18)
        pygame.draw.rect(screen, (16, 20, 38), (hx, hy, hp_w, 34), border_radius=8)
        pygame.draw.rect(screen, (235, 82, 108), (hx, hy, hp_w, 34), 2, border_radius=8)
        heart_icon = _get_small_icon("heart", (22, 22))
        for i in range(max_hp):
            px = hx + 10 + i * 28
            py = hy + 6
            if i < hp:
                if heart_icon is not None:
                    screen.blit(heart_icon, (px, py))
                else:
                    pygame.draw.rect(screen, (240, 58, 86), (px + 2, py + 2, 18, 18), border_radius=4)
            else:
                pygame.draw.rect(screen, (48, 42, 66), (px + 3, py + 3, 16, 16), border_radius=4)
                pygame.draw.rect(screen, (108, 96, 134), (px + 3, py + 3, 16, 16), 1, border_radius=4)

        # Thanh Boss HP hoặc Thanh Tiến Độ Mục Tiêu Màn Chơi ở giữa trên cùng (khay nền tối bo góc sắc nét)
        cx = self.width // 2
        if boss_name is not None:
            bw, bh = 468, 22
            bx, by = cx - bw // 2, 46
            panel = pygame.Rect(bx - 16, 12, bw + 32, 64)
            pygame.draw.rect(screen, (16, 18, 36), panel, border_radius=10)
            pygame.draw.rect(screen, (255, 82, 96) if boss_enraged else (255, 198, 72), panel, 2, border_radius=10)
            ratio = max(0.0, min(1.0, boss_hp / max(1, boss_max_hp)))
            pygame.draw.rect(screen, (28, 22, 44), (bx, by, bw, bh), border_radius=7)
            fill = max(0, int(bw * ratio))
            col = (248, 56, 78) if boss_enraged else (238, 128, 44)
            if fill > 0:
                pygame.draw.rect(screen, col, (bx, by, fill, bh), border_radius=7)
            pygame.draw.rect(screen, (255, 220, 100), (bx, by, bw, bh), 2, border_radius=7)
            tag = f"{boss_name}  ({boss_hp}/{boss_max_hp})" + (f"  [{t('boss_enraged')}]" if boss_enraged else "")
            nt_col = (255, 225, 115) if not boss_enraged else (255, 120, 120)
            nt = self.font_small.render(tag, True, nt_col)
            if nt.get_width() > panel.width - 20:
                nt = self.font_tiny.render(tag, True, nt_col)
            screen.blit(nt, nt.get_rect(center=(cx, 28)))
        else:
            bw, bh = 380, 16
            bx, by = cx - bw // 2, 44
            panel = pygame.Rect(bx - 16, 12, bw + 32, 56)
            pygame.draw.rect(screen, (16, 20, 38), panel, border_radius=10)
            pygame.draw.rect(screen, bar_color, panel, 2, border_radius=10)
            ratio = max(0.0, min(1.0, progress_ratio))
            pygame.draw.rect(screen, (24, 32, 56), (bx, by, bw, bh), border_radius=7)
            fill = max(4, int(bw * ratio))
            pygame.draw.rect(screen, bar_color, (bx, by, fill, bh), border_radius=7)
            pygame.draw.rect(screen, (220, 235, 255), (bx, by, bw, bh), 1, border_radius=7)
            lt = self.font_tiny.render(f"{stage_label}  ({int(ratio * 100)}%)", True, (245, 248, 255))
            screen.blit(lt, lt.get_rect(center=(cx, 27)))

    def draw_platformer_hud(
        self,
        screen: pygame.Surface,
        hp: int = 3,
        max_hp: int = 3,
        star_coins: Optional[list[bool]] = None,
        show_hearts: bool = False,
        show_star_coins: bool = True,
        stomp_combo: int = 0,
        checkpoint_reached: bool = False,
        is_autoscroll: bool = False,
    ) -> None:
        """HUD bổ sung riêng cho Mario Platformer: 3 Star Coins, Tim Solo, Chuỗi Stomp & Checkpoint."""
        # 1. Cụm 3 Đồng Xu Ngôi Sao góc phải trên (cạnh nút Pause)
        if show_star_coins and star_coins is not None:
            box_w, box_h = 116, 40
            bx = self.width - 66 - box_w - 14
            by = 20
            pygame.draw.rect(screen, (16, 20, 38), (bx, by, box_w, box_h), border_radius=10)
            pygame.draw.rect(screen, (245, 200, 72), (bx, by, box_w, box_h), 2, border_radius=10)
            for idx in range(3):
                collected = idx < len(star_coins) and star_coins[idx]
                cx = bx + 24 + idx * 34
                cy = by + box_h // 2
                if collected:
                    pygame.draw.circle(screen, (255, 210, 48), (cx, cy), 13)
                    pygame.draw.circle(screen, (255, 248, 175), (cx, cy), 8)
                    pygame.draw.circle(screen, (48, 28, 10), (cx, cy), 13, 2)
                else:
                    pygame.draw.circle(screen, (42, 46, 72), (cx, cy), 12)
                    pygame.draw.circle(screen, (112, 120, 158), (cx, cy), 12, 2)

        # 2. Khay Tim HP cho chế độ Solo Mario Platformer
        if show_hearts:
            hx, hy = 18, 166
            hp_w = max(108, max_hp * 28 + 18)
            pygame.draw.rect(screen, (16, 20, 38), (hx, hy, hp_w, 34), border_radius=8)
            pygame.draw.rect(screen, (235, 82, 108), (hx, hy, hp_w, 34), 2, border_radius=8)
            heart_icon = _get_small_icon("heart", (22, 22))
            for i in range(max_hp):
                px = hx + 10 + i * 28
                py = hy + 6
                if i < hp:
                    if heart_icon is not None:
                        screen.blit(heart_icon, (px, py))
                    else:
                        pygame.draw.rect(screen, (240, 58, 86), (px + 2, py + 2, 18, 18), border_radius=4)
                else:
                    pygame.draw.rect(screen, (48, 42, 66), (px + 3, py + 3, 16, 16), border_radius=4)

        # 3. Huy hiệu Chuỗi Dẫm (Stomp Chain) hoặc Rượt Đuổi Auto-Scroll
        badge_y = 204
        if stomp_combo >= 2:
            pill = pygame.Rect(18, badge_y, 172, 30)
            pygame.draw.rect(screen, (215, 118, 22), pill, border_radius=8)
            pygame.draw.rect(screen, (255, 235, 115), pill, 2, border_radius=8)
            txt = self.font_tiny.render(f"{t('hud_stomp_chain')} x{stomp_combo}!", True, (255, 255, 255))
            screen.blit(txt, txt.get_rect(center=pill.center))
            badge_y += 36
        if checkpoint_reached:
            pill = pygame.Rect(18, badge_y, 146, 26)
            pygame.draw.rect(screen, (22, 56, 46), pill, border_radius=7)
            pygame.draw.rect(screen, (82, 240, 155), pill, 2, border_radius=7)
            txt = self.font_tiny.render("CHECKPOINT", True, (135, 255, 185))
            screen.blit(txt, txt.get_rect(center=pill.center))
            badge_y += 32
        if is_autoscroll:
            pill = pygame.Rect(18, badge_y, 146, 26)
            pygame.draw.rect(screen, (86, 28, 36), pill, border_radius=7)
            pygame.draw.rect(screen, (255, 112, 95), pill, 2, border_radius=7)
            txt = self.font_tiny.render(t("hud_autoscroll"), True, (255, 225, 130))
            screen.blit(txt, txt.get_rect(center=pill.center))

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
