"""
DinoRacer Ultimate - Điểm khởi chạy chính (Desktop PC, PyInstaller .exe, Web Pygbag WASM).
100% Offline-First, không phụ thuộc PostgreSQL hay scikit-learn khi khởi động,
hỗ trợ Virtual Resolution 1280x720, HiDPI, Resize/F11 và vòng lặp async cho Pygbag.
"""
from __future__ import annotations

import asyncio
import sys
import pygame

from src.assets_loader import clear_sheet_cache, load_image, play_music, stop_music
from src.display_manager import get_display_manager, present_frame
from src.endless import run_endless
from src.game_manager import GameManager
from src.menu import Menu
from src.paths import is_web
from src.storage import get_settings
from src.time_attack import run_time_attack
from src.utils import get_cached_font


async def _show_brief_status(screen: pygame.Surface, title: str, message: str, duration: float = 2.4) -> None:
    """Hiển thị thông báo ngắn trên màn hình (ví dụ kết quả Supervised Training trong AI Lab)."""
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


async def main() -> None:
    pygame.init()

    settings = get_settings()
    dm = get_display_manager()
    screen = dm.init_window(title="DinoRacer Ultimate", fullscreen=settings.fullscreen)

    # Đặt icon cửa sổ từ app_icon.png
    icon = load_image("app_icon.png")
    if icon is not None:
        try:
            pygame.display.set_icon(icon)
        except pygame.error:
            pass

    clear_sheet_cache()

    while True:
        play_music("music_menu", loop=True)
        menu = Menu(screen)
        choice = await menu.run()

        if choice == "Quit":
            stop_music()
            break

        outcome = "menu"
        if choice == "Classic":
            play_music("music_gameplay", loop=True, force_restart=True)
            game = GameManager(screen, is_ai_mode=False, mode="classic")
            outcome = await game.run_human_mode()

        elif choice == "Time Attack":
            play_music("music_gameplay", loop=True, force_restart=True)
            outcome = await run_time_attack(screen, difficulty=get_settings().difficulty)

        elif choice == "Endless":
            play_music("music_gameplay", loop=True, force_restart=True)
            outcome = await run_endless(screen)

        elif choice.startswith("PVE:"):
            ai_type = choice.split(":", 1)[1]
            play_music("music_gameplay", loop=True, force_restart=True)
            game = GameManager(screen)
            outcome = await game.run_pve_mode(
                ai_type=ai_type,
                same_obstacles=(get_settings().lane_sync == "same"),
            )

        elif choice == "PVP(VS PLAYER)":
            play_music("music_gameplay", loop=True, force_restart=True)
            game = GameManager(screen)
            outcome = await game.run_pvp_mode(
                same_obstacles=(get_settings().lane_sync == "same"),
            )

        elif choice == "NEAT Training" and not is_web():
            stop_music()
            try:
                from src.ai_handler import get_config_path
                from src.neat_visual import run_neat_visual
                _, _, user_quit = run_neat_visual(screen, get_config_path(), generations=50)
                if user_quit:
                    break
            except Exception as e:
                await _show_brief_status(screen, "NEAT AI Lab", f"Error: {e}")

        elif choice == "Supervised Training" and not is_web():
            stop_music()
            try:
                from src.supervised_trainer import train_supervised
                ok, msg = train_supervised()
                await _show_brief_status(screen, "Supervised AI Lab", msg)
            except Exception as e:
                await _show_brief_status(screen, "Supervised AI Lab", f"Error: {e}")

        if outcome == "quit_app":
            stop_music()
            break

    pygame.quit()
    if not is_web():
        sys.exit(0)


if __name__ == "__main__":
    asyncio.run(main())
