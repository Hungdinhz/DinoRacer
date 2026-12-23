"""
Workshop Screen (Xưởng Nâng Cấp v3.0 Chuyên Nghiệp):
- Thanh Header hiển thị Tổng Lực Chiến (Power Rating), tiến độ X/60 cấp, Xu & Gem.
- 3 Tab phân nhánh rõ ràng: Chiến Đấu | Sinh Tồn & Cơ Động | Kho Báu & Di Vật.
- Lưới 2×2 thẻ nâng cấp sắc nét kèm icon pixel-art 36×36, 5 pip cấp độ & huy hiệu Lv.5.
- Bảng Inspector bên phải so sánh trực tiếp Hiện tại -> Kế tiếp, xem trước Mốc Đặc Quyền Lv.5 và nút NÂNG CẤP!
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from config.upgrades import (
    UPGRADE_BY_ID,
    UPGRADE_TABS,
    compute_total_power,
    format_upgrade_stat,
    get_upgrade_cost,
    get_upgrades_by_category,
)
from src.core.resources import get_upgrade_icon, play_sound
from src.core.storage import get_profile

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def draw_workshop_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    profile = get_profile()
    active_tab = getattr(router, "workshop_tab", "combat")
    tab_items = get_upgrades_by_category(active_tab)
    if not tab_items:
        active_tab = "combat"
        router.workshop_tab = active_tab
        tab_items = get_upgrades_by_category(active_tab)

    sel_id = getattr(router, "workshop_selected_id", tab_items[0].id)
    if sel_id not in {u.id for u in tab_items}:
        sel_id = tab_items[0].id
        router.workshop_selected_id = sel_id
    sel_spec = UPGRADE_BY_ID[sel_id]

    # 1. Header chuyên nghiệp + Lực Chiến + Tiến độ
    power, cur_lvs, max_lvs = compute_total_power(profile)
    title = router.font_sub.render("XƯỞNG NÂNG CẤP CỔ ĐẠI", True, (255, 215, 78))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 58)))

    # Thanh chỉ số tổng (Lực chiến | Tổng cấp | Bộ Hóa Thạch)
    bar_rect = pygame.Rect(74, 88, 1132, 44)
    pygame.draw.rect(router.screen, (18, 24, 46), bar_rect, border_radius=10)
    pygame.draw.rect(router.screen, (82, 112, 168), bar_rect, 1, border_radius=10)

    pwr_lbl = router.font_small.render(f"LỰC CHIẾN: {power}", True, (95, 242, 178))
    router.screen.blit(pwr_lbl, (bar_rect.x + 18, bar_rect.centery - pwr_lbl.get_height() // 2))

    # Thanh tiến độ nâng cấp X/60
    prog_x = bar_rect.x + 250
    prog_w = 240
    pygame.draw.rect(router.screen, (28, 36, 62), (prog_x, bar_rect.y + 13, prog_w, 18), border_radius=6)
    ratio = cur_lvs / max(1, max_lvs)
    if ratio > 0:
        pygame.draw.rect(router.screen, (255, 206, 68), (prog_x + 2, bar_rect.y + 15, max(6, int((prog_w - 4) * ratio)), 14), border_radius=5)
    pygame.draw.rect(router.screen, (135, 162, 205), (prog_x, bar_rect.y + 13, prog_w, 18), 1, border_radius=6)
    pt = router.font_tiny.render(f"Cấp xưởng: {cur_lvs}/{max_lvs}", True, (240, 246, 255))
    router.screen.blit(pt, (prog_x + prog_w + 14, bar_rect.centery - pt.get_height() // 2))

    fossils_n = len(profile.get_collected_fossils())
    bal_txt = router.font_small.render(
        f"Xu: {profile.coins}   |   Gem: {profile.gems}   |   Hóa Thạch: {fossils_n}/18",
        True,
        (255, 224, 110),
    )
    router.screen.blit(bal_txt, (bar_rect.right - bal_txt.get_width() - 18, bar_rect.centery - bal_txt.get_height() // 2))

    # 2. Thanh 3 Tab Phân Nhánh
    router._option_pills = []
    tab_w, tab_h, tab_gap = 236, 40, 14
    tx0 = 74
    ty = 144
    for idx, (tid, tlabel, tcol) in enumerate(UPGRADE_TABS):
        tr = pygame.Rect(tx0 + idx * (tab_w + tab_gap), ty, tab_w, tab_h)
        is_act = (tid == active_tab)
        hov = tr.collidepoint(mouse_pos)
        bg = (42, 62, 102) if is_act else ((30, 40, 70) if hov else (20, 26, 48))
        pygame.draw.rect(router.screen, bg, tr, border_radius=9)
        pygame.draw.rect(router.screen, tcol if is_act else (86, 106, 148), tr, 2 if is_act else 1, border_radius=9)
        tsurf = router.font_tiny.render(tlabel, True, (255, 248, 220) if is_act else (196, 212, 238))
        router.screen.blit(tsurf, tsurf.get_rect(center=tr.center))
        router._option_pills.append((tr, "workshop_tab", tid))

    # 3. Lưới 2×2 bên trái (4 thẻ lớn sắc nét)
    card_w, card_h = 358, 206
    gap_x, gap_y = 18, 18
    grid_x, grid_y = 74, 198
    router._workshop_card_rects = []

    for idx, spec in enumerate(tab_items):
        col = idx % 2
        row = idx // 2
        cx = grid_x + col * (card_w + gap_x)
        cy = grid_y + row * (card_h + gap_y)
        card = pygame.Rect(cx, cy, card_w, card_h)
        router._workshop_card_rects.append((card, spec.id))

        lv = profile.get_upgrade_level(spec.id)
        cost = get_upgrade_cost(spec.id, lv)
        is_max = cost is None
        is_sel = (spec.id == sel_id)
        hov = card.collidepoint(mouse_pos)

        bg_col = (34, 46, 82) if is_sel else ((28, 36, 66) if hov else (20, 26, 50))
        border_col = spec.accent_color if (is_sel or hov) else (78, 98, 142)
        pygame.draw.rect(router.screen, bg_col, card, border_radius=13)
        pygame.draw.rect(router.screen, border_col, card, 3 if is_sel else 1, border_radius=13)

        # Icon khung vuông pixel-art
        icon_box = pygame.Rect(card.x + 14, card.y + 14, 52, 52)
        pygame.draw.rect(router.screen, (14, 18, 36), icon_box, border_radius=9)
        pygame.draw.rect(router.screen, spec.accent_color, icon_box, 2, border_radius=9)
        ic = get_upgrade_icon(spec.id, (38, 38))
        if ic is not None:
            router.screen.blit(ic, ic.get_rect(center=icon_box.center))

        # Tên + Cấp độ
        nt = router.font_small.render(spec.display_name, True, (255, 248, 232))
        router.screen.blit(nt, (icon_box.right + 12, card.y + 14))
        lv_col = (255, 224, 78) if is_max else spec.accent_color
        lt = router.font_tiny.render(f"Cấp {lv}/{spec.max_level}  •  {format_upgrade_stat(spec, lv)}", True, lv_col)
        router.screen.blit(lt, (icon_box.right + 12, card.y + 42))

        # 5 ô pip mức nâng cấp (Mốc Lv.5 sáng viền vàng kim!)
        pip_w = (card_w - 28 - 4 * 7) // 5
        for k in range(spec.max_level):
            pr = pygame.Rect(card.x + 14 + k * (pip_w + 7), card.y + 78, pip_w, 12)
            filled = k < lv
            p_col = (255, 214, 62) if (filled and k == 4) else (spec.accent_color if filled else (34, 42, 68))
            pygame.draw.rect(router.screen, p_col, pr, border_radius=4)
            if k == 4:
                pygame.draw.rect(router.screen, (255, 226, 118), pr, 1, border_radius=4)

        # Mô tả gọn 1 dòng đo đúng theo chiều rộng pixel (không chạm viền phải!)
        max_desc_w = card_w - 30
        desc_line = spec.desc_short
        while len(desc_line) > 8 and router.font_tiny.size(desc_line)[0] > max_desc_w:
            desc_line = desc_line[:-2].rstrip() + "…"
        ds = router.font_tiny.render(desc_line, True, (200, 214, 240))
        router.screen.blit(ds, (card.x + 14, card.y + 102))

        # Huy hiệu Mốc Lv.5 + Giá
        perk_badge = pygame.Rect(card.x + 14, card.y + 132, card_w - 28, 24)
        pygame.draw.rect(router.screen, (36, 32, 62) if lv >= 5 else (24, 28, 48), perk_badge, border_radius=6)
        p_txt_col = (255, 228, 92) if lv >= 5 else (152, 168, 202)
        p_tag = "MỐC LV.5: ĐÃ MỞ KHÓA!" if lv >= 5 else "Đạt Lv.5 mở Đặc Quyền!"
        router.screen.blit(router.font_tiny.render(p_tag, True, p_txt_col), (perk_badge.x + 10, perk_badge.y + 3))

        # Thanh giá dưới thẻ
        price_str = "ĐÃ TỐI ĐA (MAX)" if is_max else f"Nâng cấp: {cost} Xu"
        price_col = (95, 245, 165) if is_max else ((255, 226, 86) if profile.coins >= cost else (245, 112, 118))
        ps = router.font_tiny.render(price_str, True, price_col)
        router.screen.blit(ps, (card.x + 14, card.bottom - 30))

    # 4. Bảng Inspector Chi Tiết Phải (Selected Upgrade Showcase + Nút NÂNG CẤP lớn!)
    insp = pygame.Rect(grid_x + 2 * card_w + gap_x + 24, 144, 376, 484)
    pygame.draw.rect(router.screen, (18, 24, 48), insp, border_radius=14)
    pygame.draw.rect(router.screen, sel_spec.accent_color, insp, 2, border_radius=14)

    slv = profile.get_upgrade_level(sel_spec.id)
    scost = get_upgrade_cost(sel_spec.id, slv)
    s_is_max = scost is None

    # Icon phóng lớn & Tên
    big_box = pygame.Rect(insp.centerx - 36, insp.y + 20, 72, 72)
    pygame.draw.rect(router.screen, (12, 16, 32), big_box, border_radius=12)
    pygame.draw.rect(router.screen, sel_spec.accent_color, big_box, 2, border_radius=12)
    big_ic = get_upgrade_icon(sel_spec.id, (56, 56))
    if big_ic is not None:
        router.screen.blit(big_ic, big_ic.get_rect(center=big_box.center))

    sname = router.font_btn.render(sel_spec.display_name, True, (255, 242, 175))
    router.screen.blit(sname, sname.get_rect(center=(insp.centerx, insp.y + 114)))
    srank = router.font_tiny.render(f"Cấp hiện tại: {slv} / {sel_spec.max_level}", True, sel_spec.accent_color)
    router.screen.blit(srank, srank.get_rect(center=(insp.centerx, insp.y + 142)))

    # Mô tả đầy đủ (wrap gọn 2-3 dòng)
    words = sel_spec.desc_short.split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if router.font_tiny.size(cand)[0] <= insp.width - 36:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    for i, ln in enumerate(lines[:3]):
        ls = router.font_tiny.render(ln, True, (218, 230, 250))
        router.screen.blit(ls, (insp.x + 18, insp.y + 170 + i * 22))

    # Khung so sánh Hiện tại -> Cấp tiếp theo
    cmp_box = pygame.Rect(insp.x + 18, insp.y + 244, insp.width - 36, 72)
    pygame.draw.rect(router.screen, (26, 34, 62), cmp_box, border_radius=10)
    pygame.draw.rect(router.screen, (92, 118, 168), cmp_box, 1, border_radius=10)
    router.screen.blit(router.font_tiny.render("CHỈ SỐ NÂNG CẤP", True, (162, 186, 224)), (cmp_box.x + 14, cmp_box.y + 10))
    cur_str = format_upgrade_stat(sel_spec, slv)
    if s_is_max:
        val_txt = router.font_small.render(f"{cur_str}  (ĐẠT TỐI ĐA)", True, (95, 245, 165))
    else:
        nxt_str = format_upgrade_stat(sel_spec, slv + 1)
        val_txt = router.font_small.render(f"{cur_str}  ->  {nxt_str}", True, (115, 245, 178))
    router.screen.blit(val_txt, (cmp_box.x + 14, cmp_box.y + 36))

    # Hộp Mốc Đặc Quyền Lv.5
    perk_box = pygame.Rect(insp.x + 18, insp.y + 328, insp.width - 36, 78)
    unlocked_perk = slv >= 5
    pygame.draw.rect(router.screen, (42, 36, 70) if unlocked_perk else (24, 28, 52), perk_box, border_radius=10)
    pygame.draw.rect(router.screen, (255, 215, 72) if unlocked_perk else (92, 104, 140), perk_box, 2 if unlocked_perk else 1, border_radius=10)
    pk_hdr = "ĐẶC QUYỀN LV.5 (ĐÃ KÍCH HOẠT)" if unlocked_perk else "ĐẶC QUYỀN MỐC LV.5 (KHÓA)"
    router.screen.blit(router.font_tiny.render(pk_hdr, True, (255, 222, 82) if unlocked_perk else (175, 186, 215)), (perk_box.x + 12, perk_box.y + 8))
    p_words = sel_spec.perk_lv5.split(" ")
    plines: list[str] = []
    pcur = ""
    for w in p_words:
        cand = f"{pcur} {w}".strip()
        if router.font_tiny.size(cand)[0] <= perk_box.width - 24:
            pcur = cand
        else:
            plines.append(pcur)
            pcur = w
    if pcur:
        plines.append(pcur)
    for i, ln in enumerate(plines[:2]):
        router.screen.blit(router.font_tiny.render(ln, True, (245, 246, 255) if unlocked_perk else (188, 202, 228)), (perk_box.x + 12, perk_box.y + 32 + i * 20))

    # Nút Mua Nâng Cấp Lớn
    buy_btn = pygame.Rect(insp.x + 18, insp.bottom - 64, insp.width - 36, 48)
    router._workshop_buy_rect = buy_btn
    can_buy = (scost is not None) and (profile.coins >= scost)
    bhov = buy_btn.collidepoint(mouse_pos)
    if s_is_max:
        btn_bg, btn_bd, btn_lbl = (34, 88, 66), (95, 245, 165), "ĐÃ ĐẠT CẤP TỐI ĐA"
    elif can_buy:
        btn_bg = (52, 152, 92) if bhov else (40, 128, 78)
        btn_bd = (145, 255, 185)
        btn_lbl = f"NÂNG CẤP NGAY  ({scost} Xu)"
    else:
        btn_bg, btn_bd, btn_lbl = (78, 34, 48), (225, 92, 108), f"CẦN {scost} XU (CHƯA ĐỦ)"
    pygame.draw.rect(router.screen, btn_bg, buy_btn, border_radius=10)
    pygame.draw.rect(router.screen, btn_bd, buy_btn, 2, border_radius=10)
    bt = router.font_small.render(btn_lbl, True, (255, 255, 255))
    router.screen.blit(bt, bt.get_rect(center=buy_btn.center))

    router._button_rects = []


def handle_workshop_click(router: "MenuRouter", click_pos: tuple[int, int]) -> bool:
    for card_rect, uid in getattr(router, "_workshop_card_rects", []):
        if card_rect.collidepoint(click_pos):
            router.workshop_selected_id = uid
            play_sound("menu_click", volume=0.6)
            return True

    buy_rect = getattr(router, "_workshop_buy_rect", None)
    if buy_rect is not None and buy_rect.collidepoint(click_pos):
        uid = getattr(router, "workshop_selected_id", "boss_damage")
        profile = get_profile()
        ok, new_lv = profile.buy_upgrade(uid)
        if ok:
            spec = UPGRADE_BY_ID.get(uid)
            name = spec.display_name if spec else uid
            play_sound("achievement", volume=0.85)
            router._show_toast(f"Đã nâng {name} lên Cấp {new_lv}!")
        else:
            lv = profile.get_upgrade_level(uid)
            cost = get_upgrade_cost(uid, lv)
            if cost is None:
                router._show_toast("Nâng cấp này đã đạt cấp tối đa!")
            else:
                router._show_toast(f"Chưa đủ Xu! Cần {cost} Xu để nâng cấp.")
            play_sound("menu_hover", volume=0.6)
        return True
    return False
