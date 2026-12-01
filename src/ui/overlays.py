"""
Overlay Renderer - Các màn hình phủ (Modal) trong trận:
- Đếm ngược 3 - 2 - 1 - CHẠY!
- Hướng dẫn nhanh cho lần chơi đầu tiên
- Pause Menu có Quick Settings tức thì (Nhạc nền, SFX, Cảm ứng, Fullscreen)
- Bảng Kết thúc (Game Over / Victory / Time's Up) kèm thống kê
"""
from __future__ import annotations

from typing import Optional, Tuple

import pygame

import config.settings as gs
from src.core.display import get_display_manager
from src.core.i18n import t
from src.core.paths import is_web
from src.core.resources import play_sound, update_music_volume
from src.core.storage import get_settings
from src.core.utils import GO_DANGER, GO_RED, get_cached_font, get_overlay_surface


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
            t("info_pvp"),
            "",
            t("item_coin_desc"),
            t("item_shield_desc"),
            t("item_speed_desc"),
            t("item_x2_desc"),
            t("item_sword_desc"),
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
