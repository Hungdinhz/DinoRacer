"""
Progression & Info Screens - Các màn hình tiến trình & hướng dẫn:
- Thành tựu (22 thành tựu, phân trang 8 thẻ/trang)
- Thống kê kỷ lục & lịch sử chơi
- Hướng dẫn điều khiển & 9 loại vật phẩm (bố cục 2 cột)
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from config.campaign import TOTAL_CAMPAIGN_STARS
from src.core.i18n import t
from src.core.resources import get_item_sprite
from src.core.storage import get_profile
from src.gameplay.achievements import get_achievements
from src.ui.widgets import wrap_text_two_lines

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def draw_achievements_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    ach_mgr = get_achievements()
    all_ach = ach_mgr.get_all_achievements()
    title_str = f"{t('ach_title')}  ({ach_mgr.get_unlocked_count()} / {ach_mgr.get_total_count()})"
    title = router.font_sub.render(title_str, True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 82)))

    per_page = 8
    total_pages = max(1, (len(all_ach) + per_page - 1) // per_page)
    router.ach_page = max(0, min(router.ach_page, total_pages - 1))
    page_items = all_ach[router.ach_page * per_page : (router.ach_page + 1) * per_page]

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

        pygame.draw.rect(router.screen, (30, 40, 68) if unlocked else (24, 28, 44), rect, border_radius=14)
        col = item["color"] if unlocked else (85, 90, 115)
        pygame.draw.rect(router.screen, col, rect, 3 if unlocked else 1, border_radius=14)

        pygame.draw.circle(router.screen, col, (rect.x + 48, rect.centery), 28)
        bt = router.font_tiny.render(
            str(item["badge"]), True, (18, 22, 34) if unlocked else (210, 215, 230)
        )
        router.screen.blit(bt, bt.get_rect(center=(rect.x + 48, rect.centery)))

        nm = router.font_small.render(
            item["name"], True, (255, 255, 255) if unlocked else (160, 168, 190)
        )
        ds = router.font_tiny.render(
            item["description"], True, (205, 218, 240) if unlocked else (120, 126, 148)
        )
        st_lbl = t("ach_unlocked") if unlocked else t("ach_locked")
        st_col = (100, 235, 140) if unlocked else (140, 145, 165)
        st = router.font_tiny.render(st_lbl, True, st_col)
        router.screen.blit(nm, (rect.x + 92, rect.y + 18))
        router.screen.blit(ds, (rect.x + 92, rect.y + 48))
        router.screen.blit(st, (rect.right - st.get_width() - 18, rect.y + 18))

    for btn, lbl in [(router.ach_prev_btn, "<"), (router.ach_next_btn, ">")]:
        hov = btn.collidepoint(mouse_pos)
        pygame.draw.rect(router.screen, (65, 80, 125) if hov else (36, 44, 72), btn, border_radius=10)
        pygame.draw.rect(
            router.screen, (255, 215, 70) if hov else (160, 175, 210), btn, 2, border_radius=10
        )
        tx = router.font_btn.render(lbl, True, (255, 255, 255))
        router.screen.blit(tx, tx.get_rect(center=btn.center))

    pg = router.font_small.render(f"{router.ach_page + 1} / {total_pages}", True, (240, 240, 255))
    router.screen.blit(pg, pg.get_rect(center=(gs.SCREEN_WIDTH // 2, gs.SCREEN_HEIGHT - 45)))


def draw_stats_screen(router: "MenuRouter") -> None:
    title = router.font_sub.render(t("stats_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 86)))

    profile = get_profile()
    d = profile.data
    fossils = profile.get_collected_fossils()
    rows = [
        (t("stat_story_stars"), f"{profile.total_campaign_stars()} / {TOTAL_CAMPAIGN_STARS}"),
        (t("stat_bosses_slain"), f"{len(profile.defeated_bosses())} / 6"),
        ("Hóa Thạch Cổ Đại (Thưởng Bộ Biome)", f"{len(fossils)} / 18"),
        (t("stat_classic_best"), str(profile.get_highscore("classic"))),
        (t("stat_endless_best"), str(profile.get_highscore("endless"))),
        (t("stat_time_best"), str(profile.get_highscore("time_attack"))),
        (t("stat_total_games"), str(d.get("total_games", 0))),
        (t("stat_coins"), f"{profile.coins} {t('coins_label')}  |  {profile.gems} {t('gems_label')}"),
    ]
    card = pygame.Rect(gs.SCREEN_WIDTH // 2 - 360, 134, 720, 470)
    pygame.draw.rect(router.screen, (26, 32, 54), card, border_radius=18)
    pygame.draw.rect(router.screen, (255, 205, 80), card, 2, border_radius=18)

    y = card.y + 24
    for label, val in rows:
        pygame.draw.rect(router.screen, (36, 44, 74), (card.x + 28, y, card.width - 56, 44), border_radius=10)
        ls = router.font_small.render(label, True, (220, 228, 245))
        vs = router.font_btn.render(val, True, (255, 220, 95))
        router.screen.blit(ls, (card.x + 48, y + 10))
        router.screen.blit(vs, (card.right - 48 - vs.get_width(), y + 7))
        y += 53


def draw_info_screen(router: "MenuRouter") -> None:
    title = router.font_sub.render(t("info_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 78)))

    card = pygame.Rect(gs.SCREEN_WIDTH // 2 - 540, 120, 1080, 492)
    pygame.draw.rect(router.screen, (26, 32, 54), card, border_radius=18)
    pygame.draw.rect(router.screen, (255, 205, 80), card, 2, border_radius=18)

    ctrl1 = router.font_tiny.render(t("info_controls"), True, (130, 235, 175))
    ctrl2 = router.font_tiny.render(t("info_pvp"), True, (130, 210, 255))
    router.screen.blit(ctrl1, (card.x + 28, card.y + 18))
    router.screen.blit(ctrl2, (card.x + 28, card.y + 44))
    pygame.draw.line(router.screen, (80, 95, 135), (card.x + 24, card.y + 76), (card.right - 24, card.y + 76), 2)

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
        ("energy_orb", t("item_energy_desc")),
        ("fever_star", t("item_fever_desc")),
        ("heart", t("item_heart_desc")),
    ]
    col_w = (card.width - 64) // 2
    for idx, (key, desc) in enumerate(items_info):
        col = idx // 6
        row = idx % 6
        ix = card.x + 26 + col * (col_w + 16)
        iy = card.y + 88 + row * 65
        box = pygame.Rect(ix, iy, col_w, 57)
        pygame.draw.rect(router.screen, (34, 42, 72), box, border_radius=10)
        icon = get_item_sprite(key)
        if icon is not None:
            sm = pygame.transform.smoothscale(icon, (36, 36))
            router.screen.blit(sm, (ix + 10, iy + 10))
        l1, l2 = wrap_text_two_lines(router.font_tiny, desc, col_w - 64)
        s1 = router.font_tiny.render(l1, True, (238, 242, 255))
        router.screen.blit(s1, (ix + 54, iy + (18 if not l2 else 8)))
        if l2:
            s2 = router.font_tiny.render(l2, True, (205, 218, 240))
            router.screen.blit(s2, (ix + 54, iy + 30))
