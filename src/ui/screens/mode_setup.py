"""
Mode Setup Screens (1-Lane Mario Platformer Unified):
- Solo Mode (Độ khó + Bản đồ/Auto-Cycle + Classic / Time Attack / Endless)
- PvE 1-Lane Setup (Độ khó Bot + Số lượng Bot + Chế độ Race/Boss Co-op + Bản đồ)
- PvP 1-Lane Setup (Độ khó + Bản đồ + Local 2P chung bàn phím)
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


def get_solo_entries() -> list[tuple[str, str, str]]:
    return [
        ("mode_classic", "mode_classic_desc", "Classic"),
        ("mode_time_attack", "mode_time_attack_desc", "Time Attack"),
        ("mode_endless", "mode_endless_desc", "Endless"),
    ]


def draw_solo_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render(t("solo_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 74)))

    router._option_pills = []
    s = get_settings()
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        t("set_difficulty"),
        "difficulty",
        [("easy", t("diff_easy")), ("normal", t("diff_normal")), ("hard", t("diff_hard"))],
        s.difficulty,
        y=132,
        mouse_pos=mouse_pos,
        card_x=160,
        card_w=960,
        row_h=48,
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
        y=194,
        mouse_pos=mouse_pos,
        card_x=160,
        card_w=960,
        row_h=48,
    )
    draw_map_trait_hint(router.screen, router.font_tiny, s.selected_map, y=262)

    entries = get_solo_entries()
    router._button_rects = []
    btn_w, btn_h = 720, 76
    start_y = 294
    for idx, (lk, dk, _) in enumerate(entries):
        rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * 92, btn_w, btn_h)
        router._button_rects.append(rect)
        draw_animated_button(
            router.screen,
            router._hover_scales,
            router.font_btn,
            router.font_tiny,
            idx,
            rect,
            t(lk),
            idx == router.selected,
            sublabel=t(dk),
        )


def draw_pve_setup_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render("PvE — 1 Lane Cùng Bot AI", True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 74)))

    s = get_settings()
    active_map = "valley" if s.selected_map == "cycle" else s.selected_map
    bot_count_val = str(getattr(router, "selected_bot_count", 2))
    pve_mode_val = getattr(router, "selected_pve_mode", "race")
    router._option_pills = []
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Chế độ PvE",
        "pve_mode",
        [("race", "Đua về đích"), ("boss", "Boss Co-op")],
        pve_mode_val,
        y=118,
        mouse_pos=mouse_pos,
    )
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Số lượng Bot",
        "bot_count",
        [("1", "1 Bot"), ("2", "2 Bots"), ("3", "3 Bots")],
        bot_count_val,
        y=180,
        mouse_pos=mouse_pos,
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
        y=242,
        mouse_pos=mouse_pos,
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
        y=304,
        mouse_pos=mouse_pos,
    )
    draw_map_trait_hint(router.screen, router.font_tiny, active_map, y=374)

    hint = router.font_tiny.render(
        "Tất cả nhân vật đi chung 1 màn hình (đi xuyên nhau, Bot mờ ~60% kèm nhãn [BOT])",
        True,
        (165, 225, 255),
    )
    router.screen.blit(hint, hint.get_rect(center=(gs.SCREEN_WIDTH // 2, 412)))

    start_rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - 220, 444, 440, 62)
    router._button_rects = [start_rect]
    draw_animated_button(
        router.screen,
        router._hover_scales,
        router.font_btn,
        router.font_tiny,
        0,
        start_rect,
        t("start_match"),
        True,
        accent=(90, 235, 140),
    )


def draw_pvp_setup_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render("PvP — 1 Lane Đối Kháng", True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 82)))

    s = get_settings()
    active_map = "valley" if s.selected_map == "cycle" else s.selected_map
    router._option_pills = []
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        t("set_difficulty"),
        "difficulty",
        [("easy", t("diff_easy")), ("normal", t("diff_normal")), ("hard", t("diff_hard"))],
        s.difficulty,
        y=152,
        mouse_pos=mouse_pos,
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
        y=222,
        mouse_pos=mouse_pos,
    )
    draw_map_trait_hint(router.screen, router.font_tiny, active_map, y=296)

    ctrl = router.font_small.render(
        "P1: Mũi tên / Space / T / Q   |   P2: WASD / F / E   (Chém kiếm & Dẫm đầu cướp 5 Xu!)",
        True,
        (150, 220, 255),
    )
    router.screen.blit(ctrl, ctrl.get_rect(center=(gs.SCREEN_WIDTH // 2, 356)))

    start_rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - 220, 418, 440, 64)
    router._button_rects = [start_rect]
    draw_animated_button(
        router.screen,
        router._hover_scales,
        router.font_btn,
        router.font_tiny,
        0,
        start_rect,
        t("start_match"),
        True,
        accent=(90, 235, 140),
    )
