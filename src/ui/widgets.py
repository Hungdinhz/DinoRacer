"""
Shared UI Widgets - Các thành phần giao diện dùng chung cho toàn bộ màn hình Menu:
- Nút bấm có hiệu ứng phóng nhẹ khi hover/chọn
- Hàng nút chọn dạng pill (độ khó, loại AI, bản đồ, 2 làn giống/khác nhau)
- Dòng gợi ý đặc tính bản đồ
- Thanh trên cùng (Xu, Back, Info, Settings) & Toast thông báo
"""
from __future__ import annotations

from typing import Optional

import pygame

import config.settings as gs
from config.maps import MAP_ORDER, get_map_config
from src.core.i18n import t
from src.core.resources import get_item_sprite
from src.core.storage import get_profile
from src.core.utils import get_overlay_surface


def wrap_text_two_lines(font: pygame.font.Font, text: str, max_width: int) -> tuple[str, str]:
    """Ngắt chuỗi văn bản thành tối đa 2 dòng vừa với chiều rộng khung (giữ đúng thứ tự từ)."""
    line1, line2 = "", ""
    for word in text.split(" "):
        cand = (line1 + " " + word).strip()
        if not line2 and font.size(cand)[0] <= max_width:
            line1 = cand
        else:
            line2 = (line2 + " " + word).strip()
    return line1, line2


def get_map_options(include_cycle: bool = False) -> list[tuple[str, str]]:
    opts = [(mid, t(get_map_config(mid).name_key)) for mid in MAP_ORDER]
    if include_cycle:
        opts.append(("cycle", t("map_cycle")))
    return opts


def draw_map_trait_hint(
    screen: pygame.Surface,
    font_tiny: pygame.font.Font,
    map_val: str,
    y: int,
) -> None:
    if map_val == "cycle":
        txt_str = t("map_cycle_trait")
        col = (255, 220, 95)
    else:
        cfg = get_map_config(map_val)
        txt_str = f"{t(cfg.name_key)}: {t(cfg.env_trait_key)}"
        col = cfg.accent_color
    surf = font_tiny.render(txt_str, True, col)
    screen.blit(surf, surf.get_rect(center=(gs.SCREEN_WIDTH // 2, y)))


def draw_animated_button(
    screen: pygame.Surface,
    hover_scales: dict[int, float],
    font_btn: pygame.font.Font,
    font_tiny: pygame.font.Font,
    idx: int,
    rect: pygame.Rect,
    label: str,
    is_selected: bool,
    accent: tuple[int, int, int] = (255, 200, 70),
    sublabel: str = "",
) -> None:
    target = 1.04 if is_selected else 1.0
    cur = hover_scales.get(idx, 1.0)
    cur += (target - cur) * 0.25
    hover_scales[idx] = cur

    w = int(rect.width * cur)
    h = int(rect.height * cur)
    draw_rect = pygame.Rect(rect.centerx - w // 2, rect.centery - h // 2, w, h)

    bg_col = (54, 68, 112) if is_selected else (28, 34, 58)
    border_col = accent if is_selected else (115, 130, 175)
    pygame.draw.rect(screen, bg_col, draw_rect, border_radius=14)
    pygame.draw.rect(screen, border_col, draw_rect, 3 if is_selected else 2, border_radius=14)

    txt = font_btn.render(label, True, (255, 235, 130) if is_selected else (240, 244, 255))
    if sublabel:
        screen.blit(txt, txt.get_rect(center=(draw_rect.centerx, draw_rect.centery - 11)))
        st = font_tiny.render(sublabel, True, (190, 205, 230))
        screen.blit(st, st.get_rect(center=(draw_rect.centerx, draw_rect.centery + 15)))
    else:
        screen.blit(txt, txt.get_rect(center=draw_rect.center))


def draw_pill_row(
    screen: pygame.Surface,
    font_small: pygame.font.Font,
    font_tiny: pygame.font.Font,
    option_pills: list[tuple[pygame.Rect, str, str]],
    label: str,
    group: str,
    options: list[tuple[str, str]],
    active_val: str,
    y: int,
    mouse_pos: tuple[int, int],
    card_x: int = 160,
    card_w: int = 960,
    row_h: int = 50,
) -> None:
    row_rect = pygame.Rect(card_x, y, card_w, row_h)
    pygame.draw.rect(screen, (28, 36, 62), row_rect, border_radius=12)
    pygame.draw.rect(screen, (88, 105, 150), row_rect, 1, border_radius=12)

    lbl = font_small.render(label, True, (220, 230, 250))
    screen.blit(lbl, (row_rect.x + 18, row_rect.centery - lbl.get_height() // 2))

    label_space = min(230, max(145, lbl.get_width() + 36))
    right_area_x = row_rect.x + label_space
    right_area_w = row_rect.right - right_area_x - 14
    gap = 8
    pill_w = (right_area_w - gap * (len(options) - 1)) // max(1, len(options))
    for i, (val, text) in enumerate(options):
        pr = pygame.Rect(right_area_x + i * (pill_w + gap), row_rect.y + 7, pill_w, row_h - 14)
        option_pills.append((pr, group, val))
        is_active = val == active_val
        hov = pr.collidepoint(mouse_pos)
        if is_active:
            fill = (55, 170, 105)
            border = (255, 225, 95)
        elif hov:
            fill = (60, 76, 122)
            border = (195, 210, 245)
        else:
            fill = (38, 48, 80)
            border = (100, 118, 165)
        pygame.draw.rect(screen, fill, pr, border_radius=9)
        pygame.draw.rect(screen, border, pr, 2 if is_active else 1, border_radius=9)
        ts = font_tiny.render(text, True, (255, 255, 255))
        screen.blit(ts, ts.get_rect(center=pr.center))


def draw_top_bar(
    screen: pygame.Surface,
    is_main_state: bool,
    mouse_pos: tuple[int, int],
    back_btn: pygame.Rect,
    info_btn: pygame.Rect,
    gear_btn: pygame.Rect,
    info_icon: Optional[pygame.Surface],
    gear_icon: Optional[pygame.Surface],
    font_small: pygame.font.Font,
    font_btn: pygame.font.Font,
    avatar_btn: Optional[pygame.Rect] = None,
) -> None:
    profile = get_profile()
    coin_x = 22 if is_main_state else 178
    bar_y, bar_h = 10, 36
    coin_txt = font_small.render(f"{profile.coins}", True, (255, 225, 100))
    coin_w = max(112, coin_txt.get_width() + 48)
    pygame.draw.rect(screen, (18, 22, 42), (coin_x, bar_y, coin_w, bar_h), border_radius=9)
    pygame.draw.rect(screen, (255, 215, 70), (coin_x, bar_y, coin_w, bar_h), 2, border_radius=9)
    coin_icon = get_item_sprite("coin")
    if coin_icon is not None:
        icon_sm = pygame.transform.scale(coin_icon, (20, 20))
        screen.blit(icon_sm, (coin_x + 10, bar_y + 8))
    screen.blit(coin_txt, (coin_x + 36, bar_y + (bar_h - coin_txt.get_height()) // 2))

    # Huy hiệu Kim Cương (Gems) ngay cạnh Xu — chỉ icon + số siêu gọn!
    gem_x = coin_x + coin_w + 10
    gem_txt = font_small.render(f"{profile.gems}", True, (130, 238, 255))
    gem_w = max(98, gem_txt.get_width() + 46)
    pygame.draw.rect(screen, (18, 24, 46), (gem_x, bar_y, gem_w, bar_h), border_radius=9)
    pygame.draw.rect(screen, (95, 225, 255), (gem_x, bar_y, gem_w, bar_h), 2, border_radius=9)
    gx, gy = gem_x + 18, bar_y + bar_h // 2
    pygame.draw.polygon(screen, (85, 225, 255), [(gx, gy - 8), (gx + 8, gy), (gx, gy + 8), (gx - 8, gy)])
    pygame.draw.polygon(screen, (225, 250, 255), [(gx, gy - 8), (gx + 8, gy), (gx, gy + 8), (gx - 8, gy)], 2)
    screen.blit(gem_txt, (gem_x + 34, bar_y + (bar_h - gem_txt.get_height()) // 2))

    if not is_main_state:
        hov = back_btn.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (65, 80, 125) if hov else (38, 46, 76), back_btn, border_radius=10)
        pygame.draw.rect(screen, (255, 215, 70) if hov else (175, 190, 225), back_btn, 2, border_radius=10)
        bt = font_small.render(f"< {t('back')}", True, (255, 255, 255))
        screen.blit(bt, bt.get_rect(center=back_btn.center))

    # Nút ảnh đại diện tròn (Slime King mặc định) đặt cạnh nút Info & Cài đặt!
    if avatar_btn is not None:
        from src.core.resources import get_avatar_head_surface

        av_hov = avatar_btn.collidepoint(mouse_pos)
        r = min(avatar_btn.w, avatar_btn.h) // 2
        pygame.draw.circle(screen, (36, 46, 78) if av_hov else (24, 30, 56), avatar_btn.center, r)
        head = get_avatar_head_surface(profile.avatar_id, max(24, r * 2 - 4))
        screen.blit(head, head.get_rect(center=avatar_btn.center))
        pygame.draw.circle(
            screen,
            (255, 220, 75) if av_hov else (110, 225, 200),
            avatar_btn.center,
            r,
            3 if av_hov else 2,
        )

    for rect, icon, fallback_txt in [
        (info_btn, info_icon, "?"),
        (gear_btn, gear_icon, "*"),
    ]:
        hov = rect.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (65, 80, 125) if hov else (34, 42, 72), rect, border_radius=12)
        pygame.draw.rect(screen, (255, 215, 70) if hov else (190, 200, 230), rect, 2, border_radius=12)
        if icon is not None:
            screen.blit(icon, icon.get_rect(center=rect.center))
        else:
            ft = font_btn.render(fallback_txt, True, (255, 220, 90))
            screen.blit(ft, ft.get_rect(center=rect.center))


def draw_status_toast(screen: pygame.Surface, font_small: pygame.font.Font, message: str) -> None:
    if not message:
        return
    st_surf = font_small.render(message, True, (255, 235, 110))
    bg = get_overlay_surface(st_surf.get_width() + 44, 44, (18, 26, 48, 230))
    bx = gs.SCREEN_WIDTH // 2 - bg.get_width() // 2
    by = gs.SCREEN_HEIGHT - 134
    screen.blit(bg, (bx, by))
    pygame.draw.rect(screen, (255, 215, 70), (bx, by, bg.get_width(), 44), 2, border_radius=12)
    screen.blit(st_surf, (gs.SCREEN_WIDTH // 2 - st_surf.get_width() // 2, by + 9))
