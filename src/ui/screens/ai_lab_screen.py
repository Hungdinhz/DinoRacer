"""
Visual AI Lab Hub Screen (`STATE_AI_LAB`):
- Tự động nhận diện mọi checkpoint PPO (.zip trong models_ppo/) và model ONNX (.onnx trong assets/models/).
- Cho phép chọn trực tiếp: Model AI để xem, Bản đồ xem (6 Biome hoặc Map Train), Cấp Curriculum PPO, Số bước train.
- 3 nút vào ngay bằng hình ảnh thật:
  1. XEM AI CHƠI TRỰC TIẾP (có tia cảm biến 36 chiều + tay cầm ảo + tốc độ 1x/2x/4x)
  2. ĐẤU TRƯỜNG 4 AI CÙNG LANE (so sánh model PPO vs ONNX vs Bot Luật!)
  3. XEM HUẤN LUYỆN PPO TRỰC TIẾP (Live Visual Studio: xem Dino học từng bước + biểu đồ Reward + Xuất ONNX 1 chạm!)
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from src.gameplay.ai_lab_session import check_ppo_stack_available, discover_ai_models
from src.ui.widgets import draw_animated_button, draw_pill_row

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter

_cached_stack_status: tuple[bool, str] | None = None


def _get_stack_status() -> tuple[bool, str]:
    global _cached_stack_status
    if _cached_stack_status is None:
        _cached_stack_status = check_ppo_stack_available()
    return _cached_stack_status


def get_ai_lab_entries(router: "MenuRouter | None" = None) -> list[tuple[str, str, str, tuple[int, int, int]]]:
    m_idx = int(getattr(router, "ai_lab_model_idx", 0)) if router is not None else 0
    map_id = str(getattr(router, "ai_lab_map", "valley")) if router is not None else "valley"
    stage = int(getattr(router, "ai_lab_stage", 0)) if router is not None else 0
    steps = int(getattr(router, "ai_lab_steps", 100000)) if router is not None else 100000
    resume_flag = m_idx if (router is not None and getattr(router, "ai_lab_resume", False)) else -1
    return [
        (
            "XEM AI CHƠI TRỰC TIẾP (HÌNH ẢNH THẬT)",
            "Xem con AI chạy bằng đồ họa thật + Tia cảm biến 36 chiều + Tay cầm ảo + 1x/2x/4x",
            f"AILAB:watch:{m_idx}:{map_id}",
            (88, 240, 165),
        ),
        (
            "ĐẤU TRƯỜNG SO SÁNH 4 AI (1 LANE)",
            "Cho tối đa 4 não AI (PPO / ONNX / Bot Luật) đua cùng lúc 1 màn hình, nhấn Tab đổi góc nhìn",
            f"AILAB:arena:{map_id}",
            (95, 205, 255),
        ),
        (
            "XEM HUẤN LUYỆN PPO TRỰC TIẾP (LIVE STUDIO)",
            "Huấn luyện PPO ngay trong game — xem Dino tiến hóa trực tiếp + biểu đồ Reward + Xuất ONNX 1 chạm",
            f"AILAB:train:{stage}:{steps}:{resume_flag}",
            (255, 195, 68),
        ),
    ]


def draw_ai_lab_screen(router: "MenuRouter", mouse_pos: tuple[int, int]) -> None:
    title = router.font_sub.render("PHÒNG THÍ NGHIỆM AI TRỰC QUAN (PPO / ONNX)", True, (255, 215, 78))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 64)))

    models = discover_ai_models()
    m_idx = int(getattr(router, "ai_lab_model_idx", 0)) % max(1, len(models))
    router.ai_lab_model_idx = m_idx
    cur_map = str(getattr(router, "ai_lab_map", "valley"))
    cur_stage = str(getattr(router, "ai_lab_stage", 0))
    cur_steps = str(getattr(router, "ai_lab_steps", 100000))
    cur_resume = "1" if getattr(router, "ai_lab_resume", False) else "0"

    # Thanh trạng thái ML Stack & Model phát hiện được
    ok_ml, ml_msg = _get_stack_status()
    info_bar = pygame.Rect(110, 94, 1060, 40)
    pygame.draw.rect(router.screen, (18, 26, 48), info_bar, border_radius=10)
    pygame.draw.rect(router.screen, (88, 232, 165) if ok_ml else (235, 162, 72), info_bar, 1, border_radius=10)
    st_lbl = router.font_tiny.render(
        f"ML Engine: {ml_msg}   |   Đã tìm thấy {max(0, len(models) - 1)} model PPO/ONNX trên máy",
        True,
        (158, 245, 195) if ok_ml else (255, 215, 130),
    )
    router.screen.blit(st_lbl, st_lbl.get_rect(center=info_bar.center))

    router._option_pills = []
    # Hàng 1: Chọn Model AI (tối đa 4 pill mới nhất + Fallback)
    model_opts = [(str(i), lbl[:18]) for i, (_, lbl) in enumerate(models[:4])]
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Model AI",
        "ai_lab_model",
        model_opts,
        str(m_idx),
        y=146,
        mouse_pos=mouse_pos,
        card_x=110,
        card_w=1060,
        row_h=44,
    )
    # Hàng 2: Bản đồ xem AI chơi
    map_opts = [
        ("valley", "Thung Lũng"),
        ("desert", "Sa Mạc"),
        ("volcano", "Núi Lửa"),
        ("glacier", "Băng Giá"),
        ("cyber", "Cyber"),
        ("void_core", "Hư Không"),
        ("curriculum_1", "Map Train"),
    ]
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Bản đồ xem",
        "ai_lab_map",
        map_opts,
        cur_map,
        y=198,
        mouse_pos=mouse_pos,
        card_x=110,
        card_w=1060,
        row_h=44,
    )
    # Hàng 3: Cấp Curriculum PPO & Số bước train
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Cấp Train",
        "ai_lab_stage",
        [("0", "Stage 0 Cơ bản"), ("1", "Stage 1 Đầy đủ"), ("2", "Stage 2 Đối kháng")],
        cur_stage,
        y=250,
        mouse_pos=mouse_pos,
        card_x=110,
        card_w=522,
        row_h=44,
    )
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Số bước",
        "ai_lab_steps",
        [("30000", "30k"), ("100000", "100k"), ("300000", "300k")],
        cur_steps,
        y=250,
        mouse_pos=mouse_pos,
        card_x=648,
        card_w=522,
        row_h=44,
    )
    # Hàng 4: Nối tiếp checkpoint hay train mới
    draw_pill_row(
        router.screen,
        router.font_small,
        router.font_tiny,
        router._option_pills,
        "Khởi tạo PPO",
        "ai_lab_resume",
        [("0", "Học Mới Từ Đầu (Thấy rõ tiến hóa!)"), ("1", "Học Tiếp Từ Model Đang Chọn (.zip)")],
        cur_resume,
        y=302,
        mouse_pos=mouse_pos,
        card_x=110,
        card_w=1060,
        row_h=44,
    )

    entries = get_ai_lab_entries(router)
    router._button_rects = []
    bw, bh = 900, 74
    start_y = 368
    for idx, (lbl, desc, _, acc) in enumerate(entries):
        rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - bw // 2, start_y + idx * 88, bw, bh)
        router._button_rects.append(rect)
        draw_animated_button(
            router.screen,
            router._hover_scales,
            router.font_btn,
            router.font_tiny,
            idx,
            rect,
            lbl,
            idx == router.selected,
            sublabel=desc,
            accent=acc,
        )
