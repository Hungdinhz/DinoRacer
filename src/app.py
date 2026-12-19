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
from src.gameplay.solo_session import run_classic, run_endless, run_time_attack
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
                if get_settings().solo_style == "platformer":
                    outcome = await run_platformer_classic(screen)
                else:
                    outcome = await run_classic(screen)

            elif choice == "Time Attack":
                play_music("music_gameplay", loop=True, force_restart=True)
                if get_settings().solo_style == "platformer":
                    outcome = await run_platformer_time_attack(screen, difficulty=get_settings().difficulty)
                else:
                    outcome = await run_time_attack(screen, difficulty=get_settings().difficulty)

            elif choice == "Endless":
                play_music("music_gameplay", loop=True, force_restart=True)
                if get_settings().solo_style == "platformer":
                    outcome = await run_platformer_endless(screen)
                else:
                    outcome = await run_endless(screen)

            elif choice.startswith("PVE:"):
                ai_type = choice.split(":", 1)[1]
                play_music("music_gameplay", loop=True, force_restart=True)
                outcome = await run_pve_mode(
                    screen,
                    ai_type=ai_type,
                    same_obstacles=(get_settings().lane_sync == "same"),
                )

            elif choice == "PVP(VS PLAYER)":
                play_music("music_gameplay", loop=True, force_restart=True)
                outcome = await run_pvp_mode(
                    screen,
                    same_obstacles=(get_settings().lane_sync == "same"),
                )

            elif choice == "NEAT Training" and not is_web():
                stop_music()
                try:
                    from src.ai.neat_trainer import get_config_path, run_neat_visual

                    _, _, user_quit = run_neat_visual(screen, get_config_path(), generations=50)
                    if user_quit:
                        break
                except Exception as exc:
                    await _show_brief_status(screen, "NEAT AI Lab", f"Error: {exc}")

            elif choice == "Supervised Training" and not is_web():
                stop_music()
                try:
                    from src.ai.supervised_trainer import train_supervised

                    _, msg = train_supervised()
                    await _show_brief_status(screen, "Supervised AI Lab", msg)
                except Exception as exc:
                    await _show_brief_status(screen, "Supervised AI Lab", f"Error: {exc}")

            if outcome == "quit_app":
                stop_music()
                break

        pygame.quit()
        if not is_web():
            sys.exit(0)
