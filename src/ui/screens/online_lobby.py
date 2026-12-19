"""
Online Multiplayer Lobby Screen (STATE_ONLINE_LOBBY):
- Server URL field (default ws://127.0.0.1:8000/ws)
- Mode pills: PvE Co-op / PvP 1-Lane
- Map selector pills
- Actions: Tạo phòng (Create Room) / Ghép nhanh (Quick Join) / Kết nối phòng
- Clean offline fallback hint when server isn't running (`python -m server.run`)
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from src.core.storage import get_settings
from src.ui.widgets import draw_animated_button, draw_pill_row, get_map_options

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def draw_online_lobby_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render("SẢNH ONLINE MULTIPLAYER (1-LANE)", True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 76)))

    s = get_settings()
    mode_val = getattr(router, "online_mode", "pve")
    active_map = "valley" if s.selected_map == "cycle" else s.selected_map

    # Server URL readout card
    url_card = pygame.Rect(160, 114, 960, 48)
    pygame.draw.rect(router.screen, (20, 26, 48), url_card, border_radius=10)
    pygame.draw.rect(router.screen, (95, 215, 255), url_card, 2, border_radius=10)
    url_lbl = router.font_small.render(f"Server: {s.server_url}", True, (145, 238, 255))
    router.screen.blit(url_lbl, (url_card.x + 18, url_card.centery - url_lbl.get_height() // 2))
    hint_srv = router.font_tiny.render("Chạy server: python -m server.run", True, (185, 200, 228))
    router.screen.blit(hint_srv, (url_card.right - hint_srv.get_width() - 18, url_card.centery - hint_srv.get_height() // 2))

    router._option_pills = []
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Chế độ Online",
        "online_mode",
        [("pve", "PvE Co-op (Bot lấp chỗ)"), ("pvp", "PvP 1-Lane (Tối đa 4)")],
        mode_val,
        y=180,
        mouse_pos=mouse_pos,
    )
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Bản đồ",
        "selected_map",
        get_map_options(include_cycle=False),
        active_map,
        y=246,
        mouse_pos=mouse_pos,
    )

    # Info panel explaining authoritative architecture
    info_card = pygame.Rect(160, 314, 960, 96)
    pygame.draw.rect(router.screen, (24, 30, 56), info_card, border_radius=12)
    pygame.draw.rect(router.screen, (92, 118, 168), info_card, 1, border_radius=12)
    lines = [
        "• Server authoritative 60Hz (snapshot 25Hz) — Client dự đoán 0ms & nội suy 100ms cho người khác.",
        "• Tự động thêm Bot [BOT] khi thiếu người (tối đa 4 người/phòng) • Hỗ trợ giữ chỗ Reconnect 30 giây.",
    ]
    for i, ln in enumerate(lines):
        ls = router.font_tiny.render(ln, True, (220, 232, 250))
        router.screen.blit(ls, (info_card.x + 22, info_card.y + 20 + i * 30))

    router._button_rects = []
    btn_specs = [
        ("Tạo phòng & Bắt đầu", (75, 235, 145)),
        ("Ghép nhanh (Quick Join)", (95, 205, 255)),
    ]
    bw, bh = 380, 62
    gap = 36
    sx = gs.SCREEN_WIDTH // 2 - bw - gap // 2
    for idx, (label, acc) in enumerate(btn_specs):
        rect = pygame.Rect(sx + idx * (bw + gap), 454, bw, bh)
        router._button_rects.append(rect)
        draw_animated_button(
            router.screen,
            router._hover_scales,
            router.font_btn,
            router.font_tiny,
            idx,
            rect,
            label,
            idx == router.selected,
            accent=acc,
        )
