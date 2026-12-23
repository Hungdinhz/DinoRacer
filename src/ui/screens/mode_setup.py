"""
Mode Setup Screen (Merged Solo + PvE 1-Lane Hub):
- Tab 1 (Chơi Một Mình): Độ khó + Bản đồ/Auto-Cycle + Classic / Time Attack / Endless
- Tab 2 (Đấu Cùng Bot AI - PvE): Số lượng Bot (1-3) + Độ khó Bot + Bản đồ + Đua về đích / Boss Co-op
(PvP Offline 2 người chung máy đã được gỡ bỏ gọn gàng; PvP Online nằm ở Sảnh Online Multiplayer!)
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from src.core.i18n import t
from src.core.storage import get_settings
from src.ui.widgets import (
    draw_animated_button,
    draw_map_trait_hint,
    draw_pill_row,
    get_map_options,
)

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def get_solo_entries(router: "MenuRouter | None" = None) -> list[tuple[str, str, str]]:
    tab = getattr(router, "solo_tab", "solo") if router is not None else "solo"
    if tab == "pve":
        n_bots = int(getattr(router, "selected_bot_count", 2)) if router is not None else 2
        return [
            ("Đua Về Đích Cùng Bot AI", "1 màn hình chung cùng 1-3 Bot (đi xuyên nhau, Bot mờ ~60%)", f"PVE:{n_bots}:race"),
            ("Đánh Boss Co-op Cùng Bot AI", "Hợp lực cùng đội Bot hạ Boss 2D trong cùng Đấu Trường", f"PVE:{n_bots}:boss"),
        ]
    return [
        (t("mode_classic"), t("mode_classic_desc"), "Classic"),
        (t("mode_time_attack"), t("mode_time_attack_desc"), "Time Attack"),
        (t("mode_endless"), t("mode_endless_desc"), "Endless"),
    ]


def draw_solo_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    tab = getattr(router, "solo_tab", "solo")
    title_str = "CHƠI ĐƠN & ĐẤU CÙNG BOT AI (PVE)"
    title = router.font_sub.render(title_str, True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 66)))

    router._option_pills = []
    # Thanh chuyển 2 Tab: Chơi Một Mình | Đấu Cùng Bot AI (PvE)
    tab_specs = [("solo", "CHƠI MỘT MÌNH"), ("pve", "ĐẤU CÙNG BOT AI (PVE)")]
    tw, th, tgap = 340, 42, 24
    tx0 = gs.SCREEN_WIDTH // 2 - tw - tgap // 2
    ty = 96
    for idx, (val, label) in enumerate(tab_specs):
        tr = pygame.Rect(tx0 + idx * (tw + tgap), ty, tw, th)
        active = (tab == val)
        hovered = tr.collidepoint(mouse_pos)
        bg = (46, 86, 138) if active else ((36, 46, 78) if hovered else (22, 28, 52))
        border = (95, 238, 175) if active else (102, 124, 168)
        pygame.draw.rect(router.screen, bg, tr, border_radius=10)
        pygame.draw.rect(router.screen, border, tr, 2 if active else 1, border_radius=10)
        ls = router.font_small.render(label, True, (255, 242, 165) if active else (210, 224, 248))
        router.screen.blit(ls, ls.get_rect(center=tr.center))
        router._option_pills.append((tr, "solo_tab", val))

    s = get_settings()
    if tab == "solo":
        draw_pill_row(
            router.screen,
            router.font_small,
            router.font_tiny,
            router._option_pills,
            t("set_difficulty"),
            "difficulty",
            [("easy", t("diff_easy")), ("normal", t("diff_normal")), ("hard", t("diff_hard"))],
            s.difficulty,
            y=154,
            mouse_pos=mouse_pos,
            card_x=160,
            card_w=960,
            row_h=46,
        )
        draw_pill_row(
            router.screen,
            router.font_small,
            router.font_tiny,
            router._option_pills,
            t("select_map_label"),
            "selected_map",
            get_map_options(include_cycle=True),
            s.selected_map,
            y=212,
            mouse_pos=mouse_pos,
            card_x=160,
            card_w=960,
            row_h=46,
        )
        draw_map_trait_hint(router.screen, router.font_tiny, s.selected_map, y=276)

        entries = get_solo_entries(router)
        router._button_rects = []
        btn_w, btn_h = 740, 74
        start_y = 304
        for idx, (lbl, desc, _) in enumerate(entries):
            rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * 88, btn_w, btn_h)
            router._button_rects.append(rect)
            draw_animated_button(
                router.screen,
                router._hover_scales,
                router.font_btn,
                router.font_tiny,
                idx,
                rect,
                lbl,
                idx == router.selected,
                sublabel=desc,
            )
    else:
        active_map = "valley" if s.selected_map == "cycle" else s.selected_map
        bot_count_val = str(getattr(router, "selected_bot_count", 2))
        draw_pill_row(
            router.screen,
            router.font_small,
            router.font_tiny,
            router._option_pills,
            "Số lượng Bot",
            "bot_count",
            [("1", "1 Bot"), ("2", "2 Bots"), ("3", "3 Bots")],
            bot_count_val,
            y=154,
            mouse_pos=mouse_pos,
            card_x=160,
            card_w=960,
            row_h=46,
        )
        draw_pill_row(
            router.screen,
            router.font_small,
            router.font_tiny,
            router._option_pills,
            t("set_ai_difficulty"),
            "ai_difficulty",
            [("easy", t("diff_easy")), ("medium", t("diff_medium")), ("hard", t("diff_hard"))],
            s.ai_difficulty,
            y=210,
            mouse_pos=mouse_pos,
            card_x=160,
            card_w=960,
            row_h=46,
        )
        draw_pill_row(
            router.screen,
            router.font_small,
            router.font_tiny,
            router._option_pills,
            t("select_map_label"),
            "selected_map",
            get_map_options(include_cycle=False),
            active_map,
            y=266,
            mouse_pos=mouse_pos,
            card_x=160,
            card_w=960,
            row_h=46,
        )
        draw_map_trait_hint(router.screen, router.font_tiny, active_map, y=328)

        entries = get_solo_entries(router)
        router._button_rects = []
        btn_w, btn_h = 740, 82
        start_y = 362
        accents = ((90, 238, 152), (255, 138, 72))
        for idx, (lbl, desc, _) in enumerate(entries):
            rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * 98, btn_w, btn_h)
            router._button_rects.append(rect)
            draw_animated_button(
                router.screen,
                router._hover_scales,
                router.font_btn,
                router.font_tiny,
                idx,
                rect,
                lbl,
                idx == router.selected,
                sublabel=desc,
                accent=accents[idx % len(accents)],
            )
