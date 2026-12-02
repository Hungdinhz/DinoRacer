"""
Workshop Screen - Xưởng Nâng Cấp Vĩnh Viễn (6 chỉ số Meta-Progression Lv.0 -> Lv.5 bằng Xu).
Tạo động lực rõ rệt để người chơi cày Xu & quay lại phá đảo các Boss Chương sau!
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from config.upgrades import UPGRADE_CATALOG, get_upgrade_bonus_hearts
from src.core.i18n import t
from src.core.resources import play_sound
from src.core.storage import get_profile
from src.ui.widgets import wrap_text_two_lines

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def _format_current_bonus(spec, level: int) -> str:
    if spec.id == "max_hp":
        hearts = gs.STORY_BASE_MAX_HP + get_upgrade_bonus_hearts(level)
        return f"{t('upg_cur')}: {hearts} HP"
    if spec.id == "coin_magnet":
        return f"{t('upg_cur')}: +{int(level * spec.per_level_value)}px"
    pct = int(round(level * spec.per_level_value * 100))
    return f"{t('upg_cur')}: +{pct}%"


def draw_workshop_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render(t("workshop_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 76)))
    sub = router.font_tiny.render(t("workshop_sub"), True, (195, 215, 245))
    router.screen.blit(sub, sub.get_rect(center=(gs.SCREEN_WIDTH // 2, 110)))

    profile = get_profile()
    router._workshop_rects = []

    card_w, card_h = 374, 224
    gap_x, gap_y = 26, 22
    total_w = 3 * card_w + 2 * gap_x
    x0 = gs.SCREEN_WIDTH // 2 - total_w // 2
    y0 = 144

    for idx, spec in enumerate(UPGRADE_CATALOG):
        col = idx % 3
        row = idx // 3
        cr = pygame.Rect(x0 + col * (card_w + gap_x), y0 + row * (card_h + gap_y), card_w, card_h)
        level = profile.get_upgrade_level(spec.id)
        is_max = level >= spec.max_level
        next_cost = 0 if is_max else int(spec.costs[level])
        can_buy = (not is_max) and (profile.coins >= next_cost)

        pygame.draw.rect(router.screen, (28, 36, 62), cr, border_radius=16)
        pygame.draw.rect(router.screen, spec.accent_color, cr, 2, border_radius=16)

        nm = router.font_btn.render(t(spec.name_key), True, spec.accent_color)
        router.screen.blit(nm, (cr.x + 18, cr.y + 14))

        lv_lbl = router.font_small.render(f"Lv.{level}/{spec.max_level}", True, (255, 230, 120))
        router.screen.blit(lv_lbl, (cr.right - lv_lbl.get_width() - 18, cr.y + 18))

        # 5 thanh cấp độ phát sáng
        pip_w = (card_w - 36 - 4 * 8) // spec.max_level
        for p_i in range(spec.max_level):
            pr = pygame.Rect(cr.x + 18 + p_i * (pip_w + 8), cr.y + 52, pip_w, 12)
            p_col = spec.accent_color if p_i < level else (50, 58, 86)
            pygame.draw.rect(router.screen, p_col, pr, border_radius=4)

        l1, l2 = wrap_text_two_lines(router.font_tiny, t(spec.desc_key), card_w - 36)
        router.screen.blit(router.font_tiny.render(l1, True, (220, 232, 250)), (cr.x + 18, cr.y + 78))
        if l2:
            router.screen.blit(router.font_tiny.render(l2, True, (220, 232, 250)), (cr.x + 18, cr.y + 100))

        cur_txt = router.font_tiny.render(_format_current_bonus(spec, level), True, (130, 240, 180))
        router.screen.blit(cur_txt, (cr.x + 18, cr.y + 130))

        btn = pygame.Rect(cr.x + 18, cr.bottom - 56, cr.width - 36, 42)
        router._workshop_rects.append((btn, spec.id))
        hov = btn.collidepoint(mouse_pos)
        if is_max:
            bcol, blbl = (56, 138, 95), t("upg_maxed")
        elif can_buy:
            bcol = (225, 148, 35) if not hov else (250, 175, 55)
            blbl = f"{t('upg_buy')} ({next_cost} {t('coins_label')})"
        else:
            bcol = (64, 68, 90)
            blbl = f"{next_cost} {t('coins_label')}"
        pygame.draw.rect(router.screen, bcol, btn, border_radius=10)
        pygame.draw.rect(router.screen, (255, 255, 255) if (can_buy or is_max) else (115, 120, 145), btn, 2 if hov else 1, border_radius=10)
        bt = router.font_small.render(blbl, True, (255, 255, 255) if (can_buy or is_max) else (165, 170, 190))
        router.screen.blit(bt, bt.get_rect(center=btn.center))


def handle_workshop_click(router: "MenuRouter", pos: tuple[int, int]) -> None:
    profile = get_profile()
    for btn, upg_id in getattr(router, "_workshop_rects", []):
        if btn.collidepoint(pos):
            ok, new_lv = profile.upgrade_stat(upg_id)
            if ok:
                play_sound("achievement", volume=0.8)
                router._show_toast(f"{t('upg_success')} -> Lv.{new_lv}!")
            else:
                play_sound("hit", volume=0.6)
                router._show_toast(t("not_enough_coins"))
            return
