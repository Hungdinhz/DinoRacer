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

    def draw_environment_camera(
        self,
        screen: pygame.Surface,
        camera_x: float = 0.0,
        camera_y: float = 0.0,
        map_id: str = "valley",
        is_underground: bool = False,
    ) -> None:
        self.world.draw_environment_camera(
            screen,
            camera_x=camera_x,
            camera_y=camera_y,
            map_id=map_id,
            is_underground=is_underground,
        )

    def draw_score(
        self,
        screen: pygame.Surface,
        score: int,
        highscore: int,
        coins_run: int = 0,
        combo_mult: int = 1,
        extra_line: Optional[str] = None,
        style_rank: str = "",
        style_bonus_pct: int = 0,
    ) -> None:
        self.hud.draw_score(
            screen,
            score=score,
            highscore=highscore,
            coins_run=coins_run,
            combo_mult=combo_mult,
            extra_line=extra_line,
            style_rank=style_rank,
            style_bonus_pct=style_bonus_pct,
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

    def draw_skill_and_fever_bars(
        self,
        screen: pygame.Surface,
        skill_energy: float,
        skill_active_ratio: float,
        skill_name: str,
        skill_color: Tuple[int, int, int],
        fever_gauge: float,
        fever_active_ratio: float,
        skill_max_energy: float = gs.SKILL_MAX_ENERGY,
        fever_max_gauge: float = gs.FEVER_MAX,
        dash_cd: float = 0.0,
        dash_max_cd: float = gs.PLAT_DASH_COOLDOWN,
    ) -> None:
        self.hud.draw_skill_and_fever_bars(
            screen,
            skill_energy=skill_energy,
            skill_active_ratio=skill_active_ratio,
            skill_name=skill_name,
            skill_color=skill_color,
            fever_gauge=fever_gauge,
            fever_active_ratio=fever_active_ratio,
            skill_max_energy=skill_max_energy,
            fever_max_gauge=fever_max_gauge,
            dash_cd=dash_cd,
            dash_max_cd=dash_max_cd,
        )

    def draw_story_hud(
        self,
        screen: pygame.Surface,
        hp: int,
        max_hp: int,
        stage_label: str,
        progress_ratio: float,
        boss_name: Optional[str] = None,
        boss_hp: int = 0,
        boss_max_hp: int = 1,
        boss_enraged: bool = False,
        bar_color: Tuple[int, int, int] = (80, 225, 145),
    ) -> None:
        self.hud.draw_story_hud(
            screen,
            hp=hp,
            max_hp=max_hp,
            stage_label=stage_label,
            progress_ratio=progress_ratio,
            boss_name=boss_name,
            boss_hp=boss_hp,
            boss_max_hp=boss_max_hp,
            boss_enraged=boss_enraged,
            bar_color=bar_color,
        )

    def draw_platformer_hud(
        self,
        screen: pygame.Surface,
        hp: int = 3,
        max_hp: int = 3,
        star_coins: Optional[list[bool]] = None,
        show_hearts: bool = False,
        show_star_coins: bool = True,
        stomp_combo: int = 0,
        checkpoint_reached: bool = False,
        is_autoscroll: bool = False,
    ) -> None:
        self.hud.draw_platformer_hud(
            screen,
            hp=hp,
            max_hp=max_hp,
            star_coins=star_coins,
            show_hearts=show_hearts,
            show_star_coins=show_star_coins,
            stomp_combo=stomp_combo,
            checkpoint_reached=checkpoint_reached,
            is_autoscroll=is_autoscroll,
        )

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
        self,
        map_name: str,
        accent_color: Tuple[int, int, int] = (255, 215, 70),
        raw_text: bool = False,
    ) -> None:
        self.hud.trigger_biome_banner(map_name, accent_color=accent_color, raw_text=raw_text)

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

    def draw_dialogue_box(
        self,
        screen: pygame.Surface,
        speaker: str,
        line_text: str,
        accent_color: Tuple[int, int, int] = (255, 215, 70),
        step_label: str = "",
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        self.overlays.draw_dialogue_box(
            screen,
            speaker=speaker,
            line_text=line_text,
            accent_color=accent_color,
            step_label=step_label,
            mouse_pos=mouse_pos,
        )

    def is_dialogue_skip_clicked(self, pos: Tuple[int, int]) -> bool:
        return self.overlays.is_dialogue_skip_clicked(pos)

    def draw_story_victory(
        self,
        screen: pygame.Surface,
        stage_label: str,
        stars: int,
        coins_earned: int,
        gems_earned: int,
        has_next: bool,
        can_double_coins: bool,
        has_remove_ads: bool = False,
        unlocked_skin_name: Optional[str] = None,
        is_true_ending: bool = False,
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        self.overlays.draw_story_victory(
            screen,
            stage_label=stage_label,
            stars=stars,
            coins_earned=coins_earned,
            gems_earned=gems_earned,
            has_next=has_next,
            can_double_coins=can_double_coins,
            has_remove_ads=has_remove_ads,
            unlocked_skin_name=unlocked_skin_name,
            is_true_ending=is_true_ending,
            mouse_pos=mouse_pos,
        )

    def hit_test_story_victory(self, pos: Tuple[int, int]) -> Optional[str]:
        return self.overlays.hit_test_story_victory(pos)

    def draw_story_defeat(
        self,
        screen: pygame.Surface,
        stage_label: str,
        can_revive: bool,
        gems_balance: int,
        revive_gem_cost: int = 5,
        has_remove_ads: bool = False,
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        self.overlays.draw_story_defeat(
            screen,
            stage_label=stage_label,
            can_revive=can_revive,
            gems_balance=gems_balance,
            revive_gem_cost=revive_gem_cost,
            has_remove_ads=has_remove_ads,
            mouse_pos=mouse_pos,
        )

    def hit_test_story_defeat(self, pos: Tuple[int, int]) -> Optional[str]:
        return self.overlays.hit_test_story_defeat(pos)


__all__ = [
    "HUDRenderer",
    "OverlayRenderer",
    "UILayer",
    "WorldRenderer",
    "clear_game_cache",
    "clear_ui_cache",
]
