"""Main Menu Screen - Bố cục 2 cột gọn gàng + tiêu đề chuyển động nhẹ."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from src.core.i18n import t
from src.core.paths import is_web
from src.ui.widgets import draw_animated_button

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def get_main_entries() -> list[tuple[str, str]]:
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


def draw_main_screen(router: "MenuRouter") -> None:
    title_str = t("app_title")
    bob = int(math.sin(router._anim_time * 2.5) * 4)
    sh = router.font_title.render(title_str, True, (18, 10, 28))
    tt = router.font_title.render(title_str, True, (255, 215, 75))
    router.screen.blit(sh, sh.get_rect(center=(gs.SCREEN_WIDTH // 2 + 4, 86 + bob)))
    router.screen.blit(tt, tt.get_rect(center=(gs.SCREEN_WIDTH // 2, 82 + bob)))

    entries = get_main_entries()
    col_w, btn_h = 330, 56
    gap_x, gap_y = 32, 16
    left_x = gs.SCREEN_WIDTH // 2 - col_w - gap_x // 2
    right_x = gs.SCREEN_WIDTH // 2 + gap_x // 2
    start_y = 164

    router._button_rects = []
    for idx, (label_key, action) in enumerate(entries):
        col = idx % 2
        row = idx // 2
        bx = left_x if col == 0 else right_x
        by = start_y + row * (btn_h + gap_y)
        rect = pygame.Rect(bx, by, col_w, btn_h)
        router._button_rects.append(rect)
        accent = (235, 90, 90) if action == "Quit" else ((90, 225, 130) if idx == 0 else (255, 205, 75))
        draw_animated_button(
            router.screen,
            router._hover_scales,
            router.font_btn,
            router.font_tiny,
            idx,
            rect,
            t(label_key),
            idx == router.selected,
            accent=accent,
        )

    hint = router.font_tiny.render(t("menu_hint"), True, (235, 225, 210))
    router.screen.blit(hint, hint.get_rect(center=(gs.SCREEN_WIDTH // 2, gs.SCREEN_HEIGHT - 28)))
