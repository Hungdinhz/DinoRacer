"""Main Menu Screen - Bố cục 2 cột gọn gàng với nút Cốt Truyện nổi bật + Xưởng Nâng Cấp & Nhiệm Vụ."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from src.core.i18n import t
from src.core.paths import is_web
from src.gameplay.daily_quests import has_claimable_rewards
from src.ui.widgets import draw_animated_button

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def get_main_entries() -> list[tuple[str, str]]:
    items = [
        ("story_campaign", "campaign"),
        ("play_solo", "solo"),
        ("workshop_menu", "workshop"),
        ("daily_quests_menu", "quests"),
        ("skins_shop", "shop"),
        ("pve_ai", "pve"),
        ("pvp_local", "pvp"),
        ("online_lobby", "online"),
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
    router.screen.blit(sh, sh.get_rect(center=(gs.SCREEN_WIDTH // 2 + 4, 84 + bob)))
    router.screen.blit(tt, tt.get_rect(center=(gs.SCREEN_WIDTH // 2, 80 + bob)))

    entries = get_main_entries()
    col_w, btn_h = 344, 48
    gap_x, gap_y = 32, 12
    left_x = gs.SCREEN_WIDTH // 2 - col_w - gap_x // 2
    right_x = gs.SCREEN_WIDTH // 2 + gap_x // 2
    start_y = 148
    quests_ready = has_claimable_rewards()

    router._button_rects = []
    for idx, (label_key, action) in enumerate(entries):
        col = idx % 2
        row = idx // 2
        bx = left_x if col == 0 else right_x
        by = start_y + row * (btn_h + gap_y)
        rect = pygame.Rect(bx, by, col_w, btn_h)
        router._button_rects.append(rect)

        if action == "campaign":
            accent = (85, 240, 145)
        elif action == "workshop":
            accent = (95, 215, 255)
        elif action == "quests":
            accent = (255, 185, 75)
        elif action == "Quit":
            accent = (235, 90, 90)
        else:
            accent = (255, 205, 75)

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
        # Chấm đỏ nhấp nháy báo hiệu có quà Điểm Danh / Nhiệm Vụ ngày chưa nhận!
        if action == "quests" and quests_ready:
            pulse = 7 + int(abs(math.sin(router._anim_time * 5.0)) * 3)
            pygame.draw.circle(router.screen, (255, 65, 78), (rect.right - 16, rect.y + 12), pulse)
            pygame.draw.circle(router.screen, (255, 240, 190), (rect.right - 16, rect.y + 12), pulse, 2)

    hint = router.font_tiny.render(t("menu_hint"), True, (235, 225, 210))
    router.screen.blit(hint, hint.get_rect(center=(gs.SCREEN_WIDTH // 2, gs.SCREEN_HEIGHT - 26)))
