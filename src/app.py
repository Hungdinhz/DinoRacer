"""
AppController - Bộ điều phối vòng đời ứng dụng DinoRacer Ultimate.
Quản lý khởi tạo Pygame, cửa sổ Virtual 1280x720, icon ứng dụng, nhạc nền
và chuyển đổi giữa Menu chính với các chế độ chơi (Solo, PVE, PVP, PC AI Lab).
"""
from __future__ import annotations

import asyncio
import sys

import pygame

from src.core.display import get_display_manager, present_frame
from src.core.paths import is_web
from src.core.resources import clear_resource_cache, load_ui_image, play_music, stop_music
from src.core.storage import get_settings
from src.core.utils import get_cached_font
from src.gameplay.platformer_session import (
    run_platformer_classic,
    run_platformer_endless,
    run_platformer_time_attack,
)
from src.gameplay.story_session import run_boss_rush, run_story_stage
from src.gameplay.versus_mode import run_pve_mode, run_pvp_mode
from src.ui.screens.menu_router import MenuRouter


async def _show_brief_status(
    screen: pygame.Surface, title: str, message: str, duration: float = 2.4
) -> None:
    """Hiển thị thông báo ngắn trên màn hình (dùng cho kết quả PC AI Lab)."""
    clock = pygame.time.Clock()
    dm = get_display_manager()
    f_title = get_cached_font("vn", 34, bold=True)
    f_msg = get_cached_font("vn", 22)
    elapsed = 0.0
    while elapsed < duration:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        elapsed += dt
        for event in pygame.event.get():
            if dm.handle_window_event(event):
                continue
            if event.type in (pygame.QUIT, pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                return
        screen.fill((22, 26, 46))
        t1 = f_title.render(title, True, (255, 215, 80))
        t2 = f_msg.render(message, True, (235, 240, 255))
        screen.blit(t1, t1.get_rect(center=(640, 310)))
        screen.blit(t2, t2.get_rect(center=(640, 370)))
        present_frame()
        await asyncio.sleep(0)


class AppController:
    """Điều phối toàn bộ vòng đời ứng dụng (tương thích PC Desktop & Pygbag WebAssembly)."""

    def __init__(self, title: str = "DinoRacer Ultimate") -> None:
        self.title = title

    async def run(self) -> None:
        pygame.init()

        settings = get_settings()
        dm = get_display_manager()
        screen = dm.init_window(title=self.title, fullscreen=settings.fullscreen)

        icon = load_ui_image("app_icon.png")
        if icon is not None:
            try:
                pygame.display.set_icon(icon)
            except pygame.error:
                pass

        clear_resource_cache()

        next_menu_state = MenuRouter.STATE_MAIN
        while True:
            play_music("music_menu", loop=True)
            menu = MenuRouter(screen, initial_state=next_menu_state)
            next_menu_state = MenuRouter.STATE_MAIN
            choice = await menu.run()

            if choice == "Quit":
                stop_music()
                break

            outcome = "menu"
            if choice.startswith("Story:"):
                stage_id = choice.split(":", 1)[1]
                outcome = await run_story_stage(screen, stage_id)
                if outcome == "campaign":
                    next_menu_state = MenuRouter.STATE_CAMPAIGN

            elif choice == "BossRush":
                outcome = await run_boss_rush(screen)
                if outcome == "campaign":
                    next_menu_state = MenuRouter.STATE_CAMPAIGN

            elif choice == "Classic":
                play_music("music_gameplay", loop=True, force_restart=True)
                outcome = await run_platformer_classic(screen)

            elif choice == "Time Attack":
                play_music("music_gameplay", loop=True, force_restart=True)
                outcome = await run_platformer_time_attack(screen, difficulty=get_settings().difficulty)

            elif choice == "Endless":
                play_music("music_gameplay", loop=True, force_restart=True)
                outcome = await run_platformer_endless(screen)

            elif choice.startswith("PVE:"):
                parts = choice.split(":")
                bot_count = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 2
                boss_coop = (len(parts) > 2 and parts[2] == "boss")
                play_music("music_gameplay", loop=True, force_restart=True)
                outcome = await run_pve_mode(screen, bot_count=bot_count, boss_coop=boss_coop)

            elif choice == "PVP(VS PLAYER)":
                play_music("music_gameplay", loop=True, force_restart=True)
                outcome = await run_pvp_mode(screen)

            elif choice.startswith("ONLINE:"):
                parts = choice.split(":")
                o_mode = parts[1] if len(parts) > 1 else "pve"
                o_action = parts[2] if len(parts) > 2 else "quick"
                s_cfg = get_settings()
                o_map = "valley" if s_cfg.selected_map == "cycle" else s_cfg.selected_map
                play_music("music_gameplay", loop=True, force_restart=True)
                from src.gameplay.versus_mode import run_online_session
                outcome = await run_online_session(
                    screen,
                    server_url=s_cfg.server_url,
                    mode=o_mode,
                    map_id=o_map,
                    action=o_action,
                )
                if outcome.startswith("error:"):
                    await _show_brief_status(screen, "Online Multiplayer", outcome.split(":", 1)[1], duration=3.0)
                    next_menu_state = MenuRouter.STATE_ONLINE_LOBBY

            elif choice == "AI Training Guide" and not is_web():
                await _show_brief_status(
                    screen,
                    "AI Training (PPO / ONNX)",
                    "Xem docs/AI_TRAINING.md • python tools/train_ppo.py",
                    duration=3.2,
                )

            if outcome == "quit_app":
                stop_music()
                break

        pygame.quit()
        if not is_web():
            sys.exit(0)
