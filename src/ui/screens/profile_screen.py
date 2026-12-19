"""
Profile & Rename Screen (STATE_PROFILE):
- Accessible from the circular Avatar button (default: Slime King head) right next to Settings.
- Shows current name, Gem balance, rename count, selectable Avatar grid (all skins), and 'Đổi tên' button.
- Rename Modal Dialog supports full Vietnamese input via `pygame.TEXTINPUT`, live char counter (N/16),
  live validation hints, clear cost notice ('Lần đầu miễn phí!' or 'Chi phí: 50 GEM'), and atomic DB/Server submit.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from config.skins import SKIN_CATALOG
from src.core.name_validator import NAME_MAX_LEN, format_name_error_vi, normalize_and_validate_name
from src.core.resources import get_avatar_head_surface, play_sound
from src.core.storage import get_profile
from src.core.utils import get_overlay_surface

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def open_rename_modal(router: "MenuRouter") -> None:
    profile = get_profile()
    router.profile_rename_open = True
    router.profile_name_input = profile.player_name
    router.profile_error_msg = ""
    router.profile_ok_msg = ""
    try:
        pygame.key.start_text_input()
    except Exception:
        pass


def close_rename_modal(router: "MenuRouter") -> None:
    router.profile_rename_open = False
    router.profile_error_msg = ""
    try:
        pygame.key.stop_text_input()
    except Exception:
        pass


def submit_rename(router: "MenuRouter") -> bool:
    profile = get_profile()
    res = profile.rename_offline_via_db(router.profile_name_input)
    if res.get("ok"):
        router.profile_error_msg = ""
        router.profile_ok_msg = f"Đã đổi tên thành: {res['name']}"
        close_rename_modal(router)
        router._show_toast(router.profile_ok_msg)
        play_sound("achievement", volume=0.7)
        return True
    router.profile_error_msg = res.get("message") or format_name_error_vi(res.get("error", ""))
    play_sound("hit", volume=0.5)
    return False


def handle_profile_event(router: "MenuRouter", event: pygame.event.Event) -> bool:
    """Handle keyboard/TEXTINPUT events while rename modal is open."""
    if not getattr(router, "profile_rename_open", False):
        return False

    if event.type == pygame.TEXTINPUT:
        txt = event.text
        if txt and len(router.profile_name_input) + len(txt) <= NAME_MAX_LEN + 4:
            router.profile_name_input += txt
            router.profile_error_msg = ""
        return True

    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_ESCAPE:
            close_rename_modal(router)
            play_sound("menu_click", volume=0.5)
            return True
        if event.key == pygame.K_BACKSPACE:
            router.profile_name_input = router.profile_name_input[:-1]
            router.profile_error_msg = ""
            return True
        if event.key == pygame.K_RETURN:
            submit_rename(router)
            return True
        return True

    return False


def handle_profile_click(router: "MenuRouter", click_pos: tuple[int, int]) -> bool:
    if getattr(router, "profile_rename_open", False):
        if router._profile_confirm_rect.collidepoint(click_pos):
            submit_rename(router)
            return True
        if router._profile_cancel_rect.collidepoint(click_pos):
            close_rename_modal(router)
            play_sound("menu_click", volume=0.6)
            return True
        return True

    if router._profile_rename_btn.collidepoint(click_pos):
        open_rename_modal(router)
        play_sound("menu_click", volume=0.65)
        return True

    profile = get_profile()
    for rect, skin_id in router._profile_avatar_rects:
        if rect.collidepoint(click_pos):
            profile.avatar_id = skin_id
            play_sound("menu_click", volume=0.65)
            router._show_toast(f"Đã chọn ảnh đại diện: {skin_id}")
            return True

    return False


def draw_profile_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    profile = get_profile()
    title = router.font_sub.render("HỒ SƠ NGƯỜI CHƠI", True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 82)))

    card = pygame.Rect(gs.SCREEN_WIDTH // 2 - 420, 126, 840, 490)
    pygame.draw.rect(router.screen, (24, 30, 54), card, border_radius=18)
    pygame.draw.rect(router.screen, (95, 215, 225), card, 2, border_radius=18)

    # Large circular avatar preview (default Slime King head)
    av_center = (card.x + 130, card.y + 120)
    pygame.draw.circle(router.screen, (36, 48, 84), av_center, 66)
    big_head = get_avatar_head_surface(profile.avatar_id, 118)
    router.screen.blit(big_head, big_head.get_rect(center=av_center))
    pygame.draw.circle(router.screen, (255, 220, 75), av_center, 66, 3)

    # Player Info
    name_txt = router.font_sub.render(profile.player_name, True, (255, 244, 175))
    router.screen.blit(name_txt, (card.x + 230, card.y + 52))

    cost = 0 if profile.name_change_count == 0 else gs.NAME_CHANGE_GEM_COST
    cost_label = "Lần đổi tên đầu: MIỄN PHÍ!" if cost == 0 else f"Lần đổi tên kế tiếp: {cost} GEM"
    gem_line = router.font_small.render(f"GEM hiện có: {profile.gems}   |   Đã đổi tên: {profile.name_change_count} lần", True, (135, 238, 255))
    cost_line = router.font_small.render(cost_label, True, (95, 245, 155) if cost == 0 else (255, 205, 90))
    id_line = router.font_tiny.render(f"ID: {profile.player_id}", True, (150, 165, 200))
    router.screen.blit(gem_line, (card.x + 230, card.y + 104))
    router.screen.blit(cost_line, (card.x + 230, card.y + 136))
    router.screen.blit(id_line, (card.x + 230, card.y + 168))

    # Rename button
    rbtn = pygame.Rect(card.right - 220, card.y + 58, 186, 50)
    router._profile_rename_btn = rbtn
    hov = rbtn.collidepoint(mouse_pos)
    pygame.draw.rect(router.screen, (52, 168, 110) if hov else (38, 132, 88), rbtn, border_radius=12)
    pygame.draw.rect(router.screen, (255, 225, 95) if hov else (130, 245, 175), rbtn, 2, border_radius=12)
    rt = router.font_btn.render("Đổi tên", True, (255, 255, 255))
    router.screen.blit(rt, rt.get_rect(center=rbtn.center))

    # Avatar picker grid
    sec = router.font_small.render("Chọn ảnh đại diện (Avatar):", True, (225, 232, 250))
    router.screen.blit(sec, (card.x + 42, card.y + 224))
    router._profile_avatar_rects = []
    cols = 5
    cell = 86
    gap_x = 58
    gap_y = 26
    start_x = card.x + 76
    start_y = card.y + 266
    for idx, skin in enumerate(SKIN_CATALOG):
        sid = skin["id"]
        c = idx % cols
        r = idx // cols
        cx = start_x + c * (cell + gap_x) + cell // 2
        cy = start_y + r * (cell + gap_y) + cell // 2
        rect = pygame.Rect(cx - 38, cy - 38, 76, 76)
        router._profile_avatar_rects.append((rect, sid))
        is_sel = (profile.avatar_id == sid)
        av_hov = rect.collidepoint(mouse_pos)
        pygame.draw.circle(router.screen, (44, 58, 96) if (is_sel or av_hov) else (28, 36, 66), (cx, cy), 38)
        hs = get_avatar_head_surface(sid, 64)
        router.screen.blit(hs, hs.get_rect(center=(cx, cy)))
        border = (255, 220, 70) if is_sel else ((140, 225, 255) if av_hov else (85, 100, 145))
        pygame.draw.circle(router.screen, border, (cx, cy), 38, 3 if is_sel else 2)
        lbl = router.font_tiny.render(sid[:10], True, (255, 235, 145) if is_sel else (195, 205, 230))
        router.screen.blit(lbl, lbl.get_rect(center=(cx, cy + 50)))

    # Modal Rename Dialog
    if getattr(router, "profile_rename_open", False):
        router.screen.blit(get_overlay_surface(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, (8, 10, 20, 195)), (0, 0))
        modal = pygame.Rect(gs.SCREEN_WIDTH // 2 - 280, gs.SCREEN_HEIGHT // 2 - 155, 560, 310)
        pygame.draw.rect(router.screen, (26, 32, 58), modal, border_radius=16)
        pygame.draw.rect(router.screen, (255, 215, 75), modal, 3, border_radius=16)

        mt = router.font_sub.render("ĐỔI TÊN NHÂN VẬT", True, (255, 225, 95))
        router.screen.blit(mt, mt.get_rect(center=(modal.centerx, modal.y + 42)))

        c_txt = "Lần đầu MIỄN PHÍ!" if cost == 0 else f"Chi phí: {cost} GEM (hiện có {profile.gems} GEM)"
        cs = router.font_small.render(c_txt, True, (95, 245, 155) if cost == 0 else (255, 205, 90))
        router.screen.blit(cs, cs.get_rect(center=(modal.centerx, modal.y + 82)))

        # Text Input Box
        box = pygame.Rect(modal.x + 44, modal.y + 112, modal.w - 88, 52)
        pygame.draw.rect(router.screen, (14, 18, 34), box, border_radius=10)
        pygame.draw.rect(router.screen, (115, 225, 255), box, 2, border_radius=10)
        cur_val = router.profile_name_input
        caret = "|" if int(router._anim_time * 2.5) % 2 == 0 else ""
        inp_surf = router.font_btn.render(cur_val + caret, True, (255, 255, 255))
        router.screen.blit(inp_surf, (box.x + 14, box.centery - inp_surf.get_height() // 2))

        cnt_col = (255, 95, 95) if len(cur_val.strip()) > NAME_MAX_LEN else (180, 200, 230)
        cnt_surf = router.font_tiny.render(f"{len(cur_val.strip())}/{NAME_MAX_LEN}", True, cnt_col)
        router.screen.blit(cnt_surf, (box.right - cnt_surf.get_width() - 10, box.bottom + 6))

        # Validation / Server Error Message
        err_msg = router.profile_error_msg
        if not err_msg and cur_val:
            ok, _, code = normalize_and_validate_name(cur_val)
            if not ok:
                err_msg = format_name_error_vi(code)
        if err_msg:
            es = router.font_tiny.render(err_msg, True, (255, 105, 105))
            router.screen.blit(es, (modal.x + 44, box.bottom + 6))

        # Confirm / Cancel Buttons
        router._profile_confirm_rect = pygame.Rect(modal.centerx - 190, modal.bottom - 72, 175, 48)
        router._profile_cancel_rect = pygame.Rect(modal.centerx + 15, modal.bottom - 72, 175, 48)
        for rect, lbl, base_col in (
            (router._profile_confirm_rect, "Xác nhận", (45, 165, 100)),
            (router._profile_cancel_rect, "Hủy", (155, 62, 72)),
        ):
            bhov = rect.collidepoint(mouse_pos)
            pygame.draw.rect(router.screen, tuple(min(255, c + 24) for c in base_col) if bhov else base_col, rect, border_radius=10)
            pygame.draw.rect(router.screen, (255, 225, 100) if bhov else (200, 210, 235), rect, 2, border_radius=10)
            ls = router.font_btn.render(lbl, True, (255, 255, 255))
            router.screen.blit(ls, ls.get_rect(center=rect.center))
