"""
Campaign Screen - Bản Đồ Thế Giới Cốt Truyện 6 Chương × 3 Màn = 18 Màn + 6 Trận Đấu Boss + Boss Rush!
Hỗ trợ nút bật/tắt nhanh chế độ Dev Unlock (F9 hoặc click) để test bất kỳ màn/Boss nào ngay lập tức.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import pygame

import config.settings as gs
from config.campaign import CHAPTERS, get_boss_spec, get_stage
from config.maps import get_map_config
from src.core.i18n import t
from src.core.resources import get_boss_sheet, play_sound
from src.core.storage import get_profile, get_settings
from src.ui.overlays import OverlayRenderer
from src.ui.widgets import wrap_text_two_lines

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def _format_objective(stage) -> str:
    if stage.objective_type == "score":
        return f"{t('obj_score')}: {stage.target_value} {t('score')} + {t('story_finish_gate')}"
    if stage.objective_type == "distance":
        return f"{t('obj_distance')}: {stage.target_value}m"
    if stage.objective_type == "collect_coins":
        return f"{t('obj_coins')}: {stage.target_value}"
    if stage.objective_type == "fever_trigger":
        return f"{t('obj_fever')}: {stage.target_value}x"
    if stage.objective_type == "boss" and stage.boss_id:
        bspec = get_boss_spec(stage.boss_id)
        return f"BOSS: {t(bspec.name_key)} ({bspec.max_hp} HP)"
    return ""


def draw_campaign_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    profile = get_profile()
    settings = get_settings()

    total_stars = profile.total_campaign_stars()
    title_str = f"{t('campaign_title')}   ({total_stars} / 54)"
    title = router.font_sub.render(title_str, True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 74)))
    OverlayRenderer.draw_star(
        router.screen,
        gs.SCREEN_WIDTH // 2 + title.get_width() // 2 + 18,
        74,
        12,
        filled=True,
    )

    # 6 Tab Chọn Chương ở hàng trên
    router._campaign_chapter_rects = []
    tab_w, tab_h, tab_gap = 186, 44, 12
    total_tab_w = len(CHAPTERS) * tab_w + (len(CHAPTERS) - 1) * tab_gap
    tab_x0 = gs.SCREEN_WIDTH // 2 - total_tab_w // 2
    tab_y = 112

    for idx, ch in enumerate(CHAPTERS):
        tr = pygame.Rect(tab_x0 + idx * (tab_w + tab_gap), tab_y, tab_w, tab_h)
        router._campaign_chapter_rects.append((tr, idx))
        is_sel = idx == router.campaign_chapter
        ch_unlocked = profile.is_stage_unlocked(ch.stage_ids[0])
        hov = tr.collidepoint(mouse_pos)
        bg = (48, 62, 104) if is_sel else ((34, 42, 72) if ch_unlocked else (24, 26, 40))
        border = ch.accent_color if is_sel else ((155, 175, 220) if hov else (80, 92, 130))
        pygame.draw.rect(router.screen, bg, tr, border_radius=10)
        pygame.draw.rect(router.screen, border, tr, 3 if is_sel else 1, border_radius=10)

        ch_stars = sum(profile.get_stage_stars(sid) for sid in ch.stage_ids)
        lbl = f"{t('ch_short')} {ch.number} ({ch_stars}/9)"
        col_txt = (255, 235, 135) if is_sel else ((230, 238, 255) if ch_unlocked else (130, 136, 160))
        ts = router.font_tiny.render(lbl, True, col_txt)
        router.screen.blit(ts, ts.get_rect(center=tr.center))

    # Thẻ thông tin Chương hiện tại + Ảnh Boss Cuối Chương
    ch = CHAPTERS[router.campaign_chapter]
    map_cfg = get_map_config(ch.map_id)
    bspec = get_boss_spec(ch.boss_id)

    banner = pygame.Rect(74, 170, gs.SCREEN_WIDTH - 148, 108)
    pygame.draw.rect(router.screen, (24, 30, 54), banner, border_radius=16)
    pygame.draw.rect(router.screen, ch.accent_color, banner, 2, border_radius=16)

    ch_title = router.font_btn.render(
        f"{t('ch_short')} {ch.number}: {t(ch.title_key)}  —  {t(map_cfg.name_key)}",
        True,
        ch.accent_color,
    )
    ch_sub = router.font_small.render(t(ch.subtitle_key), True, (220, 230, 250))
    ch_trait = router.font_tiny.render(t(map_cfg.env_trait_key), True, (150, 232, 200))
    router.screen.blit(ch_title, (banner.x + 24, banner.y + 14))
    router.screen.blit(ch_sub, (banner.x + 24, banner.y + 46))
    router.screen.blit(ch_trait, (banner.x + 24, banner.y + 76))

    # Preview Boss bên phải banner
    boss_frames = get_boss_sheet(ch.boss_id, False, 86, 86)
    if boss_frames:
        f_idx = int(router._anim_time * 5) % len(boss_frames)
        router.screen.blit(boss_frames[f_idx], (banner.right - 108, banner.y + 11))
    b_tag = router.font_tiny.render(f"BOSS: {t(bspec.name_key)}", True, (255, 165, 120))
    router.screen.blit(b_tag, (banner.right - 122 - b_tag.get_width(), banner.y + 44))

    # 3 Thẻ Màn Chơi (X-1, X-2, X-3 BOSS) nối nhau bằng đường dẫn
    router._campaign_stage_rects = []
    card_w, card_h, gap = 352, 268, 38
    total_w = 3 * card_w + 2 * gap
    x0 = gs.SCREEN_WIDTH // 2 - total_w // 2
    card_y = 298

    # Vẽ đường nối giữa 3 màn
    line_y = card_y + card_h // 2
    pygame.draw.line(router.screen, ch.accent_color, (x0 + card_w, line_y), (x0 + card_w + gap, line_y), 4)
    pygame.draw.line(
        router.screen, ch.accent_color, (x0 + 2 * card_w + gap, line_y), (x0 + 2 * card_w + 2 * gap, line_y), 4
    )

    for i, sid in enumerate(ch.stage_ids):
        st = get_stage(sid)
        cr = pygame.Rect(x0 + i * (card_w + gap), card_y, card_w, card_h)
        unlocked = profile.is_stage_unlocked(sid)
        stars = profile.get_stage_stars(sid)
        is_boss = st.boss_id is not None
        hov = unlocked and cr.collidepoint(mouse_pos)
        router._campaign_stage_rects.append((cr, sid, unlocked))

        bg = (40, 26, 46) if is_boss else (28, 36, 62)
        if not unlocked:
            bg = (22, 24, 38)
        elif hov:
            bg = tuple(min(255, c + 16) for c in bg)
        border = (255, 95, 110) if is_boss else ch.accent_color
        if not unlocked:
            border = (78, 84, 110)
        pygame.draw.rect(router.screen, bg, cr, border_radius=16)
        pygame.draw.rect(router.screen, border, cr, 3 if (hov or is_boss) else 2, border_radius=16)

        # Header badge
        badge_txt = f"BOSS  {sid}" if is_boss else f"{t('story_stage_short')} {sid}"
        badge_col = (235, 70, 88) if is_boss else ch.accent_color
        b_rect = pygame.Rect(cr.x + 16, cr.y + 14, 116, 26)
        pygame.draw.rect(router.screen, badge_col if unlocked else (70, 74, 96), b_rect, border_radius=8)
        bsurf = router.font_tiny.render(badge_txt, True, (18, 20, 32) if unlocked else (175, 180, 200))
        router.screen.blit(bsurf, bsurf.get_rect(center=b_rect.center))

        # 3 ngôi sao góc trên phải
        for s_i in range(3):
            OverlayRenderer.draw_star(
                router.screen, cr.right - 74 + s_i * 26, cr.y + 27, 10, filled=(s_i < stars)
            )

        # Tên màn & Mục tiêu
        nm = router.font_small.render(
            t(st.name_key), True, (255, 255, 255) if unlocked else (140, 145, 168)
        )
        router.screen.blit(nm, (cr.x + 18, cr.y + 52))

        obj_l1, obj_l2 = wrap_text_two_lines(router.font_tiny, _format_objective(st), card_w - 36)
        router.screen.blit(
            router.font_tiny.render(obj_l1, True, (190, 225, 255) if unlocked else (115, 120, 142)),
            (cr.x + 18, cr.y + 84),
        )
        if obj_l2:
            router.screen.blit(
                router.font_tiny.render(obj_l2, True, (190, 225, 255) if unlocked else (115, 120, 142)),
                (cr.x + 18, cr.y + 106),
            )

        # Phần thưởng
        rew_txt = f"+{st.reward_coins} {t('coins_label')}   +{st.reward_gems} {t('gems_label')}"
        router.screen.blit(
            router.font_tiny.render(rew_txt, True, (255, 220, 95) if unlocked else (120, 122, 138)),
            (cr.x + 18, cr.y + 140),
        )
        if st.unlock_skin_id:
            sp_lbl = router.font_tiny.render(t("story_final_reward_hint"), True, (255, 185, 230))
            router.screen.blit(sp_lbl, (cr.x + 18, cr.y + 166))

        # Nút Chơi / Khóa ở đáy thẻ
        btn = pygame.Rect(cr.x + 22, cr.bottom - 56, cr.width - 44, 42)
        if unlocked:
            bcol = (225, 72, 90) if is_boss else (48, 168, 102)
            if hov:
                bcol = tuple(min(255, c + 24) for c in bcol)
            blbl = t("story_fight_boss") if is_boss else (t("story_replay") if stars > 0 else t("story_play"))
        else:
            bcol = (58, 62, 84)
            blbl = t("story_locked")
        pygame.draw.rect(router.screen, bcol, btn, border_radius=10)
        pygame.draw.rect(router.screen, (255, 255, 255) if unlocked else (105, 110, 135), btn, 2 if hov else 1, border_radius=10)
        bt = router.font_small.render(blbl, True, (255, 255, 255) if unlocked else (165, 170, 190))
        router.screen.blit(bt, bt.get_rect(center=btn.center))

    # Hàng nút chức năng dưới cùng: Boss Rush & Dev Unlock Toggle (F9)
    rush_unlocked = profile.is_story_cleared() or settings.dev_unlock_all
    rush_rect = pygame.Rect(74, 594, 340, 48)
    router._campaign_boss_rush_rect = rush_rect
    hov_r = rush_unlocked and rush_rect.collidepoint(mouse_pos)
    r_col = (195, 70, 165) if rush_unlocked else (54, 58, 78)
    if hov_r:
        r_col = tuple(min(255, c + 26) for c in r_col)
    pygame.draw.rect(router.screen, r_col, rush_rect, border_radius=12)
    pygame.draw.rect(router.screen, (255, 215, 95) if rush_unlocked else (100, 105, 130), rush_rect, 2, border_radius=12)
    rlbl = t("boss_rush_btn") if rush_unlocked else t("boss_rush_locked")
    rt = router.font_small.render(rlbl, True, (255, 255, 255) if rush_unlocked else (155, 160, 185))
    router.screen.blit(rt, rt.get_rect(center=rush_rect.center))

    dev_rect = pygame.Rect(gs.SCREEN_WIDTH - 414, 594, 340, 48)
    router._campaign_dev_rect = dev_rect
    hov_d = dev_rect.collidepoint(mouse_pos)
    d_col = (50, 155, 105) if settings.dev_unlock_all else (46, 54, 86)
    if hov_d:
        d_col = tuple(min(255, c + 24) for c in d_col)
    pygame.draw.rect(router.screen, d_col, dev_rect, border_radius=12)
    pygame.draw.rect(router.screen, (255, 215, 85) if settings.dev_unlock_all else (120, 135, 175), dev_rect, 2, border_radius=12)
    dev_lbl = f"F9 {t('set_dev_unlock')}: {t('on') if settings.dev_unlock_all else t('off')}"
    dt_surf = router.font_tiny.render(dev_lbl, True, (255, 255, 255))
    router.screen.blit(dt_surf, dt_surf.get_rect(center=dev_rect.center))


def handle_campaign_click(router: "MenuRouter", pos: tuple[int, int]) -> Optional[str]:
    for tr, idx in getattr(router, "_campaign_chapter_rects", []):
        if tr.collidepoint(pos):
            router.campaign_chapter = idx
            play_sound("menu_click", volume=0.65)
            return None

    for cr, sid, unlocked in getattr(router, "_campaign_stage_rects", []):
        if cr.collidepoint(pos):
            if unlocked:
                play_sound("menu_click", volume=0.75)
                return f"Story:{sid}"
            play_sound("hit", volume=0.55)
            router._show_toast(t("story_clear_prev_toast"))
            return None

    dev_rect = getattr(router, "_campaign_dev_rect", None)
    if dev_rect and dev_rect.collidepoint(pos):
        s = get_settings()
        s.dev_unlock_all = not s.dev_unlock_all
        s.save()
        play_sound("menu_click", volume=0.7)
        router._show_toast(f"{t('set_dev_unlock')}: {t('on') if s.dev_unlock_all else t('off')}")
        return None

    rush_rect = getattr(router, "_campaign_boss_rush_rect", None)
    if rush_rect and rush_rect.collidepoint(pos):
        if get_profile().is_story_cleared() or get_settings().dev_unlock_all:
            play_sound("menu_click", volume=0.75)
            return "BossRush"
        play_sound("hit", volume=0.55)
        router._show_toast(t("boss_rush_locked"))
    return None
