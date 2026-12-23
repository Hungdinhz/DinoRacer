"""
Menu Router - Bộ điều hướng trung tâm của toàn bộ màn hình Menu (Async, Pygbag-ready).
Phân phối việc vẽ và xử lý sang các module màn hình chuyên biệt trong `src/ui/screens/`.
"""
from __future__ import annotations

import asyncio
import random
from typing import Optional

import pygame

import config.settings as gs
from config.campaign import CHAPTERS
from config.skins import SKIN_CATALOG
from src.core.display import get_display_manager, get_virtual_mouse_pos, map_event_pos, present_frame
from src.core.i18n import t
from src.core.paths import is_web
from src.core.resources import get_character_sheet, load_ui_image, play_sound
from src.core.storage import get_settings
from src.core.utils import clear_menu_background_cache, get_cached_font, get_menu_background
from src.ui.screens.campaign_screen import (
    draw_campaign_screen,
    handle_campaign_click,
    handle_campaign_key,
)
from src.ui.screens.main_menu import draw_main_screen, get_main_entries
from src.ui.screens.mode_setup import (
    draw_solo_screen,
    get_solo_entries,
)
from src.ui.screens.progression_screens import (
    draw_achievements_screen,
    draw_info_screen,
    draw_stats_screen,
)
from src.ui.screens.online_lobby import draw_online_lobby_screen
from src.ui.screens.profile_screen import (
    close_rename_modal,
    draw_profile_screen,
    handle_profile_click,
    handle_profile_event,
)
from src.ui.screens.ai_lab_screen import draw_ai_lab_screen, get_ai_lab_entries
from src.ui.screens.quests_screen import draw_quests_screen, handle_quests_click
from src.ui.screens.settings_screen import (
    adjust_setting,
    draw_settings_screen,
    get_settings_rows,
)
from src.ui.screens.shop_screen import activate_shop_skin, draw_shop_screen, handle_shop_pack_click
from src.ui.screens.workshop_screen import draw_workshop_screen, handle_workshop_click
from src.ui.widgets import draw_status_toast, draw_top_bar


def clear_menu_cache() -> None:
    clear_menu_background_cache()


class MenuRouter:
    """Điều hướng toàn bộ màn hình menu của DinoRacer Ultimate."""

    STATE_MAIN = "main"
    STATE_CAMPAIGN = "campaign"
    STATE_WORKSHOP = "workshop"
    STATE_QUESTS = "quests"
    STATE_SOLO = "solo"
    STATE_SHOP = "shop"
    STATE_ACHIEVEMENTS = "achievements"
    STATE_STATS = "stats"
    STATE_SETTINGS = "settings"
    STATE_INFO = "info"
    STATE_AI_LAB = "ai_lab"
    STATE_PROFILE = "profile"
    STATE_ONLINE_LOBBY = "online_lobby"

    def __init__(self, screen: pygame.Surface, initial_state: str = STATE_MAIN) -> None:
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.dm = get_display_manager()

        self.font_title = get_cached_font("vn", 58, bold=True)
        self.font_sub = get_cached_font("vn", 34, bold=True)
        self.font_btn = get_cached_font("vn", 24, bold=True)
        self.font_small = get_cached_font("vn", 19)
        self.font_tiny = get_cached_font("vn", 16)

        self.state = initial_state
        self.selected = 0
        self.solo_tab = "solo"
        self.workshop_tab = "combat"
        self.workshop_selected_id = "boss_damage"
        self.ai_lab_model_idx = 0
        self.ai_lab_map = "valley"
        self.ai_lab_stage = 0
        self.ai_lab_steps = 100000
        self.ai_lab_resume = False
        self.selected_ai_type = "ppo"
        self.selected_bot_count = 2
        self.selected_pve_mode = "race"
        self.online_mode = "pve"
        self.ach_page = 0
        self.shop_page = 0
        self.campaign_chapter = 0
        self.campaign_stage_idx = 0
        self.status_msg = ""
        self.status_timer = 0.0
        self._anim_time = 0.0
        self._hover_scales: dict[int, float] = {}

        self._stars = [
            [
                random.uniform(0, gs.SCREEN_WIDTH),
                random.uniform(0, gs.SCREEN_HEIGHT * 0.72),
                random.uniform(1.5, 3.2),
                random.uniform(12.0, 32.0),
            ]
            for _ in range(32)
        ]

        self.gear_btn = pygame.Rect(gs.SCREEN_WIDTH - 62, 10, 40, 38)
        self.info_btn = pygame.Rect(gs.SCREEN_WIDTH - 112, 10, 40, 38)
        self.avatar_btn = pygame.Rect(gs.SCREEN_WIDTH - 162, 10, 38, 38)
        self.gear_icon = load_ui_image("gear.png", (24, 24))
        self.info_icon = load_ui_image("info.png", (24, 24))

        # Profile & Rename modal state
        self.profile_rename_open = False
        self.profile_name_input = ""
        self.profile_error_msg = ""
        self.profile_ok_msg = ""
        self._profile_rename_btn = pygame.Rect(0, 0, 0, 0)
        self._profile_avatar_rects: list[tuple[pygame.Rect, str]] = []
        self._profile_confirm_rect = pygame.Rect(0, 0, 0, 0)
        self._profile_cancel_rect = pygame.Rect(0, 0, 0, 0)

        self.back_btn = pygame.Rect(22, 10, 146, 36)
        self.ach_prev_btn = pygame.Rect(gs.SCREEN_WIDTH // 2 - 170, gs.SCREEN_HEIGHT - 66, 130, 42)
        self.ach_next_btn = pygame.Rect(gs.SCREEN_WIDTH // 2 + 40, gs.SCREEN_HEIGHT - 66, 130, 42)
        self.shop_prev_btn = pygame.Rect(gs.SCREEN_WIDTH // 2 - 180, 562, 130, 42)
        self.shop_next_btn = pygame.Rect(gs.SCREEN_WIDTH // 2 + 50, 562, 130, 42)

        self._button_rects: list[pygame.Rect] = []
        self._shop_rects: list[tuple[pygame.Rect, int]] = []
        self._option_pills: list[tuple[pygame.Rect, str, str]] = []

    def _set_state(self, new_state: str) -> None:
        if getattr(self, "profile_rename_open", False):
            close_rename_modal(self)
        self.state = new_state
        self.selected = 0
        self._hover_scales.clear()
        self._button_rects = []
        self._option_pills = []

    def _apply_pill_choice(self, group: str, value: str) -> None:
        s = get_settings()
        if group == "difficulty":
            s.difficulty = value
            s.save()
        elif group == "ai_difficulty":
            s.ai_difficulty = value
            s.save()
        elif group == "selected_map":
            s.selected_map = value
            s.save()
        elif group == "solo_tab":
            self.solo_tab = value if value in ("solo", "pve") else "solo"
            self.selected = 0
        elif group == "workshop_tab":
            self.workshop_tab = value if value in ("combat", "survival", "economy") else "combat"
        elif group == "ai_lab_model":
            self.ai_lab_model_idx = int(value) if value.isdigit() else 0
        elif group == "ai_lab_map":
            self.ai_lab_map = value
        elif group == "ai_lab_stage":
            self.ai_lab_stage = int(value) if value.isdigit() else 0
        elif group == "ai_lab_steps":
            self.ai_lab_steps = int(value) if value.isdigit() else 100000
        elif group == "ai_lab_resume":
            self.ai_lab_resume = (value == "1")
        elif group == "bot_count":
            self.selected_bot_count = max(1, min(3, int(value)))
        elif group == "pve_mode":
            self.selected_pve_mode = value if value in ("race", "boss") else "race"
        elif group == "online_mode":
            self.online_mode = value if value in ("pve", "pvp") else "pve"
        elif group == "ai_type":
            self.selected_ai_type = value
        play_sound("menu_click", volume=0.65)

    def _show_toast(self, msg: str) -> None:
        self.status_msg = msg
        self.status_timer = 2.6

    def _draw_background(self, dt: float) -> None:
        bg = get_menu_background(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT)
        self.screen.blit(bg, (0, 0))

        for star in self._stars:
            star[0] -= star[3] * dt
            if star[0] < -10:
                star[0] = gs.SCREEN_WIDTH + 10
                star[1] = random.uniform(20, gs.SCREEN_HEIGHT * 0.7)
            pygame.draw.circle(self.screen, (255, 235, 195), (int(star[0]), int(star[1])), int(star[2]))

        ground_y = gs.SCREEN_HEIGHT - 84
        pygame.draw.rect(self.screen, (34, 24, 52), (0, ground_y, gs.SCREEN_WIDTH, 84))
        pygame.draw.line(self.screen, (255, 195, 85), (0, ground_y), (gs.SCREEN_WIDTH, ground_y), 3)

        skin = get_settings().skin_dino
        frames = get_character_sheet(skin, "move", 6, 72, 72)
        if not frames:
            frames = get_character_sheet("dino", "move", 6, 72, 72)
        if frames:
            idx = int(self._anim_time * 10) % len(frames)
            dino_x = int((self._anim_time * 145) % (gs.SCREEN_WIDTH + 140)) - 70
            self.screen.blit(frames[idx], (dino_x, ground_y - 68))

    def _activate_current(self) -> Optional[str]:
        if self.state == self.STATE_MAIN:
            entries = get_main_entries()
            if 0 <= self.selected < len(entries):
                act = entries[self.selected][1]
                play_sound("menu_click", volume=0.7)
                if act == "campaign":
                    self._set_state(self.STATE_CAMPAIGN)
                elif act == "workshop":
                    self._set_state(self.STATE_WORKSHOP)
                elif act == "quests":
                    self._set_state(self.STATE_QUESTS)
                elif act == "solo":
                    self._set_state(self.STATE_SOLO)
                elif act == "online":
                    self._set_state(self.STATE_ONLINE_LOBBY)
                elif act == "shop":
                    self._set_state(self.STATE_SHOP)
                elif act == "achievements":
                    self._set_state(self.STATE_ACHIEVEMENTS)
                elif act == "stats":
                    self._set_state(self.STATE_STATS)
                elif act == "ai_lab":
                    self._set_state(self.STATE_AI_LAB)
                elif act == "Quit":
                    return "Quit"
        elif self.state == self.STATE_SOLO:
            entries = get_solo_entries(self)
            if 0 <= self.selected < len(entries):
                play_sound("menu_click", volume=0.7)
                return entries[self.selected][2]
        elif self.state == self.STATE_ONLINE_LOBBY:
            play_sound("menu_click", volume=0.7)
            action = "create" if self.selected == 0 else "quick"
            return f"ONLINE:{self.online_mode}:{action}"
        elif self.state == self.STATE_AI_LAB:
            entries = get_ai_lab_entries(self)
            if 0 <= self.selected < len(entries):
                play_sound("menu_click", volume=0.7)
                return entries[self.selected][2]
        elif self.state == self.STATE_SHOP:
            activate_shop_skin(self, self.selected)
        elif self.state == self.STATE_SETTINGS:
            rows = get_settings_rows(self)
            if 0 <= self.selected < len(rows):
                key = rows[self.selected][0]
                if key == "back":
                    play_sound("menu_click", volume=0.7)
                    self._set_state(self.STATE_MAIN)
                else:
                    adjust_setting(self, key, +1)
        return None

    def _render_active_screen(self, mouse_pos: tuple[int, int]) -> None:
        if self.state == self.STATE_MAIN:
            draw_main_screen(self)
        elif self.state == self.STATE_CAMPAIGN:
            draw_campaign_screen(self, mouse_pos)
        elif self.state == self.STATE_WORKSHOP:
            draw_workshop_screen(self, mouse_pos)
        elif self.state == self.STATE_QUESTS:
            draw_quests_screen(self, mouse_pos)
        elif self.state == self.STATE_SOLO:
            draw_solo_screen(self, mouse_pos)
        elif self.state == self.STATE_SHOP:
            draw_shop_screen(self, mouse_pos)
        elif self.state == self.STATE_ACHIEVEMENTS:
            draw_achievements_screen(self, mouse_pos)
        elif self.state == self.STATE_STATS:
            draw_stats_screen(self)
        elif self.state == self.STATE_SETTINGS:
            draw_settings_screen(self)
        elif self.state == self.STATE_INFO:
            draw_info_screen(self)
        elif self.state == self.STATE_AI_LAB:
            draw_ai_lab_screen(self, mouse_pos)
        elif self.state == self.STATE_PROFILE:
            draw_profile_screen(self, mouse_pos)
        elif self.state == self.STATE_ONLINE_LOBBY:
            draw_online_lobby_screen(self, mouse_pos)

    async def run(self) -> str:
        """Chạy vòng lặp menu async và trả về lựa chọn chế độ hoặc 'Quit'."""
        while True:
            dt = min(self.clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
            self._anim_time += dt
            if self.status_timer > 0.0:
                self.status_timer = max(0.0, self.status_timer - dt)
                if self.status_timer <= 0.0:
                    self.status_msg = ""

            mouse_pos = get_virtual_mouse_pos()

            prev_sel = self.selected
            if self.state == self.STATE_SHOP:
                for r, global_idx in self._shop_rects:
                    if r.collidepoint(mouse_pos):
                        self.selected = global_idx
                        break
            else:
                for i, r in enumerate(self._button_rects):
                    if r.collidepoint(mouse_pos):
                        self.selected = i
                        break
            if self.selected != prev_sel:
                play_sound("menu_hover", volume=0.45)

            for event in pygame.event.get():
                if self.dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    return "Quit"

                if self.state == self.STATE_PROFILE and handle_profile_event(self, event):
                    continue

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.state != self.STATE_MAIN:
                            play_sound("menu_click", volume=0.65)
                            self._set_state(self.STATE_MAIN)
                        elif not is_web():
                            return "Quit"
                        continue

                    if self.state == self.STATE_CAMPAIGN:
                        key_res = handle_campaign_key(self, event.key)
                        if key_res:
                            return key_res
                    elif self.state == self.STATE_ACHIEVEMENTS:
                        if event.key in (pygame.K_LEFT, pygame.K_a):
                            self.ach_page = max(0, self.ach_page - 1)
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            self.ach_page += 1
                            play_sound("menu_hover", volume=0.45)
                    elif self.state == self.STATE_SHOP:
                        if event.key in (pygame.K_LEFT, pygame.K_a):
                            self.selected = (self.selected - 1) % len(SKIN_CATALOG)
                            self.shop_page = self.selected // 4
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            self.selected = (self.selected + 1) % len(SKIN_CATALOG)
                            self.shop_page = self.selected // 4
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            activate_shop_skin(self, self.selected)
                    elif self.state == self.STATE_SETTINGS:
                        rows = get_settings_rows(self)
                        if event.key in (pygame.K_UP, pygame.K_w):
                            self.selected = (self.selected - 1) % len(rows)
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_DOWN, pygame.K_s):
                            self.selected = (self.selected + 1) % len(rows)
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_LEFT, pygame.K_a):
                            key = rows[self.selected][0]
                            if key != "back":
                                adjust_setting(self, key, -1)
                        elif event.key in (pygame.K_RIGHT, pygame.K_d):
                            key = rows[self.selected][0]
                            if key != "back":
                                adjust_setting(self, key, +1)
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            res = self._activate_current()
                            if res:
                                return res
                    elif self._button_rects:
                        n = len(self._button_rects)
                        if event.key in (pygame.K_UP, pygame.K_w):
                            step = 2 if self.state == self.STATE_MAIN else 1
                            self.selected = (self.selected - step) % n
                            play_sound("menu_hover", volume=0.45)
                        elif event.key in (pygame.K_DOWN, pygame.K_s):
                            step = 2 if self.state == self.STATE_MAIN else 1
                            self.selected = (self.selected + step) % n
                            play_sound("menu_hover", volume=0.45)
                        elif self.state == self.STATE_MAIN and event.key in (
                            pygame.K_LEFT,
                            pygame.K_RIGHT,
                            pygame.K_a,
                            pygame.K_d,
                        ):
                            self.selected = (self.selected ^ 1) if (self.selected ^ 1) < n else self.selected
                            play_sound("menu_hover", volume=0.45)
                        elif self.state == self.STATE_SOLO and event.key in (
                            pygame.K_LEFT,
                            pygame.K_RIGHT,
                            pygame.K_a,
                            pygame.K_d,
                        ):
                            delta = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
                            adjust_setting(self, "difficulty", delta)
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            res = self._activate_current()
                            if res:
                                return res

                click_pos: Optional[tuple[int, int]] = None
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    click_pos = map_event_pos(event.pos)
                elif event.type == pygame.FINGERDOWN:
                    click_pos = self.dm.finger_to_virtual(event.x, event.y)

                if click_pos is not None:
                    if self.avatar_btn.collidepoint(click_pos):
                        play_sound("menu_click", volume=0.7)
                        self._set_state(
                            self.STATE_MAIN if self.state == self.STATE_PROFILE else self.STATE_PROFILE
                        )
                        continue
                    if self.gear_btn.collidepoint(click_pos):
                        play_sound("menu_click", volume=0.7)
                        self._set_state(
                            self.STATE_MAIN if self.state == self.STATE_SETTINGS else self.STATE_SETTINGS
                        )
                        continue
                    if self.info_btn.collidepoint(click_pos):
                        play_sound("menu_click", volume=0.7)
                        self._set_state(
                            self.STATE_MAIN if self.state == self.STATE_INFO else self.STATE_INFO
                        )
                        continue
                    if self.state != self.STATE_MAIN and self.back_btn.collidepoint(click_pos):
                        play_sound("menu_click", volume=0.7)
                        self._set_state(self.STATE_MAIN)
                        continue

                    pill_hit = False
                    for pr, group, val in self._option_pills:
                        if pr.collidepoint(click_pos):
                            self._apply_pill_choice(group, val)
                            pill_hit = True
                            break
                    if pill_hit:
                        continue

                    if self.state == self.STATE_CAMPAIGN:
                        camp_res = handle_campaign_click(self, click_pos)
                        if camp_res:
                            return camp_res
                        continue

                    if self.state == self.STATE_WORKSHOP:
                        handle_workshop_click(self, click_pos)
                        continue

                    if self.state == self.STATE_QUESTS:
                        handle_quests_click(self, click_pos)
                        continue

                    if self.state == self.STATE_PROFILE:
                        handle_profile_click(self, click_pos)
                        continue

                    if self.state == self.STATE_ACHIEVEMENTS:
                        if self.ach_prev_btn.collidepoint(click_pos):
                            self.ach_page = max(0, self.ach_page - 1)
                            play_sound("menu_click", volume=0.6)
                        elif self.ach_next_btn.collidepoint(click_pos):
                            self.ach_page += 1
                            play_sound("menu_click", volume=0.6)
                        continue

                    if self.state == self.STATE_SHOP:
                        if handle_shop_pack_click(self, click_pos):
                            continue
                        total_pages = max(1, (len(SKIN_CATALOG) + 3) // 4)
                        if self.shop_prev_btn.collidepoint(click_pos):
                            self.shop_page = (self.shop_page - 1) % total_pages
                            self.selected = self.shop_page * 4
                            play_sound("menu_click", volume=0.6)
                        elif self.shop_next_btn.collidepoint(click_pos):
                            self.shop_page = (self.shop_page + 1) % total_pages
                            self.selected = self.shop_page * 4
                            play_sound("menu_click", volume=0.6)
                        else:
                            for r, global_idx in self._shop_rects:
                                if r.collidepoint(click_pos):
                                    self.selected = global_idx
                                    activate_shop_skin(self, global_idx)
                                    break
                        continue

                    for i, r in enumerate(self._button_rects):
                        if r.collidepoint(click_pos):
                            self.selected = i
                            res = self._activate_current()
                            if res:
                                return res
                            break

            self._draw_background(dt)
            self._render_active_screen(mouse_pos)
            draw_top_bar(
                self.screen,
                is_main_state=(self.state == self.STATE_MAIN),
                mouse_pos=mouse_pos,
                back_btn=self.back_btn,
                info_btn=self.info_btn,
                gear_btn=self.gear_btn,
                info_icon=self.info_icon,
                gear_icon=self.gear_icon,
                font_small=self.font_small,
                font_btn=self.font_btn,
                avatar_btn=self.avatar_btn,
            )
            draw_status_toast(self.screen, self.font_small, self.status_msg)

            present_frame()
            await asyncio.sleep(0)


# Friendly alias
Menu = MenuRouter
