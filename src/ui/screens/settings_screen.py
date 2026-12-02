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
        ("neat_training", "NEAT Training"),
        ("supervised_training", "Supervised Training"),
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
    elif key == "dev_unlock_all":
        s.dev_unlock_all = not s.dev_unlock_all
        s.save()
    play_sound("menu_click", volume=0.65)


def draw_settings_screen(router: "MenuRouter") -> None:
    title = router.font_sub.render(t("settings_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 76)))

    rows = get_settings_rows(router)
    router._button_rects = []
    btn_w, btn_h = 560, 44
    gap = 9
    start_y = 122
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
    title = router.font_sub.render(t("ai_lab_title"), True, (255, 215, 80))
    router.screen.blit(title, title.get_rect(center=(gs.SCREEN_WIDTH // 2, 98)))
    entries = get_ai_lab_entries()
    router._button_rects = []
    btn_w, btn_h = 480, 68
    start_y = 210
    for idx, (lk, _) in enumerate(entries):
        rect = pygame.Rect(gs.SCREEN_WIDTH // 2 - btn_w // 2, start_y + idx * 95, btn_w, btn_h)
        router._button_rects.append(rect)
        draw_animated_button(
            router.screen,
            router._hover_scales,
            router.font_btn,
            router.font_tiny,
            idx,
            rect,
            t(lk),
            idx == router.selected,
        )
