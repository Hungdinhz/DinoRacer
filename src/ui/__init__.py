"""
DinoRacer UI Package.

Exposes `UILayer` — a thin facade composing `WorldRenderer`, `HUDRenderer`,
and `OverlayRenderer` — plus cache invalidation helpers.
"""
from __future__ import annotations

from typing import Any, Optional, Tuple

import pygame

import config.settings as gs
from src.core.utils import GO_DANGER
from src.ui.hud import HUDRenderer, clear_hud_cache
from src.ui.overlays import OverlayRenderer
from src.ui.world_renderer import WorldRenderer, clear_world_cache


def clear_ui_cache() -> None:
    clear_world_cache()
    clear_hud_cache()


# Backward-friendly alias
clear_game_cache = clear_ui_cache


class UILayer:
    """Facade hợp nhất WorldRenderer, HUDRenderer và OverlayRenderer cho màn chơi."""

    def __init__(
        self,
        width: int = gs.SCREEN_WIDTH,
        height: int = gs.SCREEN_HEIGHT,
        ground_y: int = gs.GROUND_Y,
    ) -> None:
        self.width = width
        self.height = height
        self.ground_y = ground_y
        self.world = WorldRenderer(width=width, height=height, ground_y=ground_y)
        self.hud = HUDRenderer(width=width, height=height)
        self.overlays = OverlayRenderer(width=width, height=height)

    @property
    def pause_btn_rect(self) -> pygame.Rect:
        return self.hud.pause_btn_rect

    @property
    def pause_card(self) -> pygame.Rect:
        return self.overlays.pause_card

    @property
    def pause_setting_rects(self) -> dict[str, pygame.Rect]:
        return self.overlays.pause_setting_rects

    @property
    def pause_buttons(self) -> dict[str, pygame.Rect]:
        return self.overlays.pause_buttons

    @property
    def gameover_buttons(self) -> dict[str, pygame.Rect]:
        return self.overlays.gameover_buttons

    @property
    def tutorial_btn_rect(self) -> pygame.Rect:
        return self.overlays.tutorial_btn_rect

    def reset_scroll(self) -> None:
        self.world.reset_scroll()
        self.hud.reset_banners()

    def update(self, game_speed: float, dt: float = 1.0 / 60.0) -> None:
        self.world.update(game_speed, dt=dt)
        self.hud.update(dt=dt)

    def draw_environment(
        self,
        screen: pygame.Surface,
        bg_index: int = 1,
        shake_offset: Tuple[int, int] = (0, 0),
        map_id: str = "valley",
    ) -> None:
        self.world.draw_environment(screen, bg_index=bg_index, shake_offset=shake_offset, map_id=map_id)

    def draw_score(
        self,
        screen: pygame.Surface,
        score: int,
        highscore: int,
        coins_run: int = 0,
        combo_mult: int = 1,
        extra_line: Optional[str] = None,
    ) -> None:
        self.hud.draw_score(
            screen,
            score=score,
            highscore=highscore,
            coins_run=coins_run,
            combo_mult=combo_mult,
            extra_line=extra_line,
        )

    def draw_buffs(
        self,
        screen: pygame.Surface,
        shield_timer: float = 0.0,
        speed_timer: float = 0.0,
        x2_timer: float = 0.0,
        sword_charges: int = 0,
        magnet_timer: float = 0.0,
        slowmo_timer: float = 0.0,
        double_jump_timer: float = 0.0,
        origin_x: int = 290,
        origin_y: int = 18,
    ) -> None:
        self.hud.draw_buffs(
            screen,
            shield_timer=shield_timer,
            speed_timer=speed_timer,
            x2_timer=x2_timer,
            sword_charges=sword_charges,
            magnet_timer=magnet_timer,
            slowmo_timer=slowmo_timer,
            double_jump_timer=double_jump_timer,
            origin_x=origin_x,
            origin_y=origin_y,
        )

    def draw_slowmo_overlay(self, screen: pygame.Surface) -> None:
        self.hud.draw_slowmo_overlay(screen)

    def draw_pause_button(
        self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None
    ) -> None:
        self.hud.draw_pause_button(screen, mouse_pos=mouse_pos)

    def is_pause_button_clicked(self, pos: Tuple[int, int]) -> bool:
        return self.hud.is_pause_button_clicked(pos)

    def queue_achievements(self, unlocked_list: list[dict[str, Any]]) -> None:
        self.hud.queue_achievements(unlocked_list)

    def trigger_milestone(self, score_value: int) -> None:
        self.hud.trigger_milestone(score_value)

    def trigger_biome_banner(
        self, map_name: str, accent_color: Tuple[int, int, int] = (255, 215, 70)
    ) -> None:
        self.hud.trigger_biome_banner(map_name, accent_color=accent_color)

    def draw_milestone_and_toasts(self, screen: pygame.Surface) -> None:
        self.hud.draw_milestone_and_toasts(screen)

    def draw_countdown(self, screen: pygame.Surface, remaining: float) -> None:
        self.overlays.draw_countdown(screen, remaining)

    def draw_tutorial_overlay(
        self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None
    ) -> None:
        self.overlays.draw_tutorial_overlay(screen, mouse_pos=mouse_pos)

    def draw_pause_menu(
        self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None
    ) -> None:
        self.overlays.draw_pause_menu(screen, mouse_pos=mouse_pos)

    def hit_test_pause(self, pos: Tuple[int, int]) -> Optional[str]:
        return self.overlays.hit_test_pause(pos)

    def draw_game_over(
        self,
        screen: pygame.Surface,
        score: int,
        highscore: int,
        is_new_record: bool = False,
        title_text: Optional[str] = None,
        title_color: Tuple[int, int, int] = GO_DANGER,
        stats_rows: Optional[list[Tuple[str, str]]] = None,
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        self.overlays.draw_game_over(
            screen,
            score=score,
            highscore=highscore,
            is_new_record=is_new_record,
            title_text=title_text,
            title_color=title_color,
            stats_rows=stats_rows,
            mouse_pos=mouse_pos,
        )

    def hit_test_gameover(self, pos: Tuple[int, int]) -> Optional[str]:
        return self.overlays.hit_test_gameover(pos)


__all__ = [
    "HUDRenderer",
    "OverlayRenderer",
    "UILayer",
    "WorldRenderer",
    "clear_game_cache",
    "clear_ui_cache",
]
