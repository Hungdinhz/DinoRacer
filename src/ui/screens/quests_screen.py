"""
Daily Quests & 7-Day Login Streak Screen - Nhiệm Vụ Ngày, Chuỗi Điểm Danh 7 Ngày và Quà Kim Cương Miễn Phí.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from src.core.i18n import t
from src.core.monetization import get_monetization
from src.core.resources import play_sound
from src.core.storage import get_profile
from src.gameplay.daily_quests import (
    claim_daily_login,
    claim_daily_quest,
    ensure_daily_quests,
    get_login_streak_status,
)

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def draw_quests_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render(t("quests_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 76)))

    quests = ensure_daily_quests()
    streak = get_login_streak_status()
    monet = get_monetization()

    router._quest_claim_rects = []
    # === CỘT TRÁI: 3 NHIỆM VỤ HẰNG NGÀY ===
    left_card = pygame.Rect(58, 126, 560, 512)
    pygame.draw.rect(router.screen, (24, 30, 54), left_card, border_radius=18)
    pygame.draw.rect(router.screen, (95, 215, 255), left_card, 2, border_radius=18)

    lh = router.font_btn.render(t("daily_quests_header"), True, (110, 228, 255))
    router.screen.blit(lh, (left_card.x + 24, left_card.y + 18))

    qy = left_card.y + 66
    for q in quests:
        box = pygame.Rect(left_card.x + 22, qy, left_card.width - 44, 132)
        prog = int(q.get("progress", 0))
        target = max(1, int(q.get("target", 1)))
        done = prog >= target
        claimed = bool(q.get("claimed", False))

        pygame.draw.rect(router.screen, (34, 44, 76) if not claimed else (28, 36, 52), box, border_radius=14)
        pygame.draw.rect(
            router.screen, (90, 235, 145) if (done and not claimed) else (85, 102, 148), box, 2, border_radius=14
        )

        nm = router.font_small.render(t(q["name_key"]), True, (245, 248, 255))
        router.screen.blit(nm, (box.x + 16, box.y + 14))

        rew = router.font_tiny.render(
            f"+{q['reward_coins']} {t('coins_label')}   +{q['reward_gems']} {t('gems_label')}",
            True,
            (255, 222, 95),
        )
        router.screen.blit(rew, (box.x + 16, box.y + 44))

        # Thanh tiến độ
        bar = pygame.Rect(box.x + 16, box.y + 78, 315, 18)
        pygame.draw.rect(router.screen, (20, 24, 42), bar, border_radius=6)
        fill_w = int(bar.width * min(1.0, prog / target))
        if fill_w > 0:
            pygame.draw.rect(
                router.screen, (85, 225, 135) if done else (85, 175, 255), (bar.x, bar.y, fill_w, bar.height), border_radius=6
            )
        pt = router.font_tiny.render(f"{prog} / {target}", True, (235, 242, 255))
        router.screen.blit(pt, (bar.x + 10, bar.y - 1))

        # Nút Nhận Thưởng
        btn = pygame.Rect(box.right - 156, box.y + 62, 140, 44)
        router._quest_claim_rects.append((btn, q["id"], done and not claimed))
        hov = (done and not claimed) and btn.collidepoint(mouse_pos)
        if claimed:
            bcol, blbl = (56, 78, 72), t("quest_claimed")
        elif done:
            bcol = (52, 185, 108) if not hov else (72, 215, 128)
            blbl = t("quest_claim")
        else:
            bcol, blbl = (58, 66, 94), t("quest_in_progress")
        pygame.draw.rect(router.screen, bcol, btn, border_radius=10)
        pygame.draw.rect(router.screen, (255, 255, 255) if (done and not claimed) else (105, 115, 145), btn, 2 if hov else 1, border_radius=10)
        bt = router.font_tiny.render(blbl, True, (255, 255, 255) if not claimed else (165, 195, 180))
        router.screen.blit(bt, bt.get_rect(center=btn.center))
        qy += 146

    # === CỘT PHẢI: ĐIỂM DANH 7 NGÀY + QUÀ KIM CƯƠNG MIỄN PHÍ ===
    right_card = pygame.Rect(646, 126, 576, 512)
    pygame.draw.rect(router.screen, (24, 30, 54), right_card, border_radius=18)
    pygame.draw.rect(router.screen, (255, 205, 75), right_card, 2, border_radius=18)

    rh = router.font_btn.render(t("login_streak_header"), True, (255, 220, 90))
    router.screen.blit(rh, (right_card.x + 24, right_card.y + 18))

    cur_day = int(streak["streak_day"])
    next_day = int(streak["next_day"])
    can_claim = bool(streak["can_claim"])

    # Lưới 6 ô (Ngày 1..6) + Ô lớn Ngày 7 (Quà Mèo Ninja!)
    cell_w, cell_h, gap = 166, 96, 14
    gx0 = right_card.x + 24
    gy0 = right_card.y + 66
    for i, rew in enumerate(streak["rewards"][:6]):
        c, r = i % 3, i // 3
        cr = pygame.Rect(gx0 + c * (cell_w + gap), gy0 + r * (cell_h + gap), cell_w, cell_h)
        day_n = rew["day"]
        is_past = day_n <= cur_day and not (can_claim and cur_day == 7)
        is_today = can_claim and day_n == next_day
        bg = (48, 86, 66) if is_past else ((56, 48, 24) if is_today else (34, 42, 70))
        bd = (95, 235, 145) if is_past else ((255, 220, 75) if is_today else (88, 102, 148))
        pygame.draw.rect(router.screen, bg, cr, border_radius=12)
        pygame.draw.rect(router.screen, bd, cr, 3 if is_today else 1, border_radius=12)

        d_lbl = router.font_small.render(f"{t('day_label')} {day_n}", True, (255, 235, 145) if is_today else (235, 240, 255))
        router.screen.blit(d_lbl, d_lbl.get_rect(center=(cr.centerx, cr.y + 22)))
        c_lbl = router.font_tiny.render(f"+{rew['coins']} {t('coins_label')}", True, (255, 220, 85))
        g_lbl = router.font_tiny.render(f"+{rew['gems']} {t('gems_label')}", True, (115, 235, 255))
        router.screen.blit(c_lbl, c_lbl.get_rect(center=(cr.centerx, cr.y + 52)))
        router.screen.blit(g_lbl, g_lbl.get_rect(center=(cr.centerx, cr.y + 74)))

    # Ô lớn Ngày 7
    rew7 = streak["rewards"][6]
    d7 = pygame.Rect(gx0, gy0 + 2 * (cell_h + gap), 3 * cell_w + 2 * gap, 84)
    is_d7_today = can_claim and next_day == 7
    pygame.draw.rect(router.screen, (66, 36, 86) if is_d7_today else (44, 34, 68), d7, border_radius=14)
    pygame.draw.rect(router.screen, (255, 195, 75), d7, 3 if is_d7_today else 2, border_radius=14)
    d7_t1 = router.font_small.render(f"{t('day_label')} 7  —  {t('day7_grand_prize')}", True, (255, 225, 95))
    d7_t2 = router.font_tiny.render(
        f"+{rew7['coins']} {t('coins_label')}  |  +{rew7['gems']} {t('gems_label')}  |  {t('skin_ninja_cat')}",
        True,
        (240, 245, 255),
    )
    router.screen.blit(d7_t1, d7_t1.get_rect(center=(d7.centerx, d7.y + 28)))
    router.screen.blit(d7_t2, d7_t2.get_rect(center=(d7.centerx, d7.y + 58)))

    # Nút Điểm Danh Hôm Nay
    login_btn = pygame.Rect(gx0, d7.bottom + 18, d7.width, 48)
    router._quest_login_rect = login_btn
    hov_l = can_claim and login_btn.collidepoint(mouse_pos)
    l_col = (52, 185, 108) if can_claim else (58, 72, 76)
    if hov_l:
        l_col = (72, 215, 128)
    pygame.draw.rect(router.screen, l_col, login_btn, border_radius=12)
    pygame.draw.rect(router.screen, (255, 255, 255) if can_claim else (115, 125, 145), login_btn, 2 if hov_l else 1, border_radius=12)
    llbl = f"{t('claim_login_btn')} ({t('day_label')} {next_day})" if can_claim else t("login_claimed_today")
    lt = router.font_small.render(llbl, True, (255, 255, 255))
    router.screen.blit(lt, lt.get_rect(center=login_btn.center))

    # Nút Nhận +10 Kim Cương miễn phí (Rewarded Ad / VIP Instant)
    ad_btn = pygame.Rect(gx0, login_btn.bottom + 12, d7.width, 44)
    router._quest_free_gems_rect = ad_btn
    hov_a = ad_btn.collidepoint(mouse_pos)
    a_col = (68, 145, 235) if not hov_a else (92, 172, 255)
    pygame.draw.rect(router.screen, a_col, ad_btn, border_radius=12)
    pygame.draw.rect(router.screen, (195, 240, 255), ad_btn, 2 if hov_a else 1, border_radius=12)
    albl = t("btn_free_gems_vip") if monet.has_removed_ads() else t("btn_free_gems_ad")
    at = router.font_tiny.render(albl, True, (255, 255, 255))
    router.screen.blit(at, at.get_rect(center=ad_btn.center))


def handle_quests_click(router: "MenuRouter", pos: tuple[int, int]) -> None:
    for btn, qid, claimable in getattr(router, "_quest_claim_rects", []):
        if btn.collidepoint(pos):
            if claimable:
                ok, c, g = claim_daily_quest(qid)
                if ok:
                    play_sound("achievement", volume=0.8)
                    router._show_toast(f"+{c} {t('coins_label')}  +{g} {t('gems_label')}!")
            else:
                play_sound("hit", volume=0.5)
            return

    login_btn = getattr(router, "_quest_login_rect", None)
    if login_btn and login_btn.collidepoint(pos):
        ok, rew = claim_daily_login()
        if ok and rew:
            play_sound("victory", volume=0.8)
            router._show_toast(f"{t('day_label')} {rew['day']}: +{rew['coins']} {t('coins_label')} +{rew['gems']} {t('gems_label')}!")
        else:
            play_sound("hit", volume=0.5)
            router._show_toast(t("login_claimed_today"))
        return

    ad_btn = getattr(router, "_quest_free_gems_rect", None)
    if ad_btn and ad_btn.collidepoint(pos):
        res = get_monetization().show_rewarded_ad("free_gems")
        if res.rewarded:
            get_profile().add_gems(10)
            play_sound("coin", volume=0.85)
            router._show_toast(f"+10 {t('gems_label')}!")
