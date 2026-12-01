"""
Versus Modes - Chế độ thi đấu chia đôi màn hình:
- PVE: Người chơi đấu AI (NEAT / Supervised / Hybrid)
- PVP: 2 người chơi cùng bàn phím (P1: Space/↑/↓/T vs P2: W/S/F)
Cả hai hỗ trợ chọn chướng ngại vật 2 làn Giống Nhau (SharedTrack) hoặc Khác Nhau.
"""
from __future__ import annotations

import asyncio
from typing import Optional

import pygame

import config.settings as gs
from config.maps import get_map_config
from src.ai.inference import AIOpponent
from src.core.display import get_display_manager, get_virtual_mouse_pos, map_event_pos, present_frame
from src.core.i18n import t
from src.core.resources import play_sound
from src.core.storage import get_profile, get_settings
from src.core.utils import GO_DANGER, GO_GREEN, GO_RED
from src.gameplay.lane import LANE_HEIGHT, LaneGame
from src.gameplay.track import SharedTrack
from src.ui import UILayer
from src.ui.touch import TouchControlsOverlay


async def run_pve_mode(
    screen: pygame.Surface,
    ai_type: str = "hybrid",
    same_obstacles: Optional[bool] = None,
) -> str:
    """Thi đấu chia đôi màn hình Người chơi vs AI (hỗ trợ 2 làn giống nhau hoặc khác nhau)."""
    clock = pygame.time.Clock()
    dm = get_display_manager()
    settings = get_settings()
    diff_mult = settings.get_difficulty_multiplier()
    sync_same = (settings.lane_sync == "same") if same_obstacles is None else bool(same_obstacles)
    ai_label = f"{t('ai_label')} ({ai_type.upper()})"

    def _create_match():
        sel_map = getattr(settings, "selected_map", "valley")
        match_map = "valley" if sel_map == "cycle" else get_map_config(sel_map).id
        shared = SharedTrack(difficulty_mult=diff_mult, map_id=match_map) if sync_same else None
        p_lane = LaneGame(
            0,
            "human",
            label=t("player"),
            dino_folder=settings.skin_dino,
            collect_data=True,
            difficulty_mult=diff_mult,
            track=shared,
            map_id=match_map,
        )
        a_lane = LaneGame(
            1,
            "ai",
            label=ai_label,
            dino_folder="ai_dino",
            collect_data=False,
            difficulty_mult=diff_mult,
            track=shared,
            map_id=match_map,
        )
        opp = AIOpponent(ai_type=ai_type, difficulty=settings.ai_difficulty)
        return p_lane, a_lane, opp

    player_lane, ai_lane, ai_opponent = _create_match()
    ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
    touch = TouchControlsOverlay(show_sword=True)
    countdown = gs.COUNTDOWN_DURATION
    paused = False
    result_recorded = False
    match_over = False
    winner_title = ""
    winner_col = GO_RED
    is_new_rec = False

    while True:
        dt = min(clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
        touch.reset_frame_flags()
        mouse_pos = get_virtual_mouse_pos()

        for event in pygame.event.get():
            if dm.handle_window_event(event):
                continue
            if event.type == pygame.QUIT:
                player_lane.flush_collected_data()
                return "quit_app"

            if paused:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                        paused = False
                        play_sound("pause", volume=0.6)
                    elif event.key == pygame.K_r:
                        player_lane.flush_collected_data()
                        player_lane, ai_lane, ai_opponent = _create_match()
                        countdown, paused, result_recorded, match_over = (
                            gs.COUNTDOWN_DURATION,
                            False,
                            False,
                            False,
                        )
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    act = ui.hit_test_pause(map_event_pos(event.pos))
                    if act == "resume":
                        paused = False
                    elif act == "restart":
                        player_lane.flush_collected_data()
                        player_lane, ai_lane, ai_opponent = _create_match()
                        countdown, paused, result_recorded, match_over = (
                            gs.COUNTDOWN_DURATION,
                            False,
                            False,
                            False,
                        )
                    elif act == "menu":
                        player_lane.flush_collected_data()
                        return "menu"
                continue

            if match_over:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_r, pygame.K_SPACE, pygame.K_RETURN):
                        play_sound("menu_click", volume=0.7)
                        player_lane, ai_lane, ai_opponent = _create_match()
                        countdown, result_recorded, match_over = gs.COUNTDOWN_DURATION, False, False
                    elif event.key == pygame.K_ESCAPE:
                        play_sound("menu_click", volume=0.7)
                        return "menu"
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    act = ui.hit_test_gameover(map_event_pos(event.pos))
                    if act == "restart":
                        play_sound("menu_click", volume=0.7)
                        player_lane, ai_lane, ai_opponent = _create_match()
                        countdown, result_recorded, match_over = gs.COUNTDOWN_DURATION, False, False
                    elif act == "menu":
                        play_sound("menu_click", volume=0.7)
                        return "menu"
                continue

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if ui.is_pause_button_clicked(map_event_pos(event.pos)):
                    paused = True
                    touch.clear_all()
                    play_sound("pause", volume=0.7)
                    continue

            if touch.handle_event(event, sword_charges=player_lane.dino.sword_charges):
                continue

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    player_lane.dino.jump_press()
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    player_lane.dino.duck(True)
                elif event.key == pygame.K_t:
                    player_lane.try_sword_slash()
                elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                    paused = True
                    touch.clear_all()
                    play_sound("pause", volume=0.7)
            elif event.type == pygame.KEYUP:
                if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    player_lane.dino.jump_release()
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    player_lane.dino.duck(False)

        if not paused and not match_over:
            if touch.jump_just_pressed:
                player_lane.dino.jump_press()
            if touch.jump_just_released:
                player_lane.dino.jump_release()
            if touch.duck_state_changed:
                player_lane.dino.duck(touch.is_ducking)
            if touch.sword_just_pressed:
                player_lane.try_sword_slash()

            if countdown > 0.0:
                countdown = max(0.0, countdown - dt)
            else:
                keys = pygame.key.get_pressed()
                p_jump_held = bool(
                    keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w] or touch.is_jumping_held
                )
                player_lane.update(jump_held=p_jump_held, dt=dt)

                if not ai_lane.game_over:
                    ai_act = ai_opponent.predict(
                        ai_lane.dino,
                        ai_lane.obstacles,
                        ai_lane.game_speed,
                        ground_y=ai_lane.dino.ground_y,
                        dt=dt,
                    )
                    if ai_lane.dino.sword_charges > 0:
                        for obs in ai_lane.obstacles:
                            if 0 < (obs.x - (ai_lane.dino.x + ai_lane.dino.width)) < 110:
                                ai_lane.try_sword_slash()
                                break
                    ai_lane.update(action=ai_act, jump_held=False, dt=dt)
                else:
                    ai_lane.update(dt=dt)

                if player_lane.game_over and ai_lane.game_over:
                    match_over = True
                    if not result_recorded:
                        result_recorded = True
                        samples_saved = player_lane.flush_collected_data()
                        if player_lane.score > ai_lane.score:
                            winner_title, winner_col, won_pve = t("you_win"), GO_GREEN, True
                            play_sound("victory", volume=0.85)
                        elif ai_lane.score > player_lane.score:
                            winner_title, winner_col, won_pve = t("ai_wins"), GO_DANGER, False
                            play_sound("gameover", volume=0.8)
                        else:
                            winner_title, winner_col, won_pve = t("draw"), GO_RED, None
                            play_sound("score", volume=0.75)
                        profile = get_profile()
                        profile.update_highscore("ai", ai_lane.score)
                        is_new_rec, newly = profile.record_game_result(
                            mode="pve",
                            score=player_lane.score,
                            obstacles_dodged=player_lane.obstacles_dodged,
                            coins_earned=player_lane.coins_earned + (10 if won_pve else 0),
                            won_pve=won_pve,
                            training_samples_added=samples_saved,
                            maps_visited=[player_lane.map_id],
                            chests_opened=player_lane.chests_opened,
                            double_jumps_used=player_lane.double_jumps_used,
                            cyber_score=player_lane.score if player_lane.map_id == "cyber" else 0,
                        )
                        if newly:
                            ui.queue_achievements(newly)

        if not paused and match_over:
            player_lane.update(dt=dt)
            ai_lane.update(dt=dt)

        ui.update(0.0, dt=dt)

        player_lane.draw(screen, 0)
        pygame.draw.rect(screen, (255, 215, 70), (0, LANE_HEIGHT, gs.SCREEN_WIDTH, gs.LANE_DIVIDER_HEIGHT))
        ai_lane.draw(screen, LANE_HEIGHT + gs.LANE_DIVIDER_HEIGHT)
        ui.draw_pause_button(screen, mouse_pos=mouse_pos)
        ui.draw_milestone_and_toasts(screen)

        if not paused and not match_over:
            touch.draw(screen, sword_charges=player_lane.dino.sword_charges)
        if countdown > 0.0:
            ui.draw_countdown(screen, countdown)
        elif paused:
            ui.draw_pause_menu(screen, mouse_pos=mouse_pos)
        elif match_over:
            ui.draw_game_over(
                screen,
                score=player_lane.score,
                highscore=get_profile().get_highscore("pve"),
                is_new_record=is_new_rec,
                title_text=winner_title,
                title_color=winner_col,
                stats_rows=[
                    (t("player"), str(player_lane.score)),
                    (ai_label, str(ai_lane.score)),
                    (t("coins_earned"), f"+{player_lane.coins_earned}"),
                ],
                mouse_pos=mouse_pos,
            )

        present_frame()
        await asyncio.sleep(0)


async def run_pvp_mode(screen: pygame.Surface, same_obstacles: Optional[bool] = None) -> str:
    """Thi đấu 2 người trên cùng máy: P1 (Space/↑/↓/T) vs P2 (W/S/F), hỗ trợ 2 làn giống/khác nhau."""
    clock = pygame.time.Clock()
    dm = get_display_manager()
    settings = get_settings()
    diff_mult = settings.get_difficulty_multiplier()
    sync_same = (settings.lane_sync == "same") if same_obstacles is None else bool(same_obstacles)
    p1_skin = settings.skin_dino
    p2_skin = "dino2" if p1_skin != "dino2" else "dino3"

    def _create_pvp():
        sel_map = getattr(settings, "selected_map", "valley")
        match_map = "valley" if sel_map == "cycle" else get_map_config(sel_map).id
        shared = SharedTrack(difficulty_mult=diff_mult, map_id=match_map) if sync_same else None
        l1 = LaneGame(
            0,
            "human",
            label=f"{t('player_1')} (↑/↓/T)",
            dino_folder=p1_skin,
            difficulty_mult=diff_mult,
            track=shared,
            map_id=match_map,
        )
        l2 = LaneGame(
            1,
            "human",
            label=f"{t('player_2')} (W/S/F)",
            dino_folder=p2_skin,
            difficulty_mult=diff_mult,
            track=shared,
            map_id=match_map,
        )
        return l1, l2

    lane1, lane2 = _create_pvp()
    ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
    countdown = gs.COUNTDOWN_DURATION
    paused = False
    match_over = False
    winner_title = ""
    winner_col = GO_RED

    while True:
        dt = min(clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
        mouse_pos = get_virtual_mouse_pos()

        for event in pygame.event.get():
            if dm.handle_window_event(event):
                continue
            if event.type == pygame.QUIT:
                return "quit_app"

            if paused:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                        paused = False
                        play_sound("pause", volume=0.6)
                    elif event.key == pygame.K_r:
                        lane1, lane2 = _create_pvp()
                        countdown, paused, match_over = gs.COUNTDOWN_DURATION, False, False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    act = ui.hit_test_pause(map_event_pos(event.pos))
                    if act == "resume":
                        paused = False
                    elif act == "restart":
                        lane1, lane2 = _create_pvp()
                        countdown, paused, match_over = gs.COUNTDOWN_DURATION, False, False
                    elif act == "menu":
                        return "menu"
                continue

            if match_over:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_r, pygame.K_RETURN):
                        play_sound("menu_click", volume=0.7)
                        lane1, lane2 = _create_pvp()
                        countdown, match_over = gs.COUNTDOWN_DURATION, False
                    elif event.key == pygame.K_ESCAPE:
                        play_sound("menu_click", volume=0.7)
                        return "menu"
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    act = ui.hit_test_gameover(map_event_pos(event.pos))
                    if act == "restart":
                        lane1, lane2 = _create_pvp()
                        countdown, match_over = gs.COUNTDOWN_DURATION, False
                    elif act == "menu":
                        return "menu"
                continue

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if ui.is_pause_button_clicked(map_event_pos(event.pos)):
                    paused = True
                    play_sound("pause", volume=0.7)
                    continue

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_SPACE, pygame.K_UP):
                    lane1.dino.jump_press()
                elif event.key == pygame.K_DOWN:
                    lane1.dino.duck(True)
                elif event.key == pygame.K_t:
                    lane1.try_sword_slash()
                elif event.key == pygame.K_w:
                    lane2.dino.jump_press()
                elif event.key == pygame.K_s:
                    lane2.dino.duck(True)
                elif event.key == pygame.K_f:
                    lane2.try_sword_slash()
                elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                    paused = True
                    play_sound("pause", volume=0.7)
            elif event.type == pygame.KEYUP:
                if event.key in (pygame.K_SPACE, pygame.K_UP):
                    lane1.dino.jump_release()
                elif event.key == pygame.K_DOWN:
                    lane1.dino.duck(False)
                elif event.key == pygame.K_w:
                    lane2.dino.jump_release()
                elif event.key == pygame.K_s:
                    lane2.dino.duck(False)

        if not paused and not match_over:
            if countdown > 0.0:
                countdown = max(0.0, countdown - dt)
            else:
                keys = pygame.key.get_pressed()
                lane1.update(jump_held=bool(keys[pygame.K_SPACE] or keys[pygame.K_UP]), dt=dt)
                lane2.update(jump_held=bool(keys[pygame.K_w]), dt=dt)
                if lane1.game_over and lane2.game_over:
                    match_over = True
                    if lane1.score > lane2.score:
                        winner_title, winner_col = t("p1_wins"), GO_GREEN
                    elif lane2.score > lane1.score:
                        winner_title, winner_col = t("p2_wins"), (80, 200, 255)
                    else:
                        winner_title, winner_col = t("draw"), GO_RED
                    play_sound("victory", volume=0.8)

        if not paused and match_over:
            lane1.update(dt=dt)
            lane2.update(dt=dt)

        lane1.draw(screen, 0)
        pygame.draw.rect(screen, (255, 215, 70), (0, LANE_HEIGHT, gs.SCREEN_WIDTH, gs.LANE_DIVIDER_HEIGHT))
        lane2.draw(screen, LANE_HEIGHT + gs.LANE_DIVIDER_HEIGHT)
        ui.draw_pause_button(screen, mouse_pos=mouse_pos)

        if countdown > 0.0:
            ui.draw_countdown(screen, countdown)
        elif paused:
            ui.draw_pause_menu(screen, mouse_pos=mouse_pos)
        elif match_over:
            ui.draw_game_over(
                screen,
                score=max(lane1.score, lane2.score),
                highscore=max(lane1.score, lane2.score),
                is_new_record=False,
                title_text=winner_title,
                title_color=winner_col,
                stats_rows=[
                    (t("player_1"), str(lane1.score)),
                    (t("player_2"), str(lane2.score)),
                ],
                mouse_pos=mouse_pos,
            )

        present_frame()
        await asyncio.sleep(0)
