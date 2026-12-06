"""
Campaign Screen (v2 — 60 Stages S-Curve Visual Map)
Bản đồ thế giới 6 Chương × 10 Màn = 60 Màn (180 Sao), thiết kế tối giản chữ, giàu biểu tượng vector:
- 6 tab Chương gọn gàng (C1..C6)
- Lộ trình 10 nút chữ S trực quan (1->5 hàng trên, 6->10 hàng dưới), KHÔNG chữ dài trong nút!
- 12 biểu tượng vector riêng biệt cho 12 kiểu chơi (tuyệt đối không dùng emoji lỗi font)
- 1 thanh chi tiết duy nhất ở đáy hiển thị thông tin màn đang chọn + nút [CHƠI] lớn!
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING, Optional

import pygame

import config.settings as gs
from config.campaign import (
    ARCHETYPE_COLORS,
    CHAPTERS,
    STAGES_PER_CHAPTER,
    TOTAL_CAMPAIGN_STARS,
    StageConfig,
    get_boss_spec,
    get_stage,
)
from config.maps import get_map_config
from src.core.i18n import t
from src.core.resources import get_boss_sheet, get_item_sprite, load_image, play_sound
from src.core.storage import get_profile, get_settings
from src.core.utils import get_cached_font
from src.ui.overlays import OverlayRenderer

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter

_bg_preview_cache: dict[str, pygame.Surface] = {}


def _get_chapter_panel_bg(map_id: str, w: int, h: int, radius: int = 18) -> Optional[pygame.Surface]:
    key = f"{map_id}_{w}x{h}_r{radius}"
    if key not in _bg_preview_cache:
        cfg = get_map_config(map_id)
        rel = cfg.bg_far_path or "maps/valley/bg_1.png"
        img = load_image(rel, (w, h))
        if img is not None:
            surf = pygame.Surface((w, h), pygame.SRCALPHA)
            surf.blit(img, (0, 0))
            # Làm tối dịu để 10 nút lộ trình & đường nối nổi bật 100%
            tint = pygame.Surface((w, h), pygame.SRCALPHA)
            tint.fill((12, 16, 32, 184))
            surf.blit(tint, (0, 0))
            # Cắt bo tròn 4 góc trùng khớp border_radius của khung panel
            mask = pygame.Surface((w, h), pygame.SRCALPHA)
            mask.fill((0, 0, 0, 0))
            pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w, h), border_radius=radius)
            surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            _bg_preview_cache[key] = surf
        else:
            return None
    return _bg_preview_cache[key]


def _draw_archetype_icon(
    screen: pygame.Surface,
    archetype: str,
    cx: int,
    cy: int,
    color: tuple[int, int, int],
    locked: bool = False,
    scale: float = 1.0,
) -> None:
    """Vẽ biểu tượng vector sắc nét cho từng trong 12 kiểu chơi (hoặc ổ khóa nếu chưa mở)."""
    s = scale
    col = (128, 134, 156) if locked else color
    hi = (168, 174, 195) if locked else (255, 250, 232)

    if locked:
        # Ổ khóa gọn gàng
        bw, bh = int(20 * s), int(15 * s)
        pygame.draw.arc(
            screen, col,
            (cx - int(7 * s), cy - int(13 * s), int(14 * s), int(14 * s)),
            0.0, math.pi, max(2, int(3 * s)),
        )
        pygame.draw.rect(screen, col, (cx - bw // 2, cy - int(4 * s), bw, bh), border_radius=3)
        pygame.draw.rect(screen, (26, 28, 44), (cx - 2, cy + 1, 4, 6))
        return

    if archetype == "sprint":
        # Cờ đích đường đua
        px = cx - int(8 * s)
        pygame.draw.line(screen, hi, (px, cy + int(13 * s)), (px, cy - int(13 * s)), max(2, int(3 * s)))
        flag = pygame.Rect(px + 2, cy - int(12 * s), int(18 * s), int(12 * s))
        pygame.draw.rect(screen, col, flag)
        sq = max(3, int(6 * s))
        pygame.draw.rect(screen, hi, (flag.x, flag.y, sq, sq))
        pygame.draw.rect(screen, hi, (flag.x + sq * 2, flag.y, max(2, flag.right - (flag.x + sq * 2)), sq))
        pygame.draw.rect(screen, hi, (flag.x + sq, flag.y + sq, sq, max(2, flag.bottom - (flag.y + sq))))

    elif archetype == "coin_rush":
        # Đồng xu bát giác vàng sắc nét
        r = int(13 * s)
        pts = [
            (cx - r // 2, cy - r), (cx + r // 2, cy - r),
            (cx + r, cy - r // 2), (cx + r, cy + r // 2),
            (cx + r // 2, cy + r), (cx - r // 2, cy + r),
            (cx - r, cy + r // 2), (cx - r, cy - r // 2),
        ]
        pygame.draw.polygon(screen, col, pts)
        pygame.draw.polygon(screen, (48, 30, 10), pts, 2)
        pygame.draw.rect(screen, hi, (cx - int(2 * s), cy - int(6 * s), max(3, int(4 * s)), int(12 * s)))

    elif archetype == "sky_raid":
        # Đôi cánh không kích sắc cạnh
        pygame.draw.polygon(screen, col, [
            (cx, cy + int(4 * s)),
            (cx - int(16 * s), cy - int(8 * s)),
            (cx - int(6 * s), cy - int(2 * s)),
            (cx, cy - int(7 * s)),
            (cx + int(6 * s), cy - int(2 * s)),
            (cx + int(16 * s), cy - int(8 * s)),
        ])
        pygame.draw.polygon(screen, hi, [
            (cx, cy + int(1 * s)), (cx - int(7 * s), cy - int(5 * s)), (cx + int(7 * s), cy - int(5 * s))
        ])

    elif archetype == "slash_arena":
        # Thanh kiếm năng lượng nghiêng sắc bén
        r = int(12 * s)
        pygame.draw.line(screen, hi, (cx - r, cy + r), (cx + r, cy - r), max(3, int(4 * s)))
        pygame.draw.polygon(screen, col, [
            (cx + r + 2, cy - r - 2), (cx + r - 7, cy - r + 1), (cx + r - 1, cy - r + 7)
        ])
        pygame.draw.line(screen, col, (cx - int(8 * s), cy + int(2 * s)), (cx - int(2 * s), cy + int(8 * s)), max(3, int(4 * s)))

    elif archetype == "time_rush":
        # Đồng hồ bấm giờ
        r = int(12 * s)
        pygame.draw.rect(screen, hi, (cx - int(4 * s), cy - r - int(4 * s), int(8 * s), int(3 * s)))
        pygame.draw.circle(screen, (22, 30, 50), (cx, cy), r)
        pygame.draw.circle(screen, col, (cx, cy), r, max(2, int(3 * s)))
        pygame.draw.line(screen, hi, (cx, cy), (cx, cy - int(7 * s)), 2)
        pygame.draw.line(screen, col, (cx, cy), (cx + int(6 * s), cy + int(2 * s)), 2)

    elif archetype == "hazard_gauntlet":
        # Tam giác cảnh báo bẫy địa hình
        r = int(13 * s)
        pts = [(cx, cy - r), (cx + r, cy + int(10 * s)), (cx - r, cy + int(10 * s))]
        pygame.draw.polygon(screen, col, pts)
        pygame.draw.polygon(screen, (32, 20, 10), pts, 2)
        pygame.draw.rect(screen, (22, 16, 12), (cx - 2, cy - int(5 * s), 4, int(8 * s)))
        pygame.draw.rect(screen, (22, 16, 12), (cx - 2, cy + int(5 * s), 4, 3))

    elif archetype == "fever_storm":
        # Ngọn lửa FEVER góc cạnh
        pts = [
            (cx, cy - int(14 * s)),
            (cx + int(10 * s), cy - int(1 * s)),
            (cx + int(6 * s), cy + int(12 * s)),
            (cx - int(6 * s), cy + int(12 * s)),
            (cx - int(10 * s), cy - int(1 * s)),
        ]
        pygame.draw.polygon(screen, col, pts)
        inner = [(cx, cy - int(5 * s)), (cx + int(5 * s), cy + int(4 * s)), (cx, cy + int(10 * s)), (cx - int(5 * s), cy + int(4 * s))]
        pygame.draw.polygon(screen, (255, 232, 105), inner)

    elif archetype == "turbo_run":
        # Mũi tên kép Turbo >>
        for dx in (-int(6 * s), int(4 * s)):
            pts = [
                (cx + dx - int(4 * s), cy - int(10 * s)),
                (cx + dx + int(6 * s), cy),
                (cx + dx - int(4 * s), cy + int(10 * s)),
            ]
            pygame.draw.lines(screen, col if dx < 0 else hi, False, pts, max(3, int(4 * s)))

    elif archetype == "night_raid":
        # Mặt trăng lưỡi liềm + sao đêm
        r = int(11 * s)
        pygame.draw.circle(screen, col, (cx - int(2 * s), cy), r)
        pygame.draw.circle(screen, (24, 30, 54), (cx + int(4 * s), cy - int(3 * s)), int(9 * s))
        pygame.draw.polygon(screen, (255, 232, 120), [
            (cx + int(9 * s), cy - int(10 * s)),
            (cx + int(12 * s), cy - int(7 * s)),
            (cx + int(9 * s), cy - int(4 * s)),
            (cx + int(6 * s), cy - int(7 * s)),
        ])

    elif archetype == "sudden_death":
        # Khiên Cửa Tử góc cạnh
        r = int(12 * s)
        pts = [
            (cx, cy - r), (cx + r, cy - int(6 * s)),
            (cx + int(8 * s), cy + int(6 * s)), (cx, cy + r + 2),
            (cx - int(8 * s), cy + int(6 * s)), (cx - r, cy - int(6 * s)),
        ]
        pygame.draw.polygon(screen, col, pts)
        pygame.draw.polygon(screen, hi, pts, 2)
        pygame.draw.line(screen, hi, (cx - int(5 * s), cy - int(3 * s)), (cx + int(5 * s), cy + int(5 * s)), 2)
        pygame.draw.line(screen, hi, (cx + int(5 * s), cy - int(3 * s)), (cx - int(5 * s), cy + int(5 * s)), 2)

    elif archetype == "mini_boss":
        # Đầu lâu sừng Mini-Boss góc cạnh
        r = int(13 * s)
        pygame.draw.polygon(screen, hi, [(cx - r, cy - r), (cx - int(4 * s), cy - int(6 * s)), (cx - int(9 * s), cy - int(2 * s))])
        pygame.draw.polygon(screen, hi, [(cx + r, cy - r), (cx + int(4 * s), cy - int(6 * s)), (cx + int(9 * s), cy - int(2 * s))])
        pygame.draw.rect(screen, col, (cx - int(10 * s), cy - int(7 * s), int(20 * s), int(15 * s)), border_radius=3)
        pygame.draw.rect(screen, (20, 14, 28), (cx - int(6 * s), cy - int(2 * s), int(4 * s), int(4 * s)))
        pygame.draw.rect(screen, (20, 14, 28), (cx + int(2 * s), cy - int(2 * s), int(4 * s), int(4 * s)))
        pygame.draw.rect(screen, hi, (cx - int(5 * s), cy + int(6 * s), int(10 * s), int(4 * s)))

    else:  # chapter_boss
        # Vương miện Trùm Cuối Chương 3 đỉnh vàng-đỏ
        pts = [
            (cx - int(15 * s), cy + int(9 * s)),
            (cx - int(16 * s), cy - int(7 * s)),
            (cx - int(7 * s), cy),
            (cx, cy - int(13 * s)),
            (cx + int(7 * s), cy),
            (cx + int(16 * s), cy - int(7 * s)),
            (cx + int(15 * s), cy + int(9 * s)),
        ]
        pygame.draw.polygon(screen, (255, 212, 62), pts)
        pygame.draw.polygon(screen, (42, 16, 20), pts, 2)
        pygame.draw.rect(screen, col, (cx - int(11 * s), cy + int(2 * s), int(22 * s), int(5 * s)))


def _format_compact_goal(st: StageConfig) -> str:
    """Tạo nhãn mục tiêu siêu gọn (ít chữ tối đa, nhìn hiểu ngay!)."""
    ot = st.objective_type
    if ot == "score":
        if st.modifiers.time_limit_sec > 0:
            return f"{int(st.modifiers.time_limit_sec)}s  •  {st.target_value} {t('unit_pts')}"
        if st.modifiers.hp_override is not None:
            return f"{st.modifiers.hp_override} HP  •  {st.target_value} {t('unit_pts')}"
        if st.modifiers.night_mode:
            return f"{t('tag_night')}  •  {st.target_value} {t('unit_pts')}"
        if st.archetype == "turbo_run":
            return f"TURBO  •  {st.target_value} {t('unit_pts')}"
        return f"{st.target_value} {t('unit_pts')} + {t('story_finish_gate')}"
    if ot == "collect_coins":
        return f"{t('goal_collect')} {st.target_value} {t('coins_label')}"
    if ot == "dodge_aerial":
        return f"{t('goal_dodge')} {st.target_value} {t('unit_air')}"
    if ot == "destroy_obstacles":
        return f"{t('goal_destroy')} {st.target_value} {t('unit_kill')}"
    if ot == "dodge_obstacles":
        return f"{t('goal_dodge')} {st.target_value} {t('unit_dodge')}"
    if ot == "fever_trigger":
        return f"FEVER ×{st.target_value}"
    if ot == "mini_boss":
        return f"MINI-BOSS  •  {st.target_value} HP"
    if ot == "boss":
        return f"BOSS  •  {st.target_value} HP"
    return ""


def _compute_node_centers(panel: pygame.Rect) -> list[tuple[int, int]]:
    """Tọa độ 10 nút theo lộ trình chữ S (1->5 hàng trên, 6->10 hàng dưới từ phải qua trái)."""
    xs = [panel.x + 132 + i * 225 for i in range(5)]
    top_y = panel.y + 126
    bot_y = panel.y + 296
    top_row = [(x, top_y) for x in xs]           # Màn 1, 2, 3, 4, 5
    bot_row = [(x, bot_y) for x in reversed(xs)] # Màn 6, 7, 8, 9, 10
    return top_row + bot_row


def _draw_dashed_line(
    screen: pygame.Surface,
    p1: tuple[int, int],
    p2: tuple[int, int],
    color: tuple[int, int, int],
    width: int = 4,
    dash: int = 12,
    gap: int = 10,
) -> None:
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    dist = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    while pos < dist:
        end = min(dist, pos + dash)
        pygame.draw.line(
            screen,
            color,
            (int(p1[0] + ux * pos), int(p1[1] + uy * pos)),
            (int(p1[0] + ux * end), int(p1[1] + uy * end)),
            width,
        )
        pos += dash + gap


def draw_campaign_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    profile = get_profile()
    settings = get_settings()
    ch = CHAPTERS[router.campaign_chapter]
    map_cfg = get_map_config(ch.map_id)

    # Giữ chỉ số màn đang chọn hợp lệ (0..9)
    sel_idx = max(0, min(STAGES_PER_CHAPTER - 1, getattr(router, "campaign_stage_idx", 0)))
    router.campaign_stage_idx = sel_idx

    # === 1. DÒNG TIÊU ĐỀ SIÊU GỌN ===
    total_stars = profile.total_campaign_stars()
    f_head = get_cached_font("vn", 28, bold=True)
    f_node = get_cached_font("vn", 15, bold=True)
    head_str = f"{t('ch_short')} {ch.number}  •  {t(ch.title_key).upper()}"
    hs = f_head.render(head_str, True, ch.accent_color)
    router.screen.blit(hs, hs.get_rect(center=(gs.SCREEN_WIDTH // 2 - 48, 68)))

    # Huy hiệu tổng sao (★ 18/180)
    sp_rect = pygame.Rect(gs.SCREEN_WIDTH // 2 + hs.get_width() // 2 - 26, 52, 126, 32)
    pygame.draw.rect(router.screen, (26, 32, 56), sp_rect, border_radius=9)
    pygame.draw.rect(router.screen, (255, 212, 68), sp_rect, 2, border_radius=9)
    OverlayRenderer.draw_star(router.screen, sp_rect.x + 18, sp_rect.centery, 9, filled=True)
    st_surf = router.font_tiny.render(f"{total_stars}/{TOTAL_CAMPAIGN_STARS}", True, (255, 232, 125))
    router.screen.blit(st_surf, (sp_rect.x + 34, sp_rect.centery - st_surf.get_height() // 2))

    # === 2. DẢI 6 TAB CHƯƠNG SIÊU GỌN (C1..C6) ===
    router._campaign_chapter_rects = []
    tab_w, tab_h, tab_gap = 180, 36, 16
    tx0 = gs.SCREEN_WIDTH // 2 - (len(CHAPTERS) * tab_w + (len(CHAPTERS) - 1) * tab_gap) // 2
    tab_y = 98
    for idx, c_cfg in enumerate(CHAPTERS):
        tr = pygame.Rect(tx0 + idx * (tab_w + tab_gap), tab_y, tab_w, tab_h)
        router._campaign_chapter_rects.append((tr, idx))
        is_sel = idx == router.campaign_chapter
        c_unlocked = profile.is_stage_unlocked(c_cfg.stage_ids[0])
        c_stars = sum(profile.get_stage_stars(sid) for sid in c_cfg.stage_ids)
        hov = tr.collidepoint(mouse_pos)
        bg = (46, 60, 102) if is_sel else ((30, 38, 66) if c_unlocked else (22, 24, 38))
        bd = c_cfg.accent_color if is_sel else ((165, 182, 225) if hov else (76, 86, 124))
        pygame.draw.rect(router.screen, bg, tr, border_radius=9)
        pygame.draw.rect(router.screen, bd, tr, 3 if is_sel else 1, border_radius=9)
        # Chấm màu bản đồ
        pygame.draw.circle(router.screen, c_cfg.accent_color if c_unlocked else (88, 92, 118), (tr.x + 16, tr.centery), 5)
        lbl = f"C{c_cfg.number}  •  {c_stars}/{STAGES_PER_CHAPTER * 3}"
        ts = router.font_tiny.render(
            lbl, True, (255, 240, 160) if is_sel else ((228, 236, 255) if c_unlocked else (124, 130, 152))
        )
        router.screen.blit(ts, ts.get_rect(center=(tr.centerx + 6, tr.centery)))

    # === 3. BẢN ĐỒ LỘ TRÌNH 10 NÚT CHỮ S (TRỰC QUAN, KHÔNG CHỮ DÀI!) ===
    panel = pygame.Rect(58, 148, gs.SCREEN_WIDTH - 116, 408)
    pbg = _get_chapter_panel_bg(ch.map_id, panel.width, panel.height)
    if pbg is not None:
        router.screen.blit(pbg, panel.topleft)
    else:
        pygame.draw.rect(router.screen, (20, 26, 48), panel, border_radius=18)
    pygame.draw.rect(router.screen, ch.accent_color, panel, 2, border_radius=18)

    centers = _compute_node_centers(panel)

    # Vẽ đường nối lộ trình 1->2->3->4->5->6->7->8->9->10 + mũi tên nhỏ chỉ hướng
    for i in range(STAGES_PER_CHAPTER - 1):
        p1, p2 = centers[i], centers[i + 1]
        next_unlocked = profile.is_stage_unlocked(ch.stage_ids[i + 1])
        if next_unlocked:
            pygame.draw.line(router.screen, ch.accent_color, p1, p2, 6)
            pygame.draw.line(router.screen, (255, 244, 195), p1, p2, 2)
        else:
            _draw_dashed_line(router.screen, p1, p2, (82, 92, 128), width=4)
        # Mũi tên nhỏ tại trung điểm
        mx, my = (p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2
        acol = (255, 238, 150) if next_unlocked else (105, 115, 148)
        if i < 4:  # Sang phải
            pygame.draw.polygon(router.screen, acol, [(mx + 6, my), (mx - 5, my - 6), (mx - 5, my + 6)])
        elif i == 4:  # Xuống dưới (nhích thấp hơn hàng sao nút X-5)
            ay = my + 12
            pygame.draw.polygon(router.screen, acol, [(mx, ay + 6), (mx - 6, ay - 5), (mx + 6, ay - 5)])
        else:  # Sang trái
            pygame.draw.polygon(router.screen, acol, [(mx - 6, my), (mx + 5, my - 6), (mx + 5, my + 6)])

    # Tìm màn kế tiếp nên chơi trong chương (màn mở khóa mới nhất chưa có sao) để nhấp nháy nhẹ
    frontier_idx = -1
    for i, sid in enumerate(ch.stage_ids):
        if profile.is_stage_unlocked(sid) and profile.get_stage_stars(sid) == 0:
            frontier_idx = i
            break

    # Vẽ 10 nút màn chơi
    router._campaign_stage_rects = []
    for i, sid in enumerate(ch.stage_ids):
        st = get_stage(sid)
        cx, cy = centers[i]
        unlocked = profile.is_stage_unlocked(sid)
        stars = profile.get_stage_stars(sid)
        is_selected = i == sel_idx
        is_mini = st.archetype == "mini_boss"
        is_boss = st.archetype == "chapter_boss"
        arch_col = ARCHETYPE_COLORS.get(st.archetype, ch.accent_color)

        base_sz = 96 if is_boss else (88 if is_mini else 78)
        hit_r = pygame.Rect(cx - base_sz // 2 - 6, cy - base_sz // 2 - 6, base_sz + 12, base_sz + 32)
        hov = hit_r.collidepoint(mouse_pos)
        sz = base_sz + (6 if (is_selected or hov) else 0)
        node_rect = pygame.Rect(cx - sz // 2, cy - sz // 2, sz, sz)
        router._campaign_stage_rects.append((hit_r, sid, unlocked, i))

        # Nhịp mời gọi cho màn chưa qua mới nhất
        if i == frontier_idx and unlocked:
            pulse = 4 + int(abs(math.sin(router._anim_time * 4.2)) * 5)
            pygame.draw.rect(
                router.screen, arch_col, node_rect.inflate(pulse * 2, pulse * 2), 2, border_radius=18
            )

        # Thân nút (đậm hơn cho Boss/Mini-Boss, tối khi khóa)
        if not unlocked:
            bg_col = (24, 27, 42)
            bd_col = (74, 80, 108)
        elif is_boss:
            bg_col = (68, 22, 36)
            bd_col = (255, 212, 68)
        elif is_mini:
            bg_col = (58, 30, 34)
            bd_col = (255, 132, 72)
        elif stars > 0:
            bg_col = (28, 48, 66)
            bd_col = arch_col
        else:
            bg_col = (30, 38, 68)
            bd_col = arch_col

        pygame.draw.rect(router.screen, bg_col, node_rect, border_radius=16)
        pygame.draw.rect(router.screen, (255, 255, 255) if is_selected else bd_col, node_rect, 4 if is_selected else 2, border_radius=16)

        # Khung góc vàng khi đang chọn
        if is_selected:
            er = node_rect.inflate(12, 12)
            cl = 12
            for px, py, dx, dy in (
                (er.left, er.top, 1, 1), (er.right, er.top, -1, 1),
                (er.left, er.bottom, 1, -1), (er.right, er.bottom, -1, -1),
            ):
                pygame.draw.line(router.screen, (255, 225, 85), (px, py), (px + dx * cl, py), 3)
                pygame.draw.line(router.screen, (255, 225, 85), (px, py), (px, py + dy * cl), 3)

        # Nhãn phụ nhỏ xíu trên đầu nút Mini-Boss / Boss
        if is_boss or is_mini:
            tag_txt = "BOSS" if is_boss else "MINI"
            tag_col = (242, 62, 82) if is_boss else (238, 120, 56)
            tb = pygame.Rect(cx - 28, node_rect.top - 18, 56, 18)
            pygame.draw.rect(router.screen, tag_col if unlocked else (64, 68, 92), tb, border_radius=5)
            tt = f_node.render(tag_txt, True, (255, 255, 255) if unlocked else (165, 170, 192))
            router.screen.blit(tt, tt.get_rect(center=tb.center))

        # Biểu tượng vector kiểu chơi ngay giữa nút
        icon_scale = 1.18 if is_boss else (1.06 if is_mini else 0.96)
        _draw_archetype_icon(router.screen, st.archetype, cx, cy - 8, arch_col, locked=not unlocked, scale=icon_scale)

        # Số màn gọn ở đáy nút (1..10)
        num_s = f_node.render(sid, True, (248, 250, 255) if unlocked else (130, 136, 160))
        router.screen.blit(num_s, num_s.get_rect(center=(cx, node_rect.bottom - 14)))

        # 3 ngôi sao nhỏ ngay dưới nút
        star_y = node_rect.bottom + 14
        for s_i in range(3):
            OverlayRenderer.draw_star(router.screen, cx + (s_i - 1) * 20, star_y, 7, filled=(s_i < stars))

    # Gợi ý phím cực gọn ở góc dưới phải khung bản đồ
    f_tiny14 = get_cached_font("vn", 14)
    nav_hint = f_tiny14.render("←/→/↑/↓  •  Q/E  •  ENTER", True, (165, 182, 218))
    router.screen.blit(nav_hint, (panel.right - nav_hint.get_width() - 16, panel.bottom - 22))

    # === 4. THANH CHI TIẾT DUY NHẤT Ở ĐÁY (GỌN, ÍT CHỮ, RÕ RÀNG!) ===
    sel_sid = ch.stage_ids[sel_idx]
    sel_st = get_stage(sel_sid)
    sel_unlocked = profile.is_stage_unlocked(sel_sid)
    sel_stars = profile.get_stage_stars(sel_sid)
    sel_col = ARCHETYPE_COLORS.get(sel_st.archetype, ch.accent_color)

    dock = pygame.Rect(58, 574, gs.SCREEN_WIDTH - 116, 102)
    pygame.draw.rect(router.screen, (20, 26, 48), dock, border_radius=16)
    pygame.draw.rect(router.screen, sel_col if sel_unlocked else (82, 88, 118), dock, 2, border_radius=16)

    # Ô Icon / Ảnh Boss bên trái
    ibox = pygame.Rect(dock.x + 18, dock.y + 15, 72, 72)
    pygame.draw.rect(router.screen, (30, 38, 66), ibox, border_radius=12)
    pygame.draw.rect(router.screen, sel_col if sel_unlocked else (76, 82, 108), ibox, 2, border_radius=12)
    if sel_st.boss_id:
        bf = get_boss_sheet(sel_st.boss_id, False, 64, 64)
        if bf:
            router.screen.blit(bf[int(router._anim_time * 5) % len(bf)], (ibox.x + 4, ibox.y + 4))
    else:
        _draw_archetype_icon(router.screen, sel_st.archetype, ibox.centerx, ibox.centery, sel_col, locked=not sel_unlocked, scale=1.35)

    # Tên ngắn + 3 sao + 1 dòng mục tiêu gọn + icon phần thưởng
    info_x = ibox.right + 18
    util_x = dock.right - 378
    if sel_st.boss_id:
        bspec = get_boss_spec(sel_st.boss_id)
        prefix = "MINI-BOSS" if sel_st.modifiers.is_mini_boss else "BOSS"
        title_txt = f"{sel_sid}  •  {prefix}: {t(bspec.name_key)}"
    else:
        title_txt = f"{sel_sid}  •  {t(sel_st.name_key).upper()}"
    title_col = sel_col if sel_unlocked else (155, 160, 182)
    max_title_w = max(200, util_x - info_x - 92)
    ts_name = router.font_btn.render(title_txt, True, title_col)
    if ts_name.get_width() > max_title_w:
        ts_name = router.font_small.render(title_txt, True, title_col)
    router.screen.blit(ts_name, (info_x, dock.y + 28 - ts_name.get_height() // 2))

    for s_i in range(3):
        OverlayRenderer.draw_star(router.screen, info_x + ts_name.get_width() + 24 + s_i * 22, dock.y + 28, 8, filled=(s_i < sel_stars))

    # Pill mục tiêu + icon phần thưởng trên cùng 1 hàng gọn
    goal_str = _format_compact_goal(sel_st)
    g_surf = router.font_small.render(goal_str, True, (232, 240, 255) if sel_unlocked else (130, 136, 158))
    router.screen.blit(g_surf, (info_x, dock.y + 54))

    rew_x = info_x + g_surf.get_width() + 26
    coin_ic = get_item_sprite("coin")
    if coin_ic is not None:
        router.screen.blit(pygame.transform.smoothscale(coin_ic, (18, 18)), (rew_x, dock.y + 58))
        rew_x += 22
    rc = router.font_tiny.render(f"+{sel_st.reward_coins}", True, (255, 224, 88))
    router.screen.blit(rc, (rew_x, dock.y + 57))
    rew_x += rc.get_width() + 18

    # Icon Gem diamond nhỏ
    gy = dock.y + 66
    pygame.draw.polygon(router.screen, (85, 225, 255), [(rew_x + 6, gy - 7), (rew_x + 12, gy), (rew_x + 6, gy + 7), (rew_x, gy)])
    rg = router.font_tiny.render(f"+{sel_st.reward_gems}", True, (125, 238, 255))
    router.screen.blit(rg, (rew_x + 17, dock.y + 57))

    if sel_st.unlock_skin_id:
        sk_x = rew_x + 17 + rg.get_width() + 16
        sk_s = router.font_tiny.render("+ COSMIC REX", True, (255, 175, 232))
        router.screen.blit(sk_s, (sk_x, dock.y + 57))

    # 2 nút tiện ích nhỏ gọn: Boss Rush & F9 Dev Unlock (chồng 2 hàng bên trái nút CHƠI)
    util_x = dock.right - 378
    rush_unlocked = profile.is_story_cleared() or settings.dev_unlock_all
    rush_r = pygame.Rect(util_x, dock.y + 14, 152, 33)
    router._campaign_boss_rush_rect = rush_r
    hov_r = rush_unlocked and rush_r.collidepoint(mouse_pos)
    pygame.draw.rect(
        router.screen,
        ((212, 82, 180) if hov_r else (168, 58, 145)) if rush_unlocked else (44, 48, 68),
        rush_r,
        border_radius=8,
    )
    pygame.draw.rect(router.screen, (255, 212, 85) if rush_unlocked else (88, 94, 120), rush_r, 1, border_radius=8)
    rt = f_tiny14.render("BOSS RUSH", True, (255, 255, 255) if rush_unlocked else (142, 148, 172))
    router.screen.blit(rt, rt.get_rect(center=rush_r.center))

    dev_r = pygame.Rect(util_x, dock.y + 55, 152, 33)
    router._campaign_dev_rect = dev_r
    hov_d = dev_r.collidepoint(mouse_pos)
    pygame.draw.rect(
        router.screen,
        ((62, 176, 118) if hov_d else (42, 142, 92)) if settings.dev_unlock_all else ((56, 66, 102) if hov_d else (40, 48, 76)),
        dev_r,
        border_radius=8,
    )
    pygame.draw.rect(router.screen, (255, 215, 85) if settings.dev_unlock_all else (96, 112, 152), dev_r, 1, border_radius=8)
    dlbl = f"F9 DEV: {t('on') if settings.dev_unlock_all else t('off')}"
    dt_s = f_tiny14.render(dlbl, True, (255, 255, 255))
    router.screen.blit(dt_s, dt_s.get_rect(center=dev_r.center))

    # Nút CHƠI / CHIẾN BOSS lớn bên phải
    play_r = pygame.Rect(dock.right - 210, dock.y + 18, 192, 66)
    router._campaign_play_rect = play_r
    hov_p = sel_unlocked and play_r.collidepoint(mouse_pos)
    if sel_unlocked:
        p_col = (232, 66, 84) if sel_st.boss_id else (46, 174, 104)
        if hov_p:
            p_col = tuple(min(255, c + 24) for c in p_col)
        p_lbl = t("story_fight_boss") if sel_st.boss_id else (t("story_replay") if sel_stars > 0 else t("story_play"))
    else:
        p_col = (56, 60, 82)
        p_lbl = t("story_locked")
    pygame.draw.rect(router.screen, p_col, play_r, border_radius=14)
    pygame.draw.rect(router.screen, (255, 255, 255) if sel_unlocked else (98, 104, 130), play_r, 3 if hov_p else 2, border_radius=14)
    pt = router.font_btn.render(p_lbl, True, (255, 255, 255) if sel_unlocked else (155, 160, 182))
    router.screen.blit(pt, pt.get_rect(center=play_r.center))


def handle_campaign_key(router: "MenuRouter", key: int) -> Optional[str]:
    """Điều hướng trực quan theo đúng lưới chữ S (1->5 hàng trên, 10<-6 hàng dưới)."""
    cur = max(0, min(STAGES_PER_CHAPTER - 1, getattr(router, "campaign_stage_idx", 0)))
    if key in (pygame.K_q, pygame.K_LEFTBRACKET):
        router.campaign_chapter = (router.campaign_chapter - 1) % len(CHAPTERS)
        router.campaign_stage_idx = 0
        play_sound("menu_hover", volume=0.5)
    elif key in (pygame.K_e, pygame.K_RIGHTBRACKET):
        router.campaign_chapter = (router.campaign_chapter + 1) % len(CHAPTERS)
        router.campaign_stage_idx = 0
        play_sound("menu_hover", volume=0.5)
    elif key in (pygame.K_RIGHT, pygame.K_d):
        if cur < 4:
            router.campaign_stage_idx = cur + 1
        elif cur > 5:
            router.campaign_stage_idx = cur - 1
        play_sound("menu_hover", volume=0.45)
    elif key in (pygame.K_LEFT, pygame.K_a):
        if 0 < cur <= 4:
            router.campaign_stage_idx = cur - 1
        elif 5 <= cur < 9:
            router.campaign_stage_idx = cur + 1
        play_sound("menu_hover", volume=0.45)
    elif key in (pygame.K_DOWN, pygame.K_s):
        if cur <= 4:
            router.campaign_stage_idx = 9 - cur
            play_sound("menu_hover", volume=0.45)
    elif key in (pygame.K_UP, pygame.K_w):
        if cur >= 5:
            router.campaign_stage_idx = 9 - cur
            play_sound("menu_hover", volume=0.45)
    elif key == pygame.K_F9:
        s = get_settings()
        s.dev_unlock_all = not s.dev_unlock_all
        s.save()
        play_sound("menu_click", volume=0.7)
        router._show_toast(f"DEV: {t('on') if s.dev_unlock_all else t('off')}")
    elif key in (pygame.K_RETURN, pygame.K_SPACE):
        sid = CHAPTERS[router.campaign_chapter].stage_ids[cur]
        if get_profile().is_stage_unlocked(sid):
            play_sound("menu_click", volume=0.75)
            return f"Story:{sid}"
        play_sound("hit", volume=0.55)
        router._show_toast(t("story_clear_prev_toast"))
    return None


def handle_campaign_click(router: "MenuRouter", pos: tuple[int, int]) -> Optional[str]:
    for tr, idx in getattr(router, "_campaign_chapter_rects", []):
        if tr.collidepoint(pos):
            router.campaign_chapter = idx
            router.campaign_stage_idx = 0
            play_sound("menu_click", volume=0.65)
            return None

    for hit_r, sid, unlocked, node_idx in getattr(router, "_campaign_stage_rects", []):
        if hit_r.collidepoint(pos):
            prev_idx = getattr(router, "campaign_stage_idx", 0)
            router.campaign_stage_idx = node_idx
            if unlocked and prev_idx == node_idx:
                play_sound("menu_click", volume=0.75)
                return f"Story:{sid}"
            play_sound("menu_click" if unlocked else "hit", volume=0.55)
            if not unlocked:
                router._show_toast(t("story_clear_prev_toast"))
            return None

    play_r = getattr(router, "_campaign_play_rect", None)
    if play_r and play_r.collidepoint(pos):
        cur = max(0, min(STAGES_PER_CHAPTER - 1, getattr(router, "campaign_stage_idx", 0)))
        sid = CHAPTERS[router.campaign_chapter].stage_ids[cur]
        if get_profile().is_stage_unlocked(sid):
            play_sound("menu_click", volume=0.75)
            return f"Story:{sid}"
        play_sound("hit", volume=0.55)
        router._show_toast(t("story_clear_prev_toast"))
        return None

    dev_r = getattr(router, "_campaign_dev_rect", None)
    if dev_r and dev_r.collidepoint(pos):
        s = get_settings()
        s.dev_unlock_all = not s.dev_unlock_all
        s.save()
        play_sound("menu_click", volume=0.7)
        router._show_toast(f"DEV: {t('on') if s.dev_unlock_all else t('off')}")
        return None

    rush_r = getattr(router, "_campaign_boss_rush_rect", None)
    if rush_r and rush_r.collidepoint(pos):
        if get_profile().is_story_cleared() or get_settings().dev_unlock_all:
            play_sound("menu_click", volume=0.75)
            return "BossRush"
        play_sound("hit", volume=0.55)
        router._show_toast(t("boss_rush_locked"))
    return None
