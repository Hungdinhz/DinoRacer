"""
Shop Screen - Cửa hàng 10 Hero/Skin phân trang (4 thẻ/trang), hiển thị Kỹ Năng Chủ Động (Active Skill),
chỉ số thụ động, mua bằng Xu hoặc Kim Cương, và Dải Gói Thương Mại (Starter Pack / Remove Ads / Thunder Bundle).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from config.skins import RARITY_COLORS, SKIN_CATALOG
from config.upgrades import STORE_PACKS
from src.core.i18n import t
from src.core.monetization import get_monetization
from src.core.resources import get_character_sheet, play_sound
from src.core.storage import get_profile, get_settings
from src.core.utils import get_cached_font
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
        return

    # Skin mở khóa bằng Phá Đảo 6-3 (hoặc mua sớm bằng Kim Cương)
    if skin.get("unlock_source") == "story_clear":
        gem_cost = int(skin.get("cost_gems", 0))
        if gem_cost > 0 and profile.unlock_skin_with_gems(skin["id"], gem_cost):
            s.skin_dino = skin["id"]
            s.save()
            play_sound("achievement", volume=0.85)
            router._show_toast(f"{t(skin['name_key'])}: {t('equipped')}")
        else:
            play_sound("hit", volume=0.6)
            router._show_toast(t("story_clear_unlock_hint"))
        return

    # Thử mua bằng Xu trước, nếu không đủ Xu thì thử bằng Kim Cương (nếu có giá Gem)
    if profile.unlock_skin(skin["id"], int(skin.get("cost", 0))):
        s.skin_dino = skin["id"]
        s.save()
        play_sound("achievement", volume=0.8)
        router._show_toast(f"{t(skin['name_key'])}: {t('equipped')}")
    elif int(skin.get("cost_gems", 0)) > 0 and profile.unlock_skin_with_gems(skin["id"], int(skin["cost_gems"])):
        s.skin_dino = skin["id"]
        s.save()
        play_sound("achievement", volume=0.8)
        router._show_toast(f"{t(skin['name_key'])}: {t('equipped')}")
    else:
        play_sound("hit", volume=0.6)
        router._show_toast(t("not_enough_coins"))


def handle_shop_pack_click(router: "MenuRouter", pos: tuple[int, int]) -> bool:
    for rect, pack_id in getattr(router, "_shop_pack_rects", []):
        if rect.collidepoint(pos):
            res = get_monetization().purchase_pack(pack_id)
            if res.success:
                play_sound("victory", volume=0.85)
                router._show_toast(t("pack_purchase_ok"))
            else:
                play_sound("hit", volume=0.55)
                router._show_toast(t(res.message_key))
            return True
    return False


def draw_shop_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render(t("shop_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 74)))

    profile = get_profile()
    monet = get_monetization()
    cur_skin = get_settings().skin_dino
    unlocked = profile.unlocked_skins()

    per_page = 4
    total_pages = max(1, (len(SKIN_CATALOG) + per_page - 1) // per_page)
    router.shop_page = max(0, min(router.shop_page, total_pages - 1))
    start_idx = router.shop_page * per_page
    page_skins = SKIN_CATALOG[start_idx : start_idx + per_page]

    card_w, card_h = 278, 418
    gap = 20
    total_w = len(page_skins) * card_w + (len(page_skins) - 1) * gap
    start_x = gs.SCREEN_WIDTH // 2 - total_w // 2
    y = 112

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
        badge_r = pygame.Rect(card.centerx - 62, card.y + 10, 124, 22)
        pygame.draw.rect(router.screen, r_col, badge_r, border_radius=8)
        router.screen.blit(r_lbl, r_lbl.get_rect(center=badge_r.center))

        frames = get_character_sheet(skin["id"], "move", 6, 98, 98)
        if frames:
            f_idx = int(router._anim_time * 8) % len(frames)
            router.screen.blit(frames[f_idx], frames[f_idx].get_rect(center=(card.centerx, card.y + 92)))

        name_surf = router.font_small.render(t(skin["name_key"]), True, (255, 255, 255))
        router.screen.blit(name_surf, name_surf.get_rect(center=(card.centerx, card.y + 156)))

        # Khung Kỹ Năng Chủ Động (Active Skill Q/E) nổi bật
        sk_col = skin.get("skill_color", skin["accent"])
        sk_box = pygame.Rect(card.x + 12, card.y + 174, card_w - 24, 72)
        pygame.draw.rect(router.screen, (20, 26, 48), sk_box, border_radius=10)
        pygame.draw.rect(router.screen, sk_col, sk_box, 1, border_radius=10)
        sk_name = router.font_tiny.render(
            f"[Q] {t(skin.get('skill_name_key', 'skill_primal_roar'))}", True, sk_col
        )
        router.screen.blit(sk_name, sk_name.get_rect(center=(sk_box.centerx, sk_box.y + 15)))
        sl1, sl2 = wrap_text_two_lines(
            router.font_tiny, t(skin.get("skill_desc_key", "skill_primal_roar_desc")), sk_box.width - 14
        )
        router.screen.blit(
            router.font_tiny.render(sl1, True, (225, 236, 255)),
            router.font_tiny.render(sl1, True, (225, 236, 255)).get_rect(center=(sk_box.centerx, sk_box.y + 38)),
        )
        if sl2:
            s2_surf = router.font_tiny.render(sl2, True, (205, 222, 245))
            router.screen.blit(s2_surf, s2_surf.get_rect(center=(sk_box.centerx, sk_box.y + 57)))

        # Chỉ số thụ động
        perk_txt = t(skin.get("perk_key", "perk_dino"))
        pl1, pl2 = wrap_text_two_lines(router.font_tiny, perk_txt, card_w - 24)
        p1 = router.font_tiny.render(pl1, True, (145, 232, 200))
        router.screen.blit(p1, p1.get_rect(center=(card.centerx, card.y + 266)))
        if pl2:
            p2 = router.font_tiny.render(pl2, True, (145, 232, 200))
            router.screen.blit(p2, p2.get_rect(center=(card.centerx, card.y + 286)))

        # Giá Xu / Gem hoặc Story Clear
        if skin.get("unlock_source") == "story_clear":
            price_str = f"{t('story_clear_badge')} / {skin['cost_gems']} {t('gems_label')}"
            p_col = (255, 165, 225)
        elif skin["cost"] == 0:
            price_str = t("free")
            p_col = (120, 240, 165)
        elif skin.get("cost_gems", 0) > 0:
            price_str = f"{skin['cost']} {t('coins_label')}  |  {skin['cost_gems']} {t('gems_label')}"
            p_col = (255, 220, 95)
        else:
            price_str = f"{skin['cost']} {t('coins_label')}"
            p_col = (255, 220, 95)
        p_surf = router.font_tiny.render(price_str, True, p_col)
        router.screen.blit(p_surf, p_surf.get_rect(center=(card.centerx, card.y + 322)))

        btn = pygame.Rect(card.x + 22, card.bottom - 56, card_w - 44, 42)
        router._shop_rects.append((btn, global_idx))
        if is_equipped:
            b_col, b_lbl = (55, 165, 100), t("equipped")
        elif is_unlocked:
            b_col, b_lbl = (65, 130, 215), t("select_skin")
        elif skin.get("unlock_source") == "story_clear":
            b_col, b_lbl = (175, 65, 145), f"{t('buy_skin')} ({skin['cost_gems']} GEM)"
        else:
            b_col, b_lbl = (210, 140, 35), f"{t('buy_skin')} ({skin['cost']})"
        pygame.draw.rect(router.screen, b_col, btn, border_radius=10)
        pygame.draw.rect(
            router.screen, (255, 255, 255), btn, 2 if btn.collidepoint(mouse_pos) else 1, border_radius=10
        )
        bt = router.font_small.render(b_lbl, True, (255, 255, 255))
        router.screen.blit(bt, bt.get_rect(center=btn.center))

    # Thanh phân trang (4 thẻ/trang -> 3 trang cho 10 Heroes)
    if total_pages > 1:
        router.shop_prev_btn.y = 544
        router.shop_next_btn.y = 544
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

    # Dải Gói Thương Mại Hybrid Casual ở đáy (Sandbox Offline sẵn sàng gắn Store SDK)
    router._shop_pack_rects = []
    pack_desc_font = get_cached_font("vn", 14)
    pw, ph, pgap = 380, 62, 16
    px0 = gs.SCREEN_WIDTH // 2 - (len(STORE_PACKS) * pw + (len(STORE_PACKS) - 1) * pgap) // 2
    py = 602
    for idx, pack in enumerate(STORE_PACKS):
        pr = pygame.Rect(px0 + idx * (pw + pgap), py, pw, ph)
        owned = monet.is_pack_purchased(pack.id)
        hov = (not owned) and pr.collidepoint(mouse_pos)
        router._shop_pack_rects.append((pr, pack.id))
        bg = (38, 64, 54) if owned else ((44, 52, 84) if hov else (26, 32, 56))
        pygame.draw.rect(router.screen, bg, pr, border_radius=12)
        pygame.draw.rect(router.screen, (95, 225, 145) if owned else pack.accent_color, pr, 2, border_radius=12)

        t1 = router.font_small.render(t(pack.name_key), True, pack.accent_color if not owned else (130, 235, 165))
        t2 = pack_desc_font.render(t(pack.desc_key), True, (215, 225, 245))
        router.screen.blit(t1, (pr.x + 14, pr.y + 8))
        router.screen.blit(t2, (pr.x + 14, pr.y + 36))

        price_pill = pygame.Rect(pr.right - 84, pr.y + 14, 74, 34)
        pygame.draw.rect(
            router.screen, (52, 130, 88) if owned else pack.accent_color, price_pill, border_radius=8
        )
        plbl = t("pack_owned") if owned else pack.price_display
        pt = router.font_tiny.render(plbl, True, (255, 255, 255) if owned else (20, 18, 28))
        router.screen.blit(pt, pt.get_rect(center=price_pill.center))
