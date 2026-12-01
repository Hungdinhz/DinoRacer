"""
Menu - Hệ thống giao diện chính hoàn chỉnh của DinoRacer Ultimate:
- Menu chính, Chọn chế độ chơi đơn, Chọn đối thủ AI, Cửa hàng Skin, Bảng Thành Tựu,
  Thống kê, Cài đặt đầy đủ (âm lượng Music/SFX, độ khó, ngôn ngữ VI/EN, fullscreen, cảm ứng),
  Bảng hướng dẫn vật phẩm (bấm nút hoạt động trên cả PC & Mobile) và AI Lab (PC).
- 100% Offline-First, không dùng font thiếu `arial.ttf`, không cấp phát Surface/Font mỗi frame,
  hỗ trợ chuột + chạm cảm ứng + bàn phím + async (Pygbag WebAssembly).
"""
from __future__ import annotations

import asyncio
import math
import random
import pygame
from typing import Optional

import config.settings as gs
from src.achievements import get_achievements
from src.assets_loader import get_item_sprite, get_sheet, load_image, play_sound, update_music_volume
from src.display_manager import get_display_manager, get_virtual_mouse_pos, map_event_pos, present_frame
from src.i18n import t
from src.maps import MAP_ORDER, get_map_config
from src.paths import is_web
from src.storage import get_profile, get_settings
from src.utils import (
    clear_menu_background_cache,
    get_cached_font,
    get_menu_background,
    get_overlay_surface,
)

# Singleton tương thích với code cũ
settings = get_settings()


def _clear_background_cache() -> None:
    clear_menu_background_cache()


class Menu:
    """Điều hướng toàn bộ màn hình menu của DinoRacer Ultimate."""

    STATE_MAIN = "main"
    STATE_SOLO = "solo"
    STATE_AI_SELECT = "ai_select"
    STATE_PVP_SETUP = "pvp_setup"
    STATE_SHOP = "shop"
    STATE_ACHIEVEMENTS = "achievements"
    STATE_STATS = "stats"
    STATE_SETTINGS = "settings"
    STATE_INFO = "info"
    STATE_AI_LAB = "ai_lab"

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.dm = get_display_manager()

        self.font_title = get_cached_font("vn", 58, bold=True)
        self.font_sub = get_cached_font("vn", 34, bold=True)
        self.font_btn = get_cached_font("vn", 24, bold=True)
        self.font_small = get_cached_font("vn", 19)
        self.font_tiny = get_cached_font("vn", 16)

        self.state = self.STATE_MAIN
        self.selected = 0
        self.selected_ai_type = "hybrid"
        self.ach_page = 0
        self.shop_page = 0
        self.status_msg = ""
        self.status_timer = 0.0
        self._anim_time = 0.0
        self._hover_scales: dict[int, float] = {}

        # Hạt nền nhẹ (chỉ tọa độ + bán kính, không cấp phát surface)
        self._stars = [
            [random.uniform(0, gs.SCREEN_WIDTH), random.uniform(0, gs.SCREEN_HEIGHT * 0.72), random.uniform(1.5, 3.2), random.uniform(12.0, 32.0)]
            for _ in range(32)
        ]

        # Nút góc trên phải: Cài đặt & Hướng dẫn
        self.gear_btn = pygame.Rect(gs.SCREEN_WIDTH - 68, 18, 48, 48)
        self.info_btn = pygame.Rect(gs.SCREEN_WIDTH - 128, 18, 48, 48)
        self.gear_icon = load_image("gear.png", (30, 30))
        self.info_icon = load_image("info.png", (30, 30))

        # Khu vực nút quay lại & phân trang
        self.back_btn = pygame.Rect(28, 20, 145, 44)
        self.ach_prev_btn = pygame.Rect(gs.SCREEN_WIDTH // 2 - 170, gs.SCREEN_HEIGHT - 66, 130, 42)
        self.ach_next_btn = pygame.Rect(gs.SCREEN_WIDTH // 2 + 40, gs.SCREEN_HEIGHT - 66, 130, 42)
        self.shop_prev_btn = pygame.Rect(gs.SCREEN_WIDTH // 2 - 180, 562, 130, 42)
        self.shop_next_btn = pygame.Rect(gs.SCREEN_WIDTH // 2 + 50, 562, 130, 42)

        self._button_rects: list[pygame.Rect] = []
        self._shop_rects: list[tuple[pygame.Rect, int]] = []
        self._option_pills: list[tuple[pygame.Rect, str, str]] = []

    def _main_entries(self) -> list[tuple[str, str]]:
        items = [
            ("play_solo", "solo"),
            ("pve_ai", "pve"),
            ("pvp_local", "pvp"),
            ("skins_shop", "shop"),
            ("achievements", "achievements"),
            ("stats", "stats"),
        ]
        if not is_web():
            items.append(("ai_lab", "ai_lab"))
            items.append(("quit", "Quit"))
        return items

    def _solo_entries(self) -> list[tuple[str, str, str]]:
        return [
            ("mode_classic", "mode_classic_desc", "Classic"),
            ("mode_time_attack", "mode_time_attack_desc", "Time Attack"),
            ("mode_endless", "mode_endless_desc", "Endless"),
        ]

    def _ai_select_entries(self) -> list[tuple[str, str]]:
        return [
            ("ai_neat", "PVE:neat"),
            ("ai_supervised", "PVE:supervised"),
            ("ai_hybrid", "PVE:hybrid"),
        ]

    def _ai_lab_entries(self) -> list[tuple[str, str]]:
        return [
            ("neat_training", "NEAT Training"),
            ("supervised_training", "Supervised Training"),
        ]

    def _settings_rows(self) -> list[tuple[str, str]]:
        """Cài đặt hệ thống (âm thanh, hiển thị, ngôn ngữ, cảm ứng) — độ khó đã chuyển ra màn hình chế độ chơi."""
        s = get_settings()
        rows = [
            ("music_enabled", f"{t('set_music')}: {t('on') if s.music_enabled else t('off')}"),
            ("music_volume", f"{t('set_music_vol')}: {int(round(s.music_volume * 100))}%"),
            ("sound_enabled", f"{t('set_sfx')}: {t('on') if s.sound_enabled else t('off')}"),
            ("sfx_volume", f"{t('set_sfx_vol')}: {int(round(s.sfx_volume * 100))}%"),
            ("language", f"{t('set_language')}: {t('lang_' + s.language)}"),
            ("touch_controls", f"{t('set_touch')}: {t(s.touch_controls)}"),
        ]
        if not is_web():
            rows.append(("fullscreen", f"{t('set_fullscreen')}: {t('on') if self.dm.is_fullscreen else t('off')}"))
        rows.append(("back", t("back")))
        return rows

    def _adjust_setting(self, key: str, delta: int) -> None:
        s = get_settings()
        if key == "music_enabled":
            s.music_enabled = not s.music_enabled
            s.save()
            update_music_volume()
        elif key == "music_volume":
            s.music_volume = round(max(0.0, min(1.0, s.music_volume + 0.1 * delta)), 1)
            s.save()
            update_music_volume()
        elif key == "sound_enabled":
            s.sound_enabled = not s.sound_enabled
            s.save()
        elif key == "sfx_volume":
            s.sfx_volume = round(max(0.0, min(1.0, s.sfx_volume + 0.1 * delta)), 1)
            s.save()
        elif key == "difficulty":
            opts = ["easy", "normal", "hard"]
            s.difficulty = opts[(opts.index(s.difficulty) + delta) % len(opts)]
            s.save()
        elif key == "ai_difficulty":
            opts = ["easy", "medium", "hard"]
            s.ai_difficulty = opts[(opts.index(s.ai_difficulty) + delta) % len(opts)]
            s.save()
        elif key == "language":
            s.language = "en" if s.language == "vi" else "vi"
            s.save()
        elif key == "touch_controls":
            opts = ["auto", "on", "off"]
            s.touch_controls = opts[(opts.index(s.touch_controls) + delta) % len(opts)]
            s.save()
        elif key == "fullscreen":
            self.dm.toggle_fullscreen()
        play_sound("menu_click", volume=0.65)

    def _set_state(self, new_state: str) -> None:
        self.state = new_state
        self.selected = 0
        self._hover_scales.clear()
        self._button_rects = []
        self._option_pills = []

    def _apply_pill_choice(self, group: str, value: str) -> None:
        s = get_settings()
        if group == "difficulty":
            s.difficulty = value
            s.save()
        elif group == "ai_difficulty":
            s.ai_difficulty = value
            s.save()
        elif group == "lane_sync":
            s.lane_sync = value
            s.save()
        elif group == "selected_map":
            s.selected_map = value
            s.save()
        elif group == "ai_type":
            self.selected_ai_type = value
        play_sound("menu_click", volume=0.65)

    def _map_options(self, include_cycle: bool = False) -> list[tuple[str, str]]:
        opts = [(mid, t(get_map_config(mid).name_key)) for mid in MAP_ORDER]
        if include_cycle:
            opts.append(("cycle", t("map_cycle")))
        return opts

    def _draw_map_trait_hint(self, map_val: str, y: int) -> None:
        if map_val == "cycle":
            txt_str = t("map_cycle_trait")
            col = (255, 220, 95)
        else:
            cfg = get_map_config(map_val)
            txt_str = f"{t(cfg.name_key)}: {t(cfg.env_trait_key)}"
            col = cfg.accent_color
        surf = self.font_tiny.render(txt_str, True, col)
        self.screen.blit(surf, surf.get_rect(center=(gs.SCREEN_WIDTH // 2, y)))

    def _draw_pill_row(
        self,
        label: str,
        group: str,
        options: list[tuple[str, str]],
        active_val: str,
        y: int,
        mouse_pos: tuple[int, int],
        card_x: int = 160,
        card_w: int = 960,
        row_h: int = 50,
    ) -> None:
        """Vẽ hàng nút chọn dạng pill trực quan (độ khó, loại AI, bản đồ, 2 làn giống/khác nhau)."""
        row_rect = pygame.Rect(card_x, y, card_w, row_h)
        pygame.draw.rect(self.screen, (28, 36, 62), row_rect, border_radius=12)
        pygame.draw.rect(self.screen, (88, 105, 150), row_rect, 1, border_radius=12)

        lbl = self.font_small.render(label, True, (220, 230, 250))
        self.screen.blit(lbl, (row_rect.x + 18, row_rect.centery - lbl.get_height() // 2))

        label_space = min(230, max(145, lbl.get_width() + 36))
        right_area_x = row_rect.x + label_space
        right_area_w = row_rect.right - right_area_x - 14
        gap = 8
        pill_w = (right_area_w - gap * (len(options) - 1)) // max(1, len(options))
        for i, (val, text) in enumerate(options):
            pr = pygame.Rect(right_area_x + i * (pill_w + gap), row_rect.y + 7, pill_w, row_h - 14)
            self._option_pills.append((pr, group, val))
            is_active = val == active_val
            hov = pr.collidepoint(mouse_pos)
            if is_active:
                fill = (55, 170, 105)
                border = (255, 225, 95)
            elif hov:
                fill = (60, 76, 122)
                border = (195, 210, 245)
            else:
                fill = (38, 48, 80)
                border = (100, 118, 165)
            pygame.draw.rect(self.screen, fill, pr, border_radius=9)
            pygame.draw.rect(self.screen, border, pr, 2 if is_active else 1, border_radius=9)
            ts = self.font_tiny.render(text, True, (255, 255, 255))
            self.screen.blit(ts, ts.get_rect(center=pr.center))

    def _show_toast(self, msg: str) -> None:
        self.status_msg = msg
        self.status_timer = 2.6

    # ==================== VẼ NỀN & CÁC MÀN HÌNH ====================

    def _draw_background(self, dt: float) -> None:
        bg = get_menu_background(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT)
        self.screen.blit(bg, (0, 0))

        for star in self._stars:
            star[0] -= star[3] * dt
            if star[0] < -10:
                star[0] = gs.SCREEN_WIDTH + 10
                star[1] = random.uniform(20, gs.SCREEN_HEIGHT * 0.7)
            pygame.draw.circle(self.screen, (255, 235, 195), (int(star[0]), int(star[1])), int(star[2]))

        # Dải mặt đất trang trí + Khủng long đang chạy theo skin đang chọn
        ground_y = gs.SCREEN_HEIGHT - 84
        pygame.draw.rect(self.screen, (34, 24, 52), (0, ground_y, gs.SCREEN_WIDTH, 84))
        pygame.draw.line(self.screen, (255, 195, 85), (0, ground_y), (gs.SCREEN_WIDTH, ground_y), 3)

        skin = get_settings().skin_dino
        frames = get_sheet(f"{skin}/move.png", 6, 72, 72)
        if not frames:
            frames = get_sheet("dino/move.png", 6, 72, 72)
        if frames:
            idx = int(self._anim_time * 10) % len(frames)
            dino_x = int((self._anim_time * 145) % (gs.SCREEN_WIDTH + 140)) - 70
            self.screen.blit(frames[idx], (dino_x, ground_y - 68))

    def _draw_top_bar(self, mouse_pos: tuple[int, int]) -> None:
        profile = get_profile()
        # Hiển thị Xu góc trên trái (hoặc cạnh nút Back)
        coin_x = 190 if self.state != self.STATE_MAIN else 26
        coin_bg = get_overlay_surface(168, 42, (16, 20, 38, 190))
        self.screen.blit(coin_bg, (coin_x, 20))
        pygame.draw.rect(self.screen, (255, 215, 70), (coin_x, 20, 168, 42), 2, border_radius=10)
        coin_icon = get_item_sprite("coin")
        if coin_icon is not None:
            icon_sm = pygame.transform.smoothscale(coin_icon, (24, 24))
            self.screen.blit(icon_sm, (coin_x + 10, 29))
        ct = self.font_small.render(f"{t('coins_label')}: {profile.coins}", True, (255, 225, 100))
        self.screen.blit(ct, (coin_x + 42, 29))

        # Nút Back ở các màn hình phụ
        if self.state != self.STATE_MAIN:
            hov = self.back_btn.collidepoint(mouse_pos)
            pygame.draw.rect(self.screen, (65, 80, 125) if hov else (38, 46, 76), self.back_btn, border_radius=10)
            pygame.draw.rect(self.screen, (255, 215, 70) if hov else (175, 190, 225), self.back_btn, 2, border_radius=10)
            bt = self.font_small.render(f"← {t('back')}", True, (255, 255, 255))
            self.screen.blit(bt, bt.get_rect(center=self.back_btn.center))

        # Nút Info (?) & Gear (Settings)
        for rect, icon, fallback_txt in [
            (self.info_btn, self.info_icon, "?"),
            (self.gear_btn, self.gear_icon, "*"),
        ]:
            hov = rect.collidepoint(mouse_pos)
            pygame.draw.rect(self.screen, (65, 80, 125) if hov else (34, 42, 72), rect, border_radius=12)
            pygame.draw.rect(self.screen, (255, 215, 70) if hov else (190, 200, 230), rect, 2, border_radius=12)
            if icon is not None:
                self.screen.blit(icon, icon.get_rect(center=rect.center))
            else:
                ft = self.font_btn.render(fallback_txt, True, (255, 220, 90))
                self.screen.blit(ft, ft.get_rect(center=rect.center))

    def _draw_button(self, idx: int, rect: pygame.Rect, label: str, is_selected: bool, accent=(255, 200, 70), sublabel: str = "") -> None:
        target = 1.04 if is_selected else 1.0
        cur = self._hover_scales.get(idx, 1.0)
        cur += (target - cur) * 0.25
        self._hover_scales[idx] = cur

        w = int(rect.width * cur)
        h = int(rect.height * cur)
        draw_rect = pygame.Rect(rect.centerx - w // 2, rect.centery - h // 2, w, h)

        bg_col = (54, 68, 112) if is_selected else (28, 34, 58)
        border_col = accent if is_selected else (115, 130, 175)
        pygame.draw.rect(self.screen, bg_col, draw_rect, border_radius=14)
        pygame.draw.rect(self.screen, border_col, draw_rect, 3 if is_selected else 2, border_radius=14)

        txt = self.font_btn.render(label, True, (255, 235, 130) if is_selected else (240, 244, 255))
        if sublabel:
            self.screen.blit(txt, txt.get_rect(center=(draw_rect.centerx, draw_rect.centery - 11)))
            st = self.font_tiny.render(sublabel, True, (190, 205, 230))
            self.screen.blit(st, st.get_rect(center=(draw_rect.centerx, draw_rect.centery + 15)))
        else:
            self.screen.blit(txt, txt.get_rect(center=draw_rect.center))

    def _draw_main(self, mouse_pos: tuple[int, int]) -> None:
        # Tiêu đề đổ bóng đẹp
        title_str = t("app_title")
        bob = int(math.sin(self._anim_time * 2.5) * 4)
        sh = self.font_title.render(title_str, True, (18, 10, 28))
        tt = self.font_title.render(title_str, True, (255, 215, 75))
        self.screen.blit(sh, sh.get_rect(center=(gs.SCREEN_WIDTH // 2 + 4, 86 + bob)))
        self.screen.blit(tt, tt.get_rect(center=(gs.SCREEN_WIDTH // 2, 82 + bob)))

        entries = self._main_entries()
        # Bố cục 2 cột gọn gàng, không bao giờ tràn màn hình 720px
        col_w, btn_h = 330, 56
        gap_x, gap_y = 32, 16
        left_x = gs.SCREEN_WIDTH // 2 - col_w - gap_x // 2
        right_x = gs.SCREEN_WIDTH // 2 + gap_x // 2
        start_y = 164

        self._button_rects = []
        for idx, (label_key, action) in enumerate(entries):
            col = idx % 2
            row = idx // 2
            bx = left_x if col == 0 else right_x
            by = start_y + row * (btn_h + gap_y)
            rect = pygame.Rect(bx, by, col_w, btn_h)
            self._button_rects.append(rect)
            accent = (235, 90, 90) if action == "Quit" else ((90, 225, 130) if idx == 0 else (255, 205, 75))
            self._draw_button(idx, rect, t(label_key), idx == self.selected, accent=accent)

        hint = self.font_tiny.render(t("menu_hint"), True, (235, 225, 210))
        self.screen.blit(hint, hint.get_rect(center=(gs.SCREEN_WIDTH // 2, gs.SCREEN_HEIGHT - 28)))

    def _draw_solo(self, mouse_pos: tuple[int, int]) -> None:
        title = self.font_sub.render(t("solo_title"), True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 74)))

        # Thanh chọn Độ khó & Bản đồ trực tiếp ngay trên màn hình Chơi đơn
        self._option_pills = []
        s = get_settings()
        self._draw_pill_row(
            t("set_difficulty"),
            "difficulty",
            [("easy", t("diff_easy")), ("normal", t("diff_normal")), ("hard", t("diff_hard"))],
            s.difficulty,
            y=112,
            mouse_pos=mouse_pos,
            card_x=160,
            card_w=960,
            row_h=48,
        )
        self._draw_pill_row(
            t("select_map_label"),
            "selected_map",
            self._map_options(include_cycle=True),
            s.selected_map,
            y=168,
            mouse_pos=mouse_pos,
            card_x=160,
            card_w=960,
            row_h=48,
        )
        self._draw_map_trait_hint(s.selected_map, y=232)

        entries = self._solo_entries()
        self._button_rects = []
        btn_w, btn_h = 720, 78
        start_y = 258
        for idx, (lk, dk, _) in enumerate(entries):
            rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * 94, btn_w, btn_h)
            self._button_rects.append(rect)
            self._draw_button(idx, rect, t(lk), idx == self.selected, sublabel=t(dk))

    def _draw_ai_select(self, mouse_pos: tuple[int, int]) -> None:
        """Màn hình Thiết lập PVE: chọn Đối thủ AI, Độ khó AI, Độ khó tốc độ, 2 làn & Bản đồ."""
        title = self.font_sub.render(t("select_ai_title"), True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 74)))

        s = get_settings()
        active_map = "valley" if s.selected_map == "cycle" else s.selected_map
        self._option_pills = []
        self._draw_pill_row(
            t("ai_opponent_label"),
            "ai_type",
            [("neat", t("ai_neat")), ("supervised", t("ai_supervised")), ("hybrid", t("ai_hybrid"))],
            self.selected_ai_type,
            y=112,
            mouse_pos=mouse_pos,
        )
        self._draw_pill_row(
            t("set_ai_difficulty"),
            "ai_difficulty",
            [("easy", t("diff_easy")), ("medium", t("diff_medium")), ("hard", t("diff_hard"))],
            s.ai_difficulty,
            y=170,
            mouse_pos=mouse_pos,
        )
        self._draw_pill_row(
            t("set_difficulty"),
            "difficulty",
            [("easy", t("diff_easy")), ("normal", t("diff_normal")), ("hard", t("diff_hard"))],
            s.difficulty,
            y=228,
            mouse_pos=mouse_pos,
        )
        self._draw_pill_row(
            t("lane_sync_label"),
            "lane_sync",
            [("same", t("lane_same")), ("different", t("lane_diff"))],
            s.lane_sync,
            y=286,
            mouse_pos=mouse_pos,
        )
        self._draw_pill_row(
            t("select_map_label"),
            "selected_map",
            self._map_options(include_cycle=False),
            active_map,
            y=344,
            mouse_pos=mouse_pos,
        )
        self._draw_map_trait_hint(active_map, y=412)

        start_rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - 220, 444, 440, 62)
        self._button_rects = [start_rect]
        self._draw_button(0, start_rect, t("start_match"), True, accent=(90, 235, 140))

    def _draw_pvp_setup(self, mouse_pos: tuple[int, int]) -> None:
        """Màn hình Thiết lập PVP 2 người: chọn Độ khó tốc độ, 2 làn giống/khác nhau & Bản đồ."""
        title = self.font_sub.render(t("pvp_setup_title"), True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 82)))

        s = get_settings()
        active_map = "valley" if s.selected_map == "cycle" else s.selected_map
        self._option_pills = []
        self._draw_pill_row(
            t("set_difficulty"),
            "difficulty",
            [("easy", t("diff_easy")), ("normal", t("diff_normal")), ("hard", t("diff_hard"))],
            s.difficulty,
            y=142,
            mouse_pos=mouse_pos,
        )
        self._draw_pill_row(
            t("lane_sync_label"),
            "lane_sync",
            [("same", t("lane_same")), ("different", t("lane_diff"))],
            s.lane_sync,
            y=208,
            mouse_pos=mouse_pos,
        )
        self._draw_pill_row(
            t("select_map_label"),
            "selected_map",
            self._map_options(include_cycle=False),
            active_map,
            y=274,
            mouse_pos=mouse_pos,
        )
        self._draw_map_trait_hint(active_map, y=344)

        ctrl = self.font_small.render(t("info_pvp"), True, (150, 220, 255))
        self.screen.blit(ctrl, ctrl.get_rect(center=(gs.SCREEN_WIDTH // 2, 382)))

        start_rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - 220, 428, 440, 64)
        self._button_rects = [start_rect]
        self._draw_button(0, start_rect, t("start_match"), True, accent=(90, 235, 140))

    def _draw_ai_lab(self) -> None:
        title = self.font_sub.render(t("ai_lab_title"), True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 98)))
        entries = self._ai_lab_entries()
        self._button_rects = []
        btn_w, btn_h = 480, 68
        start_y = 210
        for idx, (lk, _) in enumerate(entries):
            rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * 95, btn_w, btn_h)
            self._button_rects.append(rect)
            self._draw_button(idx, rect, t(lk), idx == self.selected)

    def _draw_shop(self, mouse_pos: tuple[int, int]) -> None:
        title = self.font_sub.render(t("shop_title"), True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 78)))

        profile = get_profile()
        cur_skin = get_settings().skin_dino
        unlocked = profile.unlocked_skins()

        per_page = 4
        total_pages = max(1, (len(gs.SKIN_CATALOG) + per_page - 1) // per_page)
        self.shop_page = max(0, min(self.shop_page, total_pages - 1))
        start_idx = self.shop_page * per_page
        page_skins = gs.SKIN_CATALOG[start_idx : start_idx + per_page]

        card_w, card_h = 276, 405
        gap = 22
        total_w = len(page_skins) * card_w + (len(page_skins) - 1) * gap
        start_x = gs.SCREEN_WIDTH // 2 - total_w // 2
        y = 132

        self._shop_rects = []
        for local_i, skin in enumerate(page_skins):
            global_idx = start_idx + local_i
            cx = start_x + local_i * (card_w + gap)
            card = pygame.Rect(cx, y, card_w, card_h)
            is_equipped = skin["id"] == cur_skin
            is_unlocked = skin["id"] in unlocked
            hov = card.collidepoint(mouse_pos) or global_idx == self.selected

            pygame.draw.rect(self.screen, (28, 36, 62), card, border_radius=16)
            border = skin["accent"] if (is_equipped or hov) else (105, 120, 160)
            pygame.draw.rect(self.screen, border, card, 4 if is_equipped else 2, border_radius=16)

            # Huy hiệu độ hiếm (Rarity badge)
            rarity = skin.get("rarity", "common")
            r_col = gs.RARITY_COLORS.get(rarity, (160, 180, 210))
            r_lbl = self.font_tiny.render(t(f"rarity_{rarity}"), True, (18, 22, 34))
            badge_r = pygame.Rect(card.centerx - 58, card.y + 14, 116, 24)
            pygame.draw.rect(self.screen, r_col, badge_r, border_radius=8)
            self.screen.blit(r_lbl, r_lbl.get_rect(center=badge_r.center))

            # Xem trước sprite động của skin
            frames = get_sheet(f"{skin['id']}/move.png", 6, 112, 112)
            if frames:
                f_idx = int(self._anim_time * 8) % len(frames)
                self.screen.blit(frames[f_idx], frames[f_idx].get_rect(center=(card.centerx, card.y + 114)))

            # Tên nhân vật
            name_surf = self.font_small.render(t(skin["name_key"]), True, (255, 255, 255))
            self.screen.blit(name_surf, name_surf.get_rect(center=(card.centerx, card.y + 194)))

            # Chỉ số thụ động nhẹ (tự ngắt 2 dòng gọn gàng nếu dài)
            perk_txt = t(skin.get("perk_key", "perk_dino"))
            perk_words = perk_txt.split(" ")
            line1, line2 = "", ""
            for w in perk_words:
                cand = (line1 + " " + w).strip()
                if self.font_tiny.size(cand)[0] <= card_w - 28:
                    line1 = cand
                else:
                    line2 = (line2 + " " + w).strip()
            p1 = self.font_tiny.render(line1, True, (145, 232, 200))
            self.screen.blit(p1, p1.get_rect(center=(card.centerx, card.y + 226)))
            if line2:
                p2 = self.font_tiny.render(line2, True, (145, 232, 200))
                self.screen.blit(p2, p2.get_rect(center=(card.centerx, card.y + 248)))

            # Chấm màu hiệu ứng Trail
            trail_cols = skin.get("trail_colors", [skin["accent"]])[:3]
            dot_start_x = card.centerx - (len(trail_cols) - 1) * 12
            for ti, tc in enumerate(trail_cols):
                pygame.draw.circle(self.screen, tc, (dot_start_x + ti * 24, card.y + 276), 5)

            # Giá xu
            price_str = t("free") if skin["cost"] == 0 else f"{skin['cost']} {t('coins_label')}"
            p_surf = self.font_small.render(price_str, True, (255, 220, 95))
            self.screen.blit(p_surf, p_surf.get_rect(center=(card.centerx, card.y + 308)))

            btn = pygame.Rect(card.x + 26, card.bottom - 62, card_w - 52, 44)
            self._shop_rects.append((btn, global_idx))
            if is_equipped:
                b_col, b_lbl = (55, 165, 100), t("equipped")
            elif is_unlocked:
                b_col, b_lbl = (65, 130, 215), t("select_skin")
            else:
                b_col, b_lbl = (210, 140, 35), f"{t('buy_skin')} ({skin['cost']})"
            pygame.draw.rect(self.screen, b_col, btn, border_radius=10)
            pygame.draw.rect(self.screen, (255, 255, 255), btn, 2 if btn.collidepoint(mouse_pos) else 1, border_radius=10)
            bt = self.font_small.render(b_lbl, True, (255, 255, 255))
            self.screen.blit(bt, bt.get_rect(center=btn.center))

        # Thanh chuyển trang Cửa hàng (2 trang cho 8 skin)
        if total_pages > 1:
            for btn, lbl in [(self.shop_prev_btn, "<"), (self.shop_next_btn, ">")]:
                hov = btn.collidepoint(mouse_pos)
                pygame.draw.rect(self.screen, (65, 80, 125) if hov else (36, 44, 72), btn, border_radius=10)
                pygame.draw.rect(self.screen, (255, 215, 70) if hov else (160, 175, 210), btn, 2, border_radius=10)
                tx = self.font_btn.render(lbl, True, (255, 255, 255))
                self.screen.blit(tx, tx.get_rect(center=btn.center))
            pg = self.font_small.render(f"{self.shop_page + 1} / {total_pages}", True, (240, 240, 255))
            self.screen.blit(pg, pg.get_rect(center=(gs.SCREEN_WIDTH // 2, self.shop_prev_btn.centery)))

    def _draw_achievements(self, mouse_pos: tuple[int, int]) -> None:
        ach_mgr = get_achievements()
        all_ach = ach_mgr.get_all_achievements()
        title_str = f"{t('ach_title')}  ({ach_mgr.get_unlocked_count()} / {ach_mgr.get_total_count()})"
        title = self.font_sub.render(title_str, True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 82)))

        per_page = 8
        total_pages = max(1, (len(all_ach) + per_page - 1) // per_page)
        self.ach_page = max(0, min(self.ach_page, total_pages - 1))
        page_items = all_ach[self.ach_page * per_page : (self.ach_page + 1) * per_page]

        card_w, card_h = 540, 100
        gap_x, gap_y = 32, 16
        left_x = gs.SCREEN_WIDTH // 2 - card_w - gap_x // 2
        right_x = gs.SCREEN_WIDTH // 2 + gap_x // 2
        start_y = 132

        for i, item in enumerate(page_items):
            cx = left_x if i % 2 == 0 else right_x
            cy = start_y + (i // 2) * (card_h + gap_y)
            rect = pygame.Rect(cx, cy, card_w, card_h)
            unlocked = item["unlocked"]

            pygame.draw.rect(self.screen, (30, 40, 68) if unlocked else (24, 28, 44), rect, border_radius=14)
            col = item["color"] if unlocked else (85, 90, 115)
            pygame.draw.rect(self.screen, col, rect, 3 if unlocked else 1, border_radius=14)

            pygame.draw.circle(self.screen, col, (rect.x + 48, rect.centery), 28)
            bt = self.font_tiny.render(str(item["badge"]), True, (18, 22, 34) if unlocked else (210, 215, 230))
            self.screen.blit(bt, bt.get_rect(center=(rect.x + 48, rect.centery)))

            nm = self.font_small.render(item["name"], True, (255, 255, 255) if unlocked else (160, 168, 190))
            ds = self.font_tiny.render(item["description"], True, (205, 218, 240) if unlocked else (120, 126, 148))
            st_lbl = t("ach_unlocked") if unlocked else t("ach_locked")
            st_col = (100, 235, 140) if unlocked else (140, 145, 165)
            st = self.font_tiny.render(st_lbl, True, st_col)
            self.screen.blit(nm, (rect.x + 92, rect.y + 18))
            self.screen.blit(ds, (rect.x + 92, rect.y + 48))
            self.screen.blit(st, (rect.right - st.get_width() - 18, rect.y + 18))

        # Nút chuyển trang
        for btn, lbl in [(self.ach_prev_btn, "◀"), (self.ach_next_btn, "▶")]:
            hov = btn.collidepoint(mouse_pos)
            pygame.draw.rect(self.screen, (65, 80, 125) if hov else (36, 44, 72), btn, border_radius=10)
            pygame.draw.rect(self.screen, (255, 215, 70) if hov else (160, 175, 210), btn, 2, border_radius=10)
            tx = self.font_btn.render(lbl, True, (255, 255, 255))
            self.screen.blit(tx, tx.get_rect(center=btn.center))

        pg = self.font_small.render(f"{self.ach_page + 1} / {total_pages}", True, (240, 240, 255))
        self.screen.blit(pg, pg.get_rect(center=(gs.SCREEN_WIDTH // 2, gs.SCREEN_HEIGHT - 45)))

    def _draw_stats(self) -> None:
        title = self.font_sub.render(t("stats_title"), True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 86)))

        profile = get_profile()
        d = profile.data
        rows = [
            (t("stat_classic_best"), str(profile.get_highscore("classic"))),
            (t("stat_endless_best"), str(profile.get_highscore("endless"))),
            (t("stat_time_best"), str(profile.get_highscore("time_attack"))),
            (t("stat_ai_best"), str(profile.get_highscore("ai"))),
            (t("stat_total_games"), str(d.get("total_games", 0))),
            (t("stat_total_obs"), str(d.get("total_obstacles", 0))),
            (t("stat_coins"), str(profile.coins)),
            (t("stat_win_streak"), str(d.get("best_win_streak", 0))),
        ]
        card = pygame.Rect(gs.SCREEN_WIDTH // 2 - 360, 134, 720, 470)
        pygame.draw.rect(self.screen, (26, 32, 54), card, border_radius=18)
        pygame.draw.rect(self.screen, (255, 205, 80), card, 2, border_radius=18)

        y = card.y + 24
        for label, val in rows:
            pygame.draw.rect(self.screen, (36, 44, 74), (card.x + 28, y, card.width - 56, 44), border_radius=10)
            ls = self.font_small.render(label, True, (220, 228, 245))
            vs = self.font_btn.render(val, True, (255, 220, 95))
            self.screen.blit(ls, (card.x + 48, y + 10))
            self.screen.blit(vs, (card.right - 48 - vs.get_width(), y + 7))
            y += 53

    def _draw_settings(self) -> None:
        title = self.font_sub.render(t("settings_title"), True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 76)))

        rows = self._settings_rows()
        self._button_rects = []
        btn_w, btn_h = 560, 44
        gap = 9
        start_y = 122
        for idx, (key, label) in enumerate(rows):
            rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * (btn_h + gap), btn_w, btn_h)
            self._button_rects.append(rect)
            accent = (235, 95, 95) if key == "back" else (255, 205, 75)
            self._draw_button(idx, rect, label, idx == self.selected, accent=accent)

        hint = self.font_tiny.render(t("settings_hint"), True, (235, 225, 210))
        self.screen.blit(hint, hint.get_rect(center=(gs.SCREEN_WIDTH // 2, gs.SCREEN_HEIGHT - 24)))

    def _draw_info(self) -> None:
        title = self.font_sub.render(t("info_title"), True, (255, 215, 80))
        self.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 78)))

        card = pygame.Rect(gs.SCREEN_WIDTH // 2 - 540, 120, 1080, 492)
        pygame.draw.rect(self.screen, (26, 32, 54), card, border_radius=18)
        pygame.draw.rect(self.screen, (255, 205, 80), card, 2, border_radius=18)

        ctrl1 = self.font_tiny.render(t("info_controls"), True, (130, 235, 175))
        ctrl2 = self.font_tiny.render(t("info_pvp"), True, (130, 210, 255))
        self.screen.blit(ctrl1, (card.x + 28, card.y + 18))
        self.screen.blit(ctrl2, (card.x + 28, card.y + 44))
        pygame.draw.line(self.screen, (80, 95, 135), (card.x + 24, card.y + 76), (card.right - 24, card.y + 76), 2)

        items_info = [
            ("coin", t("item_coin_desc")),
            ("shield", t("item_shield_desc")),
            ("speed", t("item_speed_desc")),
            ("x2", t("item_x2_desc")),
            ("sword", t("item_sword_desc")),
            ("magnet", t("item_magnet_desc")),
            ("slowmo", t("item_slowmo_desc")),
            ("double_jump", t("item_double_jump_desc")),
            ("chest", t("item_chest_desc")),
        ]
        # Bố cục 2 cột gọn gàng hiển thị đủ 9 vật phẩm sắc nét trên 1280x720
        col_w = (card.width - 64) // 2
        for idx, (key, desc) in enumerate(items_info):
            col = idx // 5
            row = idx % 5
            ix = card.x + 26 + col * (col_w + 16)
            iy = card.y + 92 + row * 76
            box = pygame.Rect(ix, iy, col_w, 66)
            pygame.draw.rect(self.screen, (34, 42, 72), box, border_radius=10)
            icon = get_item_sprite(key)
            if icon is not None:
                sm = pygame.transform.smoothscale(icon, (40, 40))
                self.screen.blit(sm, (ix + 12, iy + 13))
            # Tự động ngắt tối đa 2 dòng cho mô tả
            words = desc.split(" ")
            l1, l2 = "", ""
            max_tw = col_w - 72
            for w in words:
                cand = (l1 + " " + w).strip()
                if self.font_tiny.size(cand)[0] <= max_tw:
                    l1 = cand
                else:
                    l2 = (l2 + " " + w).strip()
            s1 = self.font_tiny.render(l1, True, (238, 242, 255))
            self.screen.blit(s1, (ix + 62, iy + (22 if not l2 else 12)))
            if l2:
                s2 = self.font_tiny.render(l2, True, (205, 218, 240))
                self.screen.blit(s2, (ix + 62, iy + 36))

    # ==================== XỬ LÝ TƯƠNG TÁC & VÒNG LẶP ASYNC ====================

    def _activate_shop_skin(self, idx: int) -> None:
        if idx < 0 or idx >= len(gs.SKIN_CATALOG):
            return
        skin = gs.SKIN_CATALOG[idx]
        profile = get_profile()
        s = get_settings()
        if skin["id"] in profile.unlocked_skins():
            s.skin_dino = skin["id"]
            s.save()
            play_sound("menu_click", volume=0.75)
            self._show_toast(f"{t(skin['name_key'])}: {t('equipped')}")
        elif profile.unlock_skin(skin["id"], skin["cost"]):
            s.skin_dino = skin["id"]
            s.save()
            play_sound("achievement", volume=0.8)
            self._show_toast(f"{t(skin['name_key'])}: {t('equipped')}")
        else:
            play_sound("hit", volume=0.6)
            self._show_toast(t("not_enough_coins"))

    def _activate_current(self) -> Optional[str]:
        if self.state == self.STATE_MAIN:
            entries = self._main_entries()
            if 0 <= self.selected < len(entries):
                act = entries[self.selected][1]
                play_sound("menu_click", volume=0.7)
                if act == "solo":
                    self._set_state(self.STATE_SOLO)
                elif act == "pve":
                    self._set_state(self.STATE_AI_SELECT)
                elif act == "pvp":
                    self._set_state(self.STATE_PVP_SETUP)
                elif act == "shop":
                    self._set_state(self.STATE_SHOP)
                elif act == "achievements":
                    self._set_state(self.STATE_ACHIEVEMENTS)
                elif act == "stats":
                    self._set_state(self.STATE_STATS)
                elif act == "ai_lab":
                    self._set_state(self.STATE_AI_LAB)
                elif act == "Quit":
                    return "Quit"
        elif self.state == self.STATE_SOLO:
            entries = self._solo_entries()
            if 0 <= self.selected < len(entries):
                play_sound("menu_click", volume=0.7)
                return entries[self.selected][2]
        elif self.state == self.STATE_AI_SELECT:
            play_sound("menu_click", volume=0.7)
            return f"PVE:{self.selected_ai_type}"
        elif self.state == self.STATE_PVP_SETUP:
            play_sound("menu_click", volume=0.7)
            return "PVP(VS PLAYER)"
        elif self.state == self.STATE_AI_LAB:
            entries = self._ai_lab_entries()
            if 0 <= self.selected < len(entries):
                play_sound("menu_click", volume=0.7)
                return entries[self.selected][1]
        elif self.state == self.STATE_SHOP:
            self._activate_shop_skin(self.selected)
        elif self.state == self.STATE_SETTINGS:
            rows = self._settings_rows()
            if 0 <= self.selected < len(rows):
                key = rows[self.selected][0]
                if key == "back":
                    play_sound("menu_click", volume=0.7)
                    self._set_state(self.STATE_MAIN)
                else:
                    self._adjust_setting(key, +1)
        return None

    async def run(self) -> str:
        """Chạy vòng lặp menu async và trả về lựa chọn chế độ hoặc 'Quit'."""
        while True:
            dt = min(self.clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
            self._anim_time += dt
            if self.status_timer > 0.0:
                self.status_timer = max(0.0, self.status_timer - dt)
                if self.status_timer <= 0.0:
                    self.status_msg = ""

            mouse_pos = get_virtual_mouse_pos()

            # Cập nhật hover chỉ 1 lần khi di chuyển sang nút khác
            prev_sel = self.selected
            if self.state == self.STATE_SHOP:
                for r, global_idx in self._shop_rects:
                    if r.collidepoint(mouse_pos):
                        self.selected = global_idx
                        break
            else:
                for i, r in enumerate(self._button_rects):
                    if r.collidepoint(mouse_pos):
                        self.selected = i
                        break
            if self.selected != prev_sel:
                play_sound("menu_hover", volume=0.45)

            for event in pygame.event.get():
                if self.dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    return "Quit"

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.state != self.STATE_MAIN:
                            play_sound("menu_click", volume=0.65)
                            self._set_state(self.STATE_MAIN)
                        elif not is_web():
                            return "Quit"
                        continue

                    # Điều hướng bàn phím theo từng màn hình
                    if self.state == self.STATE_ACHIEVEMENTS:
                        if event.key in (pygame.K_LEFT, pygame.K_a):
                            self.ach_page = max(0, self.ach_page - 1)
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            self.ach_page += 1
                            play_sound("menu_hover", volume=0.45)
                    elif self.state == self.STATE_SHOP:
                        if event.key in (pygame.K_LEFT, pygame.K_a):
                            self.selected = (self.selected - 1) % len(gs.SKIN_CATALOG)
                            self.shop_page = self.selected // 4
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            self.selected = (self.selected + 1) % len(gs.SKIN_CATALOG)
                            self.shop_page = self.selected // 4
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            self._activate_shop_skin(self.selected)
                    elif self.state == self.STATE_SETTINGS:
                        rows = self._settings_rows()
                        if event.key in (pygame.K_UP, pygame.K_w):
                            self.selected = (self.selected - 1) % len(rows)
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_DOWN, pygame.K_s):
                            self.selected = (self.selected + 1) % len(rows)
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_LEFT, pygame.K_a):
                            key = rows[self.selected][0]
                            if key != "back":
                                self._adjust_setting(key, -1)
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            key = rows[self.selected][0]
                            if key != "back":
                                self._adjust_setting(key, +1)
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            res = self._activate_current()
                            if res:
                                return res
                    elif self._button_rects:
                        n = len(self._button_rects)
                        if event.key in (pygame.K_UP, pygame.K_w):
                            step = 2 if self.state == self.STATE_MAIN else 1
                            self.selected = (self.selected - step) % n
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_DOWN, pygame.K_s):
                            step = 2 if self.state == self.STATE_MAIN else 1
                            self.selected = (self.selected + step) % n
                            play_sound("menu_hover", volume=0.45)
                        elif self.state == self.STATE_MAIN and event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
                            self.selected = (self.selected ^ 1) if (self.selected ^ 1) < n else self.selected
                            play_sound("menu_hover", volume=0.45)
                        elif self.state == self.STATE_SOLO and event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
                            delta = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
                            self._adjust_setting("difficulty", delta)
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            res = self._activate_current()
                            if res:
                                return res

                # Click chuột hoặc chạm màn hình
                click_pos: Optional[tuple[int, int]] = None
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    click_pos = map_event_pos(event.pos)
                elif event.type == pygame.FINGERDOWN:
                    click_pos = self.dm.finger_to_virtual(event.x, event.y)

                if click_pos is not None:
                    if self.gear_btn.collidepoint(click_pos):
                        play_sound("menu_click", volume=0.7)
                        self._set_state(self.STATE_MAIN if self.state == self.STATE_SETTINGS else self.STATE_SETTINGS)
                        continue
                    if self.info_btn.collidepoint(click_pos):
                        play_sound("menu_click", volume=0.7)
                        self._set_state(self.STATE_MAIN if self.state == self.STATE_INFO else self.STATE_INFO)
                        continue
                    if self.state != self.STATE_MAIN and self.back_btn.collidepoint(click_pos):
                        play_sound("menu_click", volume=0.7)
                        self._set_state(self.STATE_MAIN)
                        continue
                    # Kiểm tra click vào các nút pill chọn độ khó / AI / 2 làn giống-khác nhau
                    pill_hit = False
                    for pr, group, val in self._option_pills:
                        if pr.collidepoint(click_pos):
                            self._apply_pill_choice(group, val)
                            pill_hit = True
                            break
                    if pill_hit:
                        continue
                    if self.state == self.STATE_ACHIEVEMENTS:
                        if self.ach_prev_btn.collidepoint(click_pos):
                            self.ach_page = max(0, self.ach_page - 1)
                            play_sound("menu_click", volume=0.6)
                        elif self.ach_next_btn.collidepoint(click_pos):
                            self.ach_page += 1
                            play_sound("menu_click", volume=0.6)
                        continue
                    if self.state == self.STATE_SHOP:
                        total_pages = max(1, (len(gs.SKIN_CATALOG) + 3) // 4)
                        if self.shop_prev_btn.collidepoint(click_pos):
                            self.shop_page = (self.shop_page - 1) % total_pages
                            self.selected = self.shop_page * 4
                            play_sound("menu_click", volume=0.6)
                        elif self.shop_next_btn.collidepoint(click_pos):
                            self.shop_page = (self.shop_page + 1) % total_pages
                            self.selected = self.shop_page * 4
                            play_sound("menu_click", volume=0.6)
                        else:
                            for r, global_idx in self._shop_rects:
                                if r.collidepoint(click_pos):
                                    self.selected = global_idx
                                    self._activate_shop_skin(global_idx)
                                    break
                        continue
                    for i, r in enumerate(self._button_rects):
                        if r.collidepoint(click_pos):
                            self.selected = i
                            res = self._activate_current()
                            if res:
                                return res
                            break

            # Render
            self._draw_background(dt)
            if self.state == self.STATE_MAIN:
                self._draw_main(mouse_pos)
            elif self.state == self.STATE_SOLO:
                self._draw_solo(mouse_pos)
            elif self.state == self.STATE_AI_SELECT:
                self._draw_ai_select(mouse_pos)
            elif self.state == self.STATE_PVP_SETUP:
                self._draw_pvp_setup(mouse_pos)
            elif self.state == self.STATE_SHOP:
                self._draw_shop(mouse_pos)
            elif self.state == self.STATE_ACHIEVEMENTS:
                self._draw_achievements(mouse_pos)
            elif self.state == self.STATE_STATS:
                self._draw_stats()
            elif self.state == self.STATE_SETTINGS:
                self._draw_settings()
            elif self.state == self.STATE_INFO:
                self._draw_info()
            elif self.state == self.STATE_AI_LAB:
                self._draw_ai_lab()

            self._draw_top_bar(mouse_pos)

            if self.status_msg:
                st_surf = self.font_small.render(self.status_msg, True, (255, 235, 110))
                bg = get_overlay_surface(st_surf.get_width() + 44, 44, (18, 26, 48, 230))
                bx = gs.SCREEN_WIDTH // 2 - bg.get_width() // 2
                by = gs.SCREEN_HEIGHT - 134
                self.screen.blit(bg, (bx, by))
                pygame.draw.rect(self.screen, (255, 215, 70), (bx, by, bg.get_width(), 44), 2, border_radius=12)
                self.screen.blit(st_surf, (gs.SCREEN_WIDTH // 2 - st_surf.get_width() // 2, by + 9))

            present_frame()
            await asyncio.sleep(0)
