"""
Settings & AI Lab Screens - Cài đặt hệ thống (Âm lượng, Ngôn ngữ, Cảm ứng, Fullscreen)
và Phòng Thí Nghiệm AI (PC AI Lab: NEAT Visual Training & Supervised MLP Training).
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config.settings as gs
from src.core.i18n import t
from src.core.paths import is_web
from src.core.resources import play_sound, update_music_volume
from src.core.storage import get_settings
from src.ui.widgets import draw_animated_button

if TYPE_CHECKING:
    from src.ui.screens.menu_router import MenuRouter


def get_ai_lab_entries() -> list[tuple[str, str]]:
    return [
        ("ai_lab_ppo_guide", "AI Training Guide"),
    ]


def get_settings_rows(router: "MenuRouter") -> list[tuple[str, str]]:
    s = get_settings()
    rows = [
        ("music_enabled", f"{t('set_music')}: {t('on') if s.music_enabled else t('off')}"),
        ("music_volume", f"{t('set_music_vol')}: {int(round(s.music_volume * 100))}%"),
        ("sound_enabled", f"{t('set_sfx')}: {t('on') if s.sound_enabled else t('off')}"),
        ("sfx_volume", f"{t('set_sfx_vol')}: {int(round(s.sfx_volume * 100))}%"),
        ("language", f"{t('set_language')}: {t('lang_' + s.language)}"),
        ("touch_controls", f"{t('set_touch')}: {t(s.touch_controls)}"),
        ("screen_shake_enabled", f"Rung màn hình: {t('on') if s.screen_shake_enabled else t('off')}"),
        ("pixel_perfect_scale", f"Phóng nguyên Pixel-Art: {t('on') if s.pixel_perfect_scale else t('off')}"),
    ]
    if not is_web():
        rows.append(("fullscreen", f"{t('set_fullscreen')}: {t('on') if router.dm.is_fullscreen else t('off')}"))
    rows.append(("dev_unlock_all", f"{t('set_dev_unlock')}: {t('on') if s.dev_unlock_all else t('off')}"))
    rows.append(("back", t("back")))
    return rows


def adjust_setting(router: "MenuRouter", key: str, delta: int) -> None:
    s = get_settings()
    if key == "music_enabled":
        s.music_enabled = not s.music_enabled
        s.save()
        update_music_volume()
    elif key == "music_volume":
        s.music_volume = round(max(0.0, min(1.0, s.music_volume + 0.1 * delta)), 1)
        s.save()
        update_music_volume()
    elif key == "sound_enabled":
        s.sound_enabled = not s.sound_enabled
        s.save()
    elif key == "sfx_volume":
        s.sfx_volume = round(max(0.0, min(1.0, s.sfx_volume + 0.1 * delta)), 1)
        s.save()
    elif key == "difficulty":
        opts = ["easy", "normal", "hard"]
        s.difficulty = opts[(opts.index(s.difficulty) + delta) % len(opts)]
        s.save()
    elif key == "ai_difficulty":
        opts = ["easy", "medium", "hard"]
        s.ai_difficulty = opts[(opts.index(s.ai_difficulty) + delta) % len(opts)]
        s.save()
    elif key == "language":
        s.language = "en" if s.language == "vi" else "vi"
        s.save()
    elif key == "touch_controls":
        opts = ["auto", "on", "off"]
        s.touch_controls = opts[(opts.index(s.touch_controls) + delta) % len(opts)]
        s.save()
    elif key == "fullscreen":
        router.dm.toggle_fullscreen()
    elif key == "screen_shake_enabled":
        s.screen_shake_enabled = not s.screen_shake_enabled
        s.save()
    elif key == "pixel_perfect_scale":
        s.pixel_perfect_scale = not s.pixel_perfect_scale
        s.save()
        router.dm._recompute_viewport()
    elif key == "dev_unlock_all":
        s.dev_unlock_all = not s.dev_unlock_all
        s.save()
    play_sound("menu_click", volume=0.65)


def draw_settings_screen(router: "MenuRouter") -> None:
    title = router.font_sub.render(t("settings_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 76)))

    rows = get_settings_rows(router)
    router._button_rects = []
    btn_w, btn_h = 560, 40
    gap = 7
    start_y = 108
    for idx, (key, label) in enumerate(rows):
        rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * (btn_h + gap), btn_w, btn_h)
        router._button_rects.append(rect)
        accent = (235, 95, 95) if key == "back" else (255, 205, 75)
        draw_animated_button(
            router.screen,
            router._hover_scales,
            router.font_btn,
            router.font_tiny,
            idx,
            rect,
            label,
            idx == router.selected,
            accent=accent,
        )

    hint = router.font_tiny.render(t("settings_hint"), True, (235, 225, 210))
    router.screen.blit(hint, hint.get_rect(center=(gs.SCREEN_WIDTH // 2, gs.SCREEN_HEIGHT - 24)))


def draw_ai_lab_screen(router: "MenuRouter") -> None:
    title = router.font_sub.render("AI Training Lab (PPO / ONNX)", True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 98)))
    desc_lines = [
        "Bot AI sử dụng môi trường Gymnasium trực tiếp trên WorldSim 60Hz.",
        "Huấn luyện: python tools/train_ppo.py  |  Xuất ONNX: python tools/export_onnx.py",
        "Chi tiết đầy đủ xem tại tài liệu: docs/AI_TRAINING.md",
    ]
    for i, dl in enumerate(desc_lines):
        s_txt = router.font_small.render(dl, True, (215, 228, 250))
        router.screen.blit(s_txt, s_txt.get_rect(center=(gs.SCREEN_WIDTH // 2, 178 + i * 32)))

    entries = get_ai_lab_entries()
    router._button_rects = []
    btn_w, btn_h = 480, 68
    start_y = 320
    for idx, (_, label) in enumerate(entries):
        rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * 95, btn_w, btn_h)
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
        )
