"""
Shop Screen - Cửa hàng 8 Skin nhân vật phân trang (4 thẻ/trang), xem trước sprite động,
huy hiệu độ hiếm, mô tả kỹ năng bị động, chấm màu trail và mua/trang bị bằng xu.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from config.skins import RARITY_COLORS, SKIN_CATALOG
from src.core.i18n import t
from src.core.resources import get_character_sheet, play_sound
from src.core.storage import get_profile, get_settings
from src.ui.widgets import wrap_text_two_lines

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def activate_shop_skin(router: "MenuRouter", idx: int) -> None:
    if idx < 0 or idx >= len(SKIN_CATALOG):
        return
    skin = SKIN_CATALOG[idx]
    profile = get_profile()
    s = get_settings()
    if skin["id"] in profile.unlocked_skins():
        s.skin_dino = skin["id"]
        s.save()
        play_sound("menu_click", volume=0.75)
        router._show_toast(f"{t(skin['name_key'])}: {t('equipped')}")
    elif profile.unlock_skin(skin["id"], skin["cost"]):
        s.skin_dino = skin["id"]
        s.save()
        play_sound("achievement", volume=0.8)
        router._show_toast(f"{t(skin['name_key'])}: {t('equipped')}")
    else:
        play_sound("hit", volume=0.6)
        router._show_toast(t("not_enough_coins"))


def draw_shop_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render(t("shop_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 78)))

    profile = get_profile()
    cur_skin = get_settings().skin_dino
    unlocked = profile.unlocked_skins()

    per_page = 4
    total_pages = max(1, (len(SKIN_CATALOG) + per_page - 1) // per_page)
    router.shop_page = max(0, min(router.shop_page, total_pages - 1))
    start_idx = router.shop_page * per_page
    page_skins = SKIN_CATALOG[start_idx : start_idx + per_page]

    card_w, card_h = 276, 405
    gap = 22
    total_w = len(page_skins) * card_w + (len(page_skins) - 1) * gap
    start_x = gs.SCREEN_WIDTH // 2 - total_w // 2
    y = 132

    router._shop_rects = []
    for local_i, skin in enumerate(page_skins):
        global_idx = start_idx + local_i
        cx = start_x + local_i * (card_w + gap)
        card = pygame.Rect(cx, y, card_w, card_h)
        is_equipped = skin["id"] == cur_skin
        is_unlocked = skin["id"] in unlocked
        hov = card.collidepoint(mouse_pos) or global_idx == router.selected

        pygame.draw.rect(router.screen, (28, 36, 62), card, border_radius=16)
        border = skin["accent"] if (is_equipped or hov) else (105, 120, 160)
        pygame.draw.rect(router.screen, border, card, 4 if is_equipped else 2, border_radius=16)

        rarity = skin.get("rarity", "common")
        r_col = RARITY_COLORS.get(rarity, (160, 180, 210))
        r_lbl = router.font_tiny.render(t(f"rarity_{rarity}"), True, (18, 22, 34))
        badge_r = pygame.Rect(card.centerx - 58, card.y + 14, 116, 24)
        pygame.draw.rect(router.screen, r_col, badge_r, border_radius=8)
        router.screen.blit(r_lbl, r_lbl.get_rect(center=badge_r.center))

        frames = get_character_sheet(skin["id"], "move", 6, 112, 112)
        if frames:
            f_idx = int(router._anim_time * 8) % len(frames)
            router.screen.blit(frames[f_idx], frames[f_idx].get_rect(center=(card.centerx, card.y + 114)))

        name_surf = router.font_small.render(t(skin["name_key"]), True, (255, 255, 255))
        router.screen.blit(name_surf, name_surf.get_rect(center=(card.centerx, card.y + 194)))

        perk_txt = t(skin.get("perk_key", "perk_dino"))
        line1, line2 = wrap_text_two_lines(router.font_tiny, perk_txt, card_w - 28)
        p1 = router.font_tiny.render(line1, True, (145, 232, 200))
        router.screen.blit(p1, p1.get_rect(center=(card.centerx, card.y + 226)))
        if line2:
            p2 = router.font_tiny.render(line2, True, (145, 232, 200))
            router.screen.blit(p2, p2.get_rect(center=(card.centerx, card.y + 248)))

        trail_cols = skin.get("trail_colors", [skin["accent"]])[:3]
        dot_start_x = card.centerx - (len(trail_cols) - 1) * 12
        for ti, tc in enumerate(trail_cols):
            pygame.draw.circle(router.screen, tc, (dot_start_x + ti * 24, card.y + 276), 5)

        price_str = t("free") if skin["cost"] == 0 else f"{skin['cost']} {t('coins_label')}"
        p_surf = router.font_small.render(price_str, True, (255, 220, 95))
        router.screen.blit(p_surf, p_surf.get_rect(center=(card.centerx, card.y + 308)))

        btn = pygame.Rect(card.x + 26, card.bottom - 62, card_w - 52, 44)
        router._shop_rects.append((btn, global_idx))
        if is_equipped:
            b_col, b_lbl = (55, 165, 100), t("equipped")
        elif is_unlocked:
            b_col, b_lbl = (65, 130, 215), t("select_skin")
        else:
            b_col, b_lbl = (210, 140, 35), f"{t('buy_skin')} ({skin['cost']})"
        pygame.draw.rect(router.screen, b_col, btn, border_radius=10)
        pygame.draw.rect(
            router.screen, (255, 255, 255), btn, 2 if btn.collidepoint(mouse_pos) else 1, border_radius=10
        )
        bt = router.font_small.render(b_lbl, True, (255, 255, 255))
        router.screen.blit(bt, bt.get_rect(center=btn.center))

    if total_pages > 1:
        for btn, lbl in [(router.shop_prev_btn, "<"), (router.shop_next_btn, ">")]:
            hov = btn.collidepoint(mouse_pos)
            pygame.draw.rect(router.screen, (65, 80, 125) if hov else (36, 44, 72), btn, border_radius=10)
            pygame.draw.rect(
                router.screen, (255, 215, 70) if hov else (160, 175, 210), btn, 2, border_radius=10
            )
            tx = router.font_btn.render(lbl, True, (255, 255, 255))
            router.screen.blit(tx, tx.get_rect(center=btn.center))
        pg = router.font_small.render(f"{router.shop_page + 1} / {total_pages}", True, (240, 240, 255))
        router.screen.blit(pg, pg.get_rect(center=(gs.SCREEN_WIDTH // 2, router.shop_prev_btn.centery)))
