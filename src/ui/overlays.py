"""
Overlay Renderer - Các màn hình phủ (Modal) trong trận:
- Đếm ngược 3 - 2 - 1 - CHẠY!
- Hướng dẫn nhanh cho lần chơi đầu tiên
- Pause Menu có Quick Settings tức thì (Nhạc nền, SFX, Cảm ứng, Fullscreen)
- Bảng Kết thúc (Game Over / Victory / Time's Up) kèm thống kê
"""
from __future__ import annotations

from typing import Optional, Tuple
import math

import pygame

import config.settings as gs
from src.core.display import get_display_manager
from src.core.i18n import t
from src.core.paths import is_web
from src.core.resources import play_sound, update_music_volume
from src.core.storage import get_settings
from src.core.utils import GO_DANGER, GO_RED, get_cached_font, get_overlay_surface


def format_nameplate_text(name: str, max_len: int = 14) -> str:
    """Truncate display name cleanly at 14 chars with ellipsis '…'."""
    s = (name or "Player").strip()
    if len(s) > max_len:
        return s[:max_len] + "…"
    return s


def draw_nameplate(
    screen: pygame.Surface,
    cx: int,
    head_top_y: int,
    name: str,
    is_local: bool = False,
    is_bot: bool = False,
) -> pygame.Rect:
    """Vẽ tên người chơi/bot sắc nét có viền tối trên đầu nhân vật, tự canh giữa theo scale.
    Nhân vật của mình có mũi tên vàng '▼' phía trên; Bot có nhãn nhỏ '[BOT]'.
    """
    font = get_cached_font("vn", 14, bold=True)
    short = format_nameplate_text(name, 14)
    label = f"[BOT] {short}" if is_bot else short
    fg = (255, 240, 145) if is_local else ((155, 232, 255) if is_bot else (240, 244, 255))
    outline_col = (14, 16, 26)

    txt = font.render(label, True, fg)
    out = font.render(label, True, outline_col)
    tx = int(round(cx - txt.get_width() * 0.5))
    ty = int(round(head_top_y - txt.get_height() - 10))

    # Pill background rất nhẹ tăng độ tương phản trên mọi biome
    pad_x, pad_y = 5, 2
    bg_rect = pygame.Rect(tx - pad_x, ty - pad_y, txt.get_width() + pad_x * 2, txt.get_height() + pad_y * 2)
    pill = get_overlay_surface(bg_rect.w, bg_rect.h, (12, 16, 28, 155 if is_local else 115))
    screen.blit(pill, bg_rect.topleft)

    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        screen.blit(out, (tx + dx, ty + dy))
    screen.blit(txt, (tx, ty))

    if is_local:
        # Mũi tên tam giác vàng nhận diện người chơi cục bộ (không dùng Unicode emoji!)
        ax = int(round(cx))
        ay = bg_rect.top - 4
        pygame.draw.polygon(screen, (255, 220, 65), [(ax - 6, ay - 8), (ax + 6, ay - 8), (ax, ay)])
        pygame.draw.polygon(screen, outline_col, [(ax - 6, ay - 8), (ax + 6, ay - 8), (ax, ay)], 1)

    return bg_rect


class OverlayRenderer:
    """Quản lý hiển thị & bắt click cho Countdown, Tutorial, Pause và Game Over."""

    def __init__(self, width: int = gs.SCREEN_WIDTH, height: int = gs.SCREEN_HEIGHT) -> None:
        self.width = width
        self.height = height

        self.font = get_cached_font("vn", 22, bold=True)
        self.font_medium = get_cached_font("vn", 30, bold=True)
        self.font_small = get_cached_font("vn", 20, bold=True)
        self.font_tiny = get_cached_font("vn", 16)

        cx = self.width // 2
        cy = self.height // 2
        self.pause_card = pygame.Rect(cx - 280, cy - 260, 560, 520)
        self.pause_setting_rects = {
            "music_toggle": pygame.Rect(cx + 15, cy - 146, 86, 32),
            "music_minus": pygame.Rect(cx + 112, cy - 146, 34, 32),
            "music_plus": pygame.Rect(cx + 216, cy - 146, 34, 32),
            "sfx_toggle": pygame.Rect(cx + 15, cy - 100, 86, 32),
            "sfx_minus": pygame.Rect(cx + 112, cy - 100, 34, 32),
            "sfx_plus": pygame.Rect(cx + 216, cy - 100, 34, 32),
            "touch_cycle": pygame.Rect(cx + 15, cy - 54, 235, 32),
            "fullscreen_toggle": pygame.Rect(cx + 15, cy - 8, 235, 32),
        }
        self.pause_buttons = {
            "resume": pygame.Rect(cx - 170, cy + 52, 340, 50),
            "restart": pygame.Rect(cx - 170, cy + 114, 340, 50),
            "menu": pygame.Rect(cx - 170, cy + 176, 340, 50),
        }
        self.gameover_buttons = {
            "restart": pygame.Rect(cx - 210, cy + 125, 195, 54),
            "menu": pygame.Rect(cx + 15, cy + 125, 195, 54),
        }
        self.story_victory_buttons: dict[str, pygame.Rect] = {}
        self.story_defeat_buttons: dict[str, pygame.Rect] = {}
        self.dialogue_skip_rect = pygame.Rect(0, 0, 0, 0)
        self.tutorial_btn_rect = pygame.Rect(cx - 130, cy + 145, 260, 54)

    def draw_countdown(self, screen: pygame.Surface, remaining: float) -> None:
        screen.blit(get_overlay_surface(self.width, self.height, (10, 12, 24, 115)), (0, 0))
        if remaining > 1.6:
            label, col = "3", (255, 110, 90)
        elif remaining > 0.9:
            label, col = "2", (255, 200, 70)
        elif remaining > 0.25:
            label, col = "1", (100, 225, 120)
        else:
            label, col = t("go"), (80, 230, 255)
        big = get_cached_font("vn", 92, bold=True)
        shadow = big.render(label, True, (10, 10, 20))
        txt = big.render(label, True, col)
        cx, cy = self.width // 2, self.height // 2
        screen.blit(shadow, shadow.get_rect(center=(cx + 4, cy + 4)))
        screen.blit(txt, txt.get_rect(center=(cx, cy)))

    def draw_tutorial_overlay(
        self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None
    ) -> None:
        screen.blit(get_overlay_surface(self.width, self.height, (10, 14, 28, 205)), (0, 0))
        card = pygame.Rect(self.width // 2 - 390, self.height // 2 - 210, 780, 430)
        pygame.draw.rect(screen, (26, 32, 54), card, border_radius=18)
        pygame.draw.rect(screen, (255, 215, 70), card, 3, border_radius=18)

        title = self.font_medium.render(t("tutorial_title"), True, (255, 215, 70))
        screen.blit(title, title.get_rect(center=(card.centerx, card.y + 46)))

        lines = [
            t("info_controls"),
            t("info_platformer_tips"),
            t("info_pvp"),
            "",
            t("item_coin_desc"),
            t("item_shield_desc"),
            t("item_sword_desc"),
            t("item_double_jump_desc"),
        ]
        y = card.y + 92
        for line in lines:
            if not line:
                y += 10
                continue
            surf = self.font_tiny.render(line, True, (235, 240, 255))
            screen.blit(surf, (card.x + 36, y))
            y += 30

        btn = self.tutorial_btn_rect
        hov = mouse_pos is not None and btn.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (60, 195, 110) if hov else (40, 155, 90), btn, border_radius=12)
        pygame.draw.rect(screen, (255, 255, 255), btn, 2, border_radius=12)
        bt = self.font.render(t("tutorial_btn"), True, (255, 255, 255))
        screen.blit(bt, bt.get_rect(center=btn.center))

    def draw_pause_menu(
        self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None
    ) -> None:
        s = get_settings()
        dm = get_display_manager()

        screen.blit(get_overlay_surface(self.width, self.height, (10, 12, 24, 190)), (0, 0))
        card = self.pause_card
        pygame.draw.rect(screen, (24, 30, 52), card, border_radius=18)
        pygame.draw.rect(screen, (255, 215, 70), card, 3, border_radius=18)

        title = self.font_medium.render(t("paused"), True, (255, 220, 90))
        screen.blit(title, title.get_rect(center=(card.centerx, card.y + 38)))

        qs_box = pygame.Rect(card.x + 26, card.y + 68, card.width - 52, 218)
        pygame.draw.rect(screen, (32, 40, 68), qs_box, border_radius=12)
        pygame.draw.rect(screen, (90, 108, 155), qs_box, 1, border_radius=12)
        qs_lbl = self.font_tiny.render(t("quick_settings"), True, (175, 195, 235))
        screen.blit(qs_lbl, (qs_box.x + 14, qs_box.y + 8))

        def _draw_mini_btn(rect: pygame.Rect, text: str, active: bool = False, color=(55, 70, 110)) -> None:
            hov = mouse_pos is not None and rect.collidepoint(mouse_pos)
            base = (45, 155, 95) if active else color
            fill = tuple(min(255, c + 28) for c in base) if hov else base
            pygame.draw.rect(screen, fill, rect, border_radius=7)
            pygame.draw.rect(
                screen, (235, 240, 255) if hov else (130, 145, 185), rect, 1, border_radius=7
            )
            ts = self.font_tiny.render(text, True, (255, 255, 255))
            screen.blit(ts, ts.get_rect(center=rect.center))

        r_mt = self.pause_setting_rects["music_toggle"]
        r_mm = self.pause_setting_rects["music_minus"]
        r_mp = self.pause_setting_rects["music_plus"]
        screen.blit(self.font_small.render(t("set_music"), True, (235, 240, 255)), (qs_box.x + 16, r_mt.y + 4))
        _draw_mini_btn(r_mt, t("on") if s.music_enabled else t("off"), active=s.music_enabled, color=(135, 55, 65))
        _draw_mini_btn(r_mm, "-")
        vol_m = self.font_tiny.render(f"{int(round(s.music_volume * 100))}%", True, (255, 225, 110))
        screen.blit(vol_m, vol_m.get_rect(center=((r_mm.right + r_mp.left) // 2, r_mt.centery)))
        _draw_mini_btn(r_mp, "+")

        r_st = self.pause_setting_rects["sfx_toggle"]
        r_sm = self.pause_setting_rects["sfx_minus"]
        r_sp = self.pause_setting_rects["sfx_plus"]
        screen.blit(self.font_small.render(t("set_sfx"), True, (235, 240, 255)), (qs_box.x + 16, r_st.y + 4))
        _draw_mini_btn(r_st, t("on") if s.sound_enabled else t("off"), active=s.sound_enabled, color=(135, 55, 65))
        _draw_mini_btn(r_sm, "-")
        vol_s = self.font_tiny.render(f"{int(round(s.sfx_volume * 100))}%", True, (255, 225, 110))
        screen.blit(vol_s, vol_s.get_rect(center=((r_sm.right + r_sp.left) // 2, r_st.centery)))
        _draw_mini_btn(r_sp, "+")

        r_tc = self.pause_setting_rects["touch_cycle"]
        screen.blit(self.font_small.render(t("set_touch"), True, (235, 240, 255)), (qs_box.x + 16, r_tc.y + 4))
        _draw_mini_btn(r_tc, t(s.touch_controls), active=(s.touch_controls == "on"))

        if not is_web():
            r_fs = self.pause_setting_rects["fullscreen_toggle"]
            screen.blit(
                self.font_small.render(t("set_fullscreen"), True, (235, 240, 255)),
                (qs_box.x + 16, r_fs.y + 4),
            )
            _draw_mini_btn(r_fs, t("on") if dm.is_fullscreen else t("off"), active=dm.is_fullscreen)

        labels = [
            ("resume", t("resume"), (45, 165, 95)),
            ("restart", t("restart"), (55, 130, 210)),
            ("menu", t("main_menu"), (175, 65, 75)),
        ]
        for key, label, col in labels:
            rect = self.pause_buttons[key]
            hov = mouse_pos is not None and rect.collidepoint(mouse_pos)
            fill = tuple(min(255, c + 30) for c in col) if hov else col
            pygame.draw.rect(screen, fill, rect, border_radius=12)
            pygame.draw.rect(screen, (255, 255, 255), rect, 2 if hov else 1, border_radius=12)
            txt = self.font.render(label, True, (255, 255, 255))
            screen.blit(txt, txt.get_rect(center=rect.center))

    def hit_test_pause(self, pos: Tuple[int, int]) -> Optional[str]:
        s = get_settings()
        r = self.pause_setting_rects
        if r["music_toggle"].collidepoint(pos):
            s.music_enabled = not s.music_enabled
            s.save()
            update_music_volume()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if r["music_minus"].collidepoint(pos):
            s.music_volume = round(max(0.0, s.music_volume - 0.1), 1)
            s.save()
            update_music_volume()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if r["music_plus"].collidepoint(pos):
            s.music_volume = round(min(1.0, s.music_volume + 0.1), 1)
            s.save()
            update_music_volume()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if r["sfx_toggle"].collidepoint(pos):
            s.sound_enabled = not s.sound_enabled
            s.save()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if r["sfx_minus"].collidepoint(pos):
            s.sfx_volume = round(max(0.0, s.sfx_volume - 0.1), 1)
            s.save()
            play_sound("menu_click", volume=0.7)
            return "setting_changed"
        if r["sfx_plus"].collidepoint(pos):
            s.sfx_volume = round(min(1.0, s.sfx_volume + 0.1), 1)
            s.save()
            play_sound("menu_click", volume=0.7)
            return "setting_changed"
        if r["touch_cycle"].collidepoint(pos):
            opts = ["auto", "on", "off"]
            s.touch_controls = opts[(opts.index(s.touch_controls) + 1) % len(opts)]
            s.save()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if not is_web() and r["fullscreen_toggle"].collidepoint(pos):
            get_display_manager().toggle_fullscreen()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"

        for key, rect in self.pause_buttons.items():
            if rect.collidepoint(pos):
                return key
        return None

    def draw_game_over(
        self,
        screen: pygame.Surface,
        score: int,
        highscore: int,
        is_new_record: bool = False,
        title_text: Optional[str] = None,
        title_color: Tuple[int, int, int] = GO_DANGER,
        stats_rows: Optional[list[Tuple[str, str]]] = None,
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        screen.blit(get_overlay_surface(self.width, self.height, (10, 12, 24, 195)), (0, 0))
        card = pygame.Rect(self.width // 2 - 260, self.height // 2 - 210, 520, 420)
        pygame.draw.rect(screen, (24, 30, 50), card, border_radius=18)
        pygame.draw.rect(
            screen, (255, 215, 70) if is_new_record else (120, 145, 200), card, 3, border_radius=18
        )

        header = title_text or t("game_over")
        t_surf = self.font_medium.render(header, True, title_color)
        screen.blit(t_surf, t_surf.get_rect(center=(card.centerx, card.y + 48)))

        if is_new_record and score > 0:
            badge = self.font_small.render(f"-- {t('new_record')} --", True, GO_RED)
            br = badge.get_rect(center=(card.centerx, card.y + 88))
            pygame.draw.rect(screen, (60, 48, 18), br.inflate(24, 10), border_radius=10)
            pygame.draw.rect(screen, GO_RED, br.inflate(24, 10), 2, border_radius=10)
            screen.blit(badge, br)

        rows = stats_rows or [
            (t("score"), str(int(score))),
            (t("best"), str(int(max(highscore, score)))),
        ]
        y = card.y + 124
        for label, value in rows:
            pygame.draw.rect(screen, (34, 42, 68), (card.x + 36, y, card.width - 72, 36), border_radius=8)
            ls = self.font_small.render(label, True, (205, 215, 235))
            vs = self.font_small.render(value, True, (255, 225, 110))
            screen.blit(ls, (card.x + 52, y + 6))
            screen.blit(vs, (card.right - 52 - vs.get_width(), y + 6))
            y += 44

        for key, label, col in [
            ("restart", f"{t('restart')} (R)", (45, 165, 95)),
            ("menu", f"{t('main_menu')} (ESC)", (175, 65, 75)),
        ]:
            rect = self.gameover_buttons[key]
            hov = mouse_pos is not None and rect.collidepoint(mouse_pos)
            fill = tuple(min(255, c + 30) for c in col) if hov else col
            pygame.draw.rect(screen, fill, rect, border_radius=12)
            pygame.draw.rect(screen, (255, 255, 255), rect, 2 if hov else 1, border_radius=12)
            bt = self.font_small.render(label, True, (255, 255, 255))
            screen.blit(bt, bt.get_rect(center=rect.center))

    def hit_test_gameover(self, pos: Tuple[int, int]) -> Optional[str]:
        for key, rect in self.gameover_buttons.items():
            if rect.collidepoint(pos):
                return key
        return None

    @staticmethod
    def draw_star(
        screen: pygame.Surface,
        cx: int,
        cy: int,
        outer_r: int,
        filled: bool = True,
        fill_color: Tuple[int, int, int] = (255, 215, 55),
        border_color: Tuple[int, int, int] = (255, 245, 180),
    ) -> None:
        """Vẽ ngôi sao 5 cánh bằng vector (100% không bị lỗi ô vuông font)."""
        inner_r = outer_r * 0.44
        pts = []
        for i in range(10):
            ang = -math.pi / 2.0 + i * (math.pi / 5.0)
            r = outer_r if i % 2 == 0 else inner_r
            pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        if filled:
            pygame.draw.polygon(screen, fill_color, pts)
            pygame.draw.polygon(screen, border_color, pts, 2)
        else:
            pygame.draw.polygon(screen, (52, 60, 86), pts)
            pygame.draw.polygon(screen, (115, 128, 165), pts, 2)

    @staticmethod
    def _wrap_text(font: pygame.font.Font, text: str, max_w: int) -> list[str]:
        words = text.split(" ")
        lines: list[str] = []
        cur = ""
        for w in words:
            test = f"{cur} {w}".strip()
            if font.size(test)[0] <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def draw_dialogue_box(
        self,
        screen: pygame.Surface,
        speaker: str,
        line_text: str,
        accent_color: Tuple[int, int, int] = (255, 215, 70),
        step_label: str = "",
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        """Hộp thoại cắt cảnh cốt truyện gọn nhẹ ở mép dưới màn hình kèm nút BỎ QUA."""
        screen.blit(get_overlay_surface(self.width, self.height, (8, 10, 22, 105)), (0, 0))
        box = pygame.Rect(110, self.height - 202, self.width - 220, 122)
        pygame.draw.rect(screen, (20, 26, 48), box, border_radius=16)
        pygame.draw.rect(screen, accent_color, box, 3, border_radius=16)

        # Thẻ tên nhân vật nói
        spk_surf = self.font_small.render(speaker, True, (18, 22, 36))
        pill = pygame.Rect(box.x + 22, box.y - 20, max(150, spk_surf.get_width() + 34), 34)
        pygame.draw.rect(screen, accent_color, pill, border_radius=9)
        pygame.draw.rect(screen, (255, 255, 255), pill, 2, border_radius=9)
        screen.blit(spk_surf, spk_surf.get_rect(center=pill.center))

        # Nút [BỎ QUA] góc trên phải hộp thoại
        skip_txt = self.font_tiny.render(f"{t('btn_skip')} (ESC)", True, (235, 242, 255))
        skip_w = max(128, skip_txt.get_width() + 26)
        skip_rect = pygame.Rect(box.right - skip_w - 20, box.y - 18, skip_w, 30)
        self.dialogue_skip_rect = skip_rect
        hov_skip = mouse_pos is not None and skip_rect.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (66, 78, 118) if hov_skip else (34, 42, 72), skip_rect, border_radius=8)
        pygame.draw.rect(screen, accent_color if hov_skip else (150, 168, 212), skip_rect, 1, border_radius=8)
        screen.blit(skip_txt, skip_txt.get_rect(center=skip_rect.center))

        # Nội dung lời thoại siêu gọn (tối đa 2 dòng)
        lines = self._wrap_text(self.font, line_text, box.width - 56)
        ty = box.y + 30
        for ln in lines[:2]:
            surf = self.font.render(ln, True, (242, 246, 255))
            screen.blit(surf, (box.x + 28, ty))
            ty += 32

        hint_txt = f"{step_label}  •  {t('story_dialogue_next')}" if step_label else t("story_dialogue_next")
        hint = self.font_tiny.render(hint_txt, True, (175, 210, 255))
        screen.blit(hint, (box.right - hint.get_width() - 24, box.bottom - 28))

    def is_dialogue_skip_clicked(self, pos: Tuple[int, int]) -> bool:
        return self.dialogue_skip_rect.width > 0 and self.dialogue_skip_rect.collidepoint(pos)

    def draw_story_victory(
        self,
        screen: pygame.Surface,
        stage_label: str,
        stars: int,
        coins_earned: int,
        gems_earned: int,
        has_next: bool,
        can_double_coins: bool,
        has_remove_ads: bool = False,
        unlocked_skin_name: Optional[str] = None,
        is_true_ending: bool = False,
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        """Bảng Chiến Thắng Màn Cốt Truyện (3 Sao vector, thưởng Xu + Gem, nút X2 QC & Phá Đảo)."""
        screen.blit(get_overlay_surface(self.width, self.height, (8, 12, 26, 205)), (0, 0))
        card_h = 520 if (is_true_ending or unlocked_skin_name) else 460
        card = pygame.Rect(self.width // 2 - 330, self.height // 2 - card_h // 2, 660, card_h)
        border_col = (255, 215, 65) if is_true_ending else (95, 225, 165)
        pygame.draw.rect(screen, (22, 28, 50), card, border_radius=20)
        pygame.draw.rect(screen, border_col, card, 3, border_radius=20)

        header = t("story_true_ending_title") if is_true_ending else t("story_stage_clear")
        h_surf = self.font_medium.render(header, True, (255, 225, 85))
        screen.blit(h_surf, h_surf.get_rect(center=(card.centerx, card.y + 42)))

        sub = self.font_small.render(stage_label, True, (180, 215, 255))
        screen.blit(sub, sub.get_rect(center=(card.centerx, card.y + 78)))

        # 3 ngôi sao lớn
        star_cy = card.y + 136
        for i in range(3):
            sx = card.centerx + (i - 1) * 78
            r_out = 34 if i == 1 else 28
            self.draw_star(screen, sx, star_cy - (6 if i == 1 else 0), r_out, filled=(i < stars))

        # Khung phần thưởng
        y = card.y + 188
        rows = [
            (t("coins_earned"), f"+{coins_earned} {t('coins_label')}", (255, 220, 75)),
            (t("gems_earned"), f"+{gems_earned} {t('gems_label')}", (115, 235, 255)),
        ]
        for lbl, val, vcol in rows:
            pygame.draw.rect(screen, (32, 42, 70), (card.x + 48, y, card.width - 96, 40), border_radius=10)
            screen.blit(self.font_small.render(lbl, True, (215, 225, 245)), (card.x + 68, y + 8))
            vs = self.font_small.render(val, True, vcol)
            screen.blit(vs, (card.right - 68 - vs.get_width(), y + 8))
            y += 48

        if unlocked_skin_name:
            badge = pygame.Rect(card.x + 48, y + 2, card.width - 96, 44)
            pygame.draw.rect(screen, (68, 42, 95), badge, border_radius=10)
            pygame.draw.rect(screen, (255, 205, 75), badge, 2, border_radius=10)
            ut = self.font_small.render(f"{t('story_skin_unlocked')}: {unlocked_skin_name}!", True, (255, 230, 110))
            screen.blit(ut, ut.get_rect(center=badge.center))
            y += 54

        if is_true_ending:
            ed_txt = self.font_tiny.render(t("story_true_ending_sub"), True, (205, 235, 255))
            screen.blit(ed_txt, ed_txt.get_rect(center=(card.centerx, y + 12)))
            y += 32

        # Các nút hành động
        self.story_victory_buttons = {}
        btn_y1 = card.bottom - 134
        btn_y2 = card.bottom - 68

        if can_double_coins:
            r_x2 = pygame.Rect(card.x + 48, btn_y1, card.width - 96, 48)
            self.story_victory_buttons["double_coins"] = r_x2
            hov = mouse_pos is not None and r_x2.collidepoint(mouse_pos)
            col = (235, 165, 35) if not hov else (255, 190, 55)
            pygame.draw.rect(screen, col, r_x2, border_radius=12)
            pygame.draw.rect(screen, (255, 250, 210), r_x2, 2, border_radius=12)
            lbl = t("btn_x2_coins_vip") if has_remove_ads else t("btn_x2_coins_ad")
            ts = self.font_small.render(lbl, True, (25, 20, 12))
            screen.blit(ts, ts.get_rect(center=r_x2.center))

        row2_specs: list[tuple[str, str, Tuple[int, int, int]]] = []
        if has_next:
            row2_specs.append(("next", t("story_next_stage"), (48, 175, 105)))
        row2_specs.append(("restart", t("restart"), (58, 130, 210)))
        row2_specs.append(("campaign", t("story_map_btn"), (145, 75, 175)))

        n_b = len(row2_specs)
        gap = 14
        bw = (card.width - 96 - gap * (n_b - 1)) // n_b
        for i, (key, lbl, col) in enumerate(row2_specs):
            rect = pygame.Rect(card.x + 48 + i * (bw + gap), btn_y2, bw, 50)
            self.story_victory_buttons[key] = rect
            hov = mouse_pos is not None and rect.collidepoint(mouse_pos)
            fill = tuple(min(255, c + 28) for c in col) if hov else col
            pygame.draw.rect(screen, fill, rect, border_radius=12)
            pygame.draw.rect(screen, (255, 255, 255), rect, 2 if hov else 1, border_radius=12)
            ts = self.font_small.render(lbl, True, (255, 255, 255))
            screen.blit(ts, ts.get_rect(center=rect.center))

    def hit_test_story_victory(self, pos: Tuple[int, int]) -> Optional[str]:
        for key, rect in self.story_victory_buttons.items():
            if rect.collidepoint(pos):
                return key
        return None

    def draw_story_defeat(
        self,
        screen: pygame.Surface,
        stage_label: str,
        can_revive: bool,
        gems_balance: int,
        revive_gem_cost: int = 5,
        has_remove_ads: bool = False,
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        """Bảng Thất Bại Cốt Truyện / Đấu Boss với lựa chọn Hồi Sinh 1 lần (QC hoặc 5 Kim Cương)."""
        screen.blit(get_overlay_surface(self.width, self.height, (12, 10, 22, 205)), (0, 0))
        card = pygame.Rect(self.width // 2 - 300, self.height // 2 - 205, 600, 410)
        pygame.draw.rect(screen, (26, 26, 46), card, border_radius=20)
        pygame.draw.rect(screen, (235, 85, 95), card, 3, border_radius=20)

        h = self.font_medium.render(t("story_defeat_title"), True, (255, 105, 115))
        screen.blit(h, h.get_rect(center=(card.centerx, card.y + 46)))
        sub = self.font_small.render(stage_label, True, (205, 215, 240))
        screen.blit(sub, sub.get_rect(center=(card.centerx, card.y + 84)))

        self.story_defeat_buttons = {}
        y = card.y + 126
        if can_revive:
            tip = self.font_tiny.render(t("story_revive_hint"), True, (255, 225, 130))
            screen.blit(tip, tip.get_rect(center=(card.centerx, y)))
            y += 30
            r_ad = pygame.Rect(card.x + 44, y, card.width - 88, 50)
            self.story_defeat_buttons["revive_ad"] = r_ad
            hov = mouse_pos is not None and r_ad.collidepoint(mouse_pos)
            pygame.draw.rect(screen, (55, 195, 115) if hov else (40, 160, 95), r_ad, border_radius=12)
            pygame.draw.rect(screen, (255, 255, 255), r_ad, 2, border_radius=12)
            ad_lbl = t("btn_revive_vip") if has_remove_ads else t("btn_revive_ad")
            screen.blit(self.font_small.render(ad_lbl, True, (255, 255, 255)), self.font_small.render(ad_lbl, True, (255, 255, 255)).get_rect(center=r_ad.center))
            y += 62

            r_gem = pygame.Rect(card.x + 44, y, card.width - 88, 46)
            self.story_defeat_buttons["revive_gem"] = r_gem
            can_pay = gems_balance >= revive_gem_cost
            hov2 = can_pay and mouse_pos is not None and r_gem.collidepoint(mouse_pos)
            base_c = (75, 145, 235) if can_pay else (65, 70, 88)
            fill_c = tuple(min(255, c + 28) for c in base_c) if hov2 else base_c
            pygame.draw.rect(screen, fill_c, r_gem, border_radius=12)
            pygame.draw.rect(screen, (195, 235, 255) if can_pay else (110, 115, 130), r_gem, 2, border_radius=12)
            glbl = f"{t('btn_revive_gem')} ({revive_gem_cost} {t('gems_label')})"
            gsurf = self.font_small.render(glbl, True, (255, 255, 255) if can_pay else (160, 165, 180))
            screen.blit(gsurf, gsurf.get_rect(center=r_gem.center))
        else:
            no_rev = self.font_small.render(t("story_try_upgrade_tip"), True, (195, 210, 235))
            screen.blit(no_rev, no_rev.get_rect(center=(card.centerx, y + 40)))

        # Hàng nút dưới cùng: Chơi lại & Bản đồ
        btn_y = card.bottom - 72
        for key, lbl, x_off, col in [
            ("restart", f"{t('restart')} (R)", card.x + 44, (55, 130, 210)),
            ("campaign", f"{t('story_map_btn')} (ESC)", card.centerx + 12, (165, 68, 82)),
        ]:
            rect = pygame.Rect(x_off, btn_y, 244, 50)
            self.story_defeat_buttons[key] = rect
            hov = mouse_pos is not None and rect.collidepoint(mouse_pos)
            fill = tuple(min(255, c + 28) for c in col) if hov else col
            pygame.draw.rect(screen, fill, rect, border_radius=12)
            pygame.draw.rect(screen, (255, 255, 255), rect, 2 if hov else 1, border_radius=12)
            ts = self.font_small.render(lbl, True, (255, 255, 255))
            screen.blit(ts, ts.get_rect(center=rect.center))

    def hit_test_story_defeat(self, pos: Tuple[int, int]) -> Optional[str]:
        for key, rect in self.story_defeat_buttons.items():
            if rect.collidepoint(pos):
                return key
        return None
