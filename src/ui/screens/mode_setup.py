"""
Mode Setup Screens - Màn hình thiết lập chế độ chơi:
- Solo Mode (Độ khó + Bản đồ/Auto-Cycle + Classic / Time Attack / Endless)
- PVE Setup (Loại AI + Độ khó AI + Độ khó game + 2 làn Giống/Khác + Bản đồ)
- PVP Setup (Độ khó game + 2 làn Giống/Khác + Bản đồ)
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
        t("solo_style_label"),
        "solo_style",
        [("platformer", t("style_platformer")), ("runner", t("style_runner"))],
        s.solo_style,
        y=104,
        mouse_pos=mouse_pos,
        card_x=160,
        card_w=960,
        row_h=44,
    )
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        t("set_difficulty"),
        "difficulty",
        [("easy", t("diff_easy")), ("normal", t("diff_normal")), ("hard", t("diff_hard"))],
        s.difficulty,
        y=156,
        mouse_pos=mouse_pos,
        card_x=160,
        card_w=960,
        row_h=44,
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
        y=208,
        mouse_pos=mouse_pos,
        card_x=160,
        card_w=960,
        row_h=44,
    )
    draw_map_trait_hint(router.screen, router.font_tiny, s.selected_map, y=268)

    entries = get_solo_entries()
    router._button_rects = []
    btn_w, btn_h = 720, 74
    start_y = 294
    for idx, (lk, dk, _) in enumerate(entries):
        rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * 88, btn_w, btn_h)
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
    title = router.font_sub.render(t("select_ai_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 74)))

    s = get_settings()
    active_map = "valley" if s.selected_map == "cycle" else s.selected_map
    router._option_pills = []
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        t("ai_opponent_label"),
        "ai_type",
        [("neat", t("ai_neat")), ("supervised", t("ai_supervised")), ("hybrid", t("ai_hybrid"))],
        router.selected_ai_type,
        y=112,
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
        y=170,
        mouse_pos=mouse_pos,
    )
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        t("set_difficulty"),
        "difficulty",
        [("easy", t("diff_easy")), ("normal", t("diff_normal")), ("hard", t("diff_hard"))],
        s.difficulty,
        y=228,
        mouse_pos=mouse_pos,
    )
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        t("lane_sync_label"),
        "lane_sync",
        [("same", t("lane_same")), ("different", t("lane_diff"))],
        s.lane_sync,
        y=286,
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
        y=344,
        mouse_pos=mouse_pos,
    )
    draw_map_trait_hint(router.screen, router.font_tiny, active_map, y=412)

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
    title = router.font_sub.render(t("pvp_setup_title"), True, (255, 215, 80))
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
        y=142,
        mouse_pos=mouse_pos,
    )
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        t("lane_sync_label"),
        "lane_sync",
        [("same", t("lane_same")), ("different", t("lane_diff"))],
        s.lane_sync,
        y=208,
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
        y=274,
        mouse_pos=mouse_pos,
    )
    draw_map_trait_hint(router.screen, router.font_tiny, active_map, y=344)

    ctrl = router.font_small.render(t("info_pvp"), True, (150, 220, 255))
    router.screen.blit(ctrl, ctrl.get_rect(center=(gs.SCREEN_WIDTH // 2, 382)))

    start_rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - 220, 428, 440, 64)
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
