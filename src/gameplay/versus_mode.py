"""
Single-Lane Multi-Actor Versus Engine (PvE & PvP & Online Hook).
Replaces legacy 2-lane split-screen completely:
- All actors (local player, remote players, AI bots) share ONE Mario Platformer world (`WorldSim`).
- Players pass through each other physically (no solid collision); PvP combat occurs via rules.
- Visual distinction:
  * Local player: opacity 100% (alpha 255), rendered on top, golden downward chevron marker '▼'.
  * Other players & bots: opacity ~60% (alpha 155).
  * Centered outlined nameplate above scaled hitbox (truncated >14 chars with '…'); bots show '[BOT]'.
- Camera smoothly follows the local player.
"""
from __future__ import annotations

import asyncio
import math
import random
from typing import Any, Optional

import pygame

import config.settings as gs
from config.maps import get_map_config
from src.core.display import get_display_manager, get_virtual_mouse_pos, map_event_pos, present_frame
from src.core.i18n import t
from src.core.resources import get_boss_sheet, get_character_sheet, get_enemy_sheet, get_item_sprite, load_image, play_sound
from src.core.storage import get_profile, get_settings
from src.core.utils import GO_DANGER, GO_GREEN, GO_RED, get_cached_font, get_overlay_surface
from src.entities.level_tiles import BIOME_TILE_PALETTES, TileMap, TileType
from src.gameplay.camera import Camera2D
from src.gameplay.level_builder import (
    GROUND_ROW,
    LEVEL_ROWS,
    TS,
    build_boss_arena,
    build_solo_platformer_level,
    room_to_world_sim,
)
from src.sim.constants import SIM_DT, TileId
from src.sim.sim_types import SimEvent, SimInput, SimPlayer
from src.sim.world_sim import WorldSim
from src.ui import UILayer
from src.ui.overlays import draw_nameplate

REMOTE_ALPHA: int = 155  # ~0.61 opacity (strictly inside 0.55-0.65 spec)
LOCAL_ALPHA: int = 255
BOT_NAMES: tuple[str, ...] = (
    "RexBot",
    "SlimeAI",
    "VeloRunner",
    "NovaBot",
    "ByteHop",
    "CapyZero",
    "TerraBot",
)


def _simple_bot_step(sim: WorldSim, bot: SimPlayer, tick: int, difficulty: str = "normal") -> SimInput:
    """Lightweight temporary bot driver until Stage 6 BotAgent (ONNX + fair 36-dim fallback) attaches."""
    try:
        from src.ai.bot_agent import get_shared_fallback_input
        return get_shared_fallback_input(sim, bot.player_id, difficulty=difficulty)
    except Exception:
        pass

    # Basic fair forward movement + jump obstacles/gaps
    move_x = 1
    jump_pressed = False
    jump_held = False
    sword = False
    col_ahead = int((bot.hb_cx + 44) // TILE_SIZE_REF)
    foot_row = int(bot.hb_bottom // TILE_SIZE_REF)
    if sim.tilemap.is_solid(col_ahead, foot_row - 1) and bot.is_on_ground:
        jump_pressed = True
        jump_held = True
    if foot_row < sim.tilemap.rows and not sim.tilemap.is_solid(col_ahead, foot_row) and bot.is_on_ground:
        jump_pressed = True
        jump_held = True
    if sim.boss is not None and sim.boss.alive:
        if sim.boss.x < bot.hb_cx - 40:
            move_x = -1
        elif sim.boss.x > bot.hb_cx + 40:
            move_x = 1
        if tick % 38 == 0 and bot.is_on_ground:
            jump_pressed = True
            jump_held = True
        if abs(sim.boss.x - bot.hb_cx) < 130:
            sword = True
    for en in sim.enemies:
        if en.alive and 0 < (en.x - bot.hb_cx) < 100 and abs(en.y - (bot.hb_bottom - 40)) < 70:
            if bot.is_on_ground:
                jump_pressed = True
                jump_held = True
            if bot.sword_charges > 0:
                sword = True
            break
    if difficulty == "easy" and (tick % 17 == 0):
        move_x = 0
    return SimInput(
        move_x=move_x,
        jump_pressed=jump_pressed,
        jump_held=jump_held,
        sword_pressed=sword,
    )


TILE_SIZE_REF = gs.TILE_SIZE


def _sync_tilemap_visual_from_sim(tilemap: TileMap, sim: WorldSim) -> None:
    """Mirror block state changes (e.g., shattered brick / used ?) from WorldSim into visual TileMap."""
    for (col, row), sblk in list(sim.tilemap.blocks.items()):
        vblk = tilemap.blocks.get((col, row))
        if vblk is not None:
            vblk.bump_offset = sblk.bump_offset
            vblk.tile_type = sblk.tile_type
            tilemap.grid[row][col] = sblk.tile_type
    for c, r, new_tt in list(sim.tilemap.changed_blocks):
        if tilemap.in_bounds(c, r):
            tilemap.grid[r][c] = new_tt
            if new_tt == int(TileId.EMPTY):
                tilemap.blocks.pop((c, r), None)
            elif new_tt == int(TileId.USED_BLOCK) and (c, r) in tilemap.blocks:
                tilemap.blocks[(c, r)].tile_type = int(TileType.USED_BLOCK)
    sim.tilemap.changed_blocks.clear()


def _draw_sim_player(
    screen: pygame.Surface,
    p: SimPlayer,
    cam_offset: tuple[int, int],
    is_local: bool,
    anim_time: float,
) -> None:
    """Render one SimPlayer with exact scale alignment, shadow, optional shield ring, opacity & nameplate."""
    if not p.alive:
        return
    ox, oy = int(round(cam_offset[0])), int(round(cam_offset[1]))
    scale_val = 2.0 if p.is_big else 1.0
    aabb = p.get_aabb()
    hb_rect = pygame.Rect(int(round(aabb.x)), int(round(aabb.y)), int(round(aabb.w)), int(round(aabb.h)))
    alpha = LOCAL_ALPHA if is_local else REMOTE_ALPHA

    # Shadow ellipse underneath actor
    sw = int(round(48 * scale_val))
    sh = max(6, int(round(10 * scale_val * 0.7)))
    pygame.draw.ellipse(
        screen,
        (20, 18, 28),
        (int(round(hb_rect.centerx - sw * 0.5 - ox)), int(round(hb_rect.bottom - 5 - oy)), sw, sh),
    )

    if p.invuln_timer > 0.0 and int(p.invuln_timer * 18) % 2 == 0:
        # Still render nameplate softly during blink
        draw_nameplate(screen, hb_rect.centerx - ox, hb_rect.top - oy, p.name, is_local=is_local, is_bot=p.is_bot)
        return

    # Visual-only shield/FEVER aura (NEVER hitbox)
    cx = int(round(hb_rect.centerx - ox))
    cy = int(round(hb_rect.centery - oy))
    if p.has_shield:
        rad = int(max(hb_rect.w, hb_rect.h) * 0.62) + int(math.sin(anim_time * 6.0) * 2)
        pygame.draw.circle(screen, (80, 225, 255), (cx, cy), rad, 3)
    if p.is_fever:
        rad = int(max(hb_rect.w, hb_rect.h) * 0.70) + int(math.cos(anim_time * 10.0) * 3)
        pygame.draw.circle(screen, (255, 215, 75), (cx, cy), rad, 3)

    anim = p.anim_name()
    num_frames = {"idle": 3, "move": 6, "jump": 4, "bow": 6}.get(anim, 3)
    tw = int(round(80 * (1.08 if anim == "bow" else 1.0) * scale_val))
    th = int(round(80 * (0.72 if anim == "bow" else 1.0) * scale_val))
    frames = get_character_sheet(p.skin_id, anim, num_frames, tw, th, flip_x=(p.facing < 0))
    if frames:
        idx = int(anim_time * 10.0) % len(frames)
        surf = frames[idx]
        dx = int(round(hb_rect.centerx - surf.get_width() * 0.5 - ox))
        dy = int(round(hb_rect.bottom - surf.get_height() - oy))
        if alpha < 255:
            tmp = surf.copy()
            tmp.set_alpha(alpha)
            screen.blit(tmp, (dx, dy))
        else:
            screen.blit(surf, (dx, dy))
        head_top = dy
    else:
        draw_r = hb_rect.move(-ox, -oy)
        color = (85, 235, 145) if is_local else (140, 195, 255)
        tmp = pygame.Surface((draw_r.w, draw_r.h), pygame.SRCALPHA)
        pygame.draw.rect(tmp, (*color, alpha), (0, 0, draw_r.w, draw_r.h), border_radius=6)
        screen.blit(tmp, draw_r.topleft)
        head_top = draw_r.top

    if p.slash_timer > 0.0:
        slash_frames = get_character_sheet(
            p.skin_id, "slash_sword", gs.SWORD_SLASH_FRAMES, 150, 100, flip_x=(p.facing < 0)
        )
        if slash_frames:
            si = min(len(slash_frames) - 1, int((0.28 - p.slash_timer) / 0.04))
            sx = cx - 25 if p.facing >= 0 else cx - 125
            screen.blit(slash_frames[si], (sx, cy - 50))

    draw_nameplate(screen, cx, head_top, p.name, is_local=is_local, is_bot=p.is_bot)


def _draw_world_sim_scene(
    screen: pygame.Surface,
    ui: UILayer,
    visual_tilemap: TileMap,
    sim: WorldSim,
    cam_offset: tuple[int, int],
    local_player_id: str,
    map_id: str,
    elapsed_time: float,
    debug_hitboxes: bool = False,
) -> None:
    """Strict single-lane render order:
    1. Parallax -> 2. TileMap/Platforms/Flagpole -> 3. Items -> 4. Enemies/Boss ->
    5. Other players & bots (60% alpha) -> 6. Local player (100% alpha + ▼) ->
    7. Projectiles / FX -> 8. Debug F3.
    """
    ox, oy = int(round(cam_offset[0])), int(round(cam_offset[1]))

    # 1. Background parallax
    ui.draw_environment_camera(screen, camera_x=float(ox), camera_y=float(oy), map_id=map_id, is_underground=False)

    # 2. TileMap + moving/crumbling platforms + checkpoints + flagpole
    visual_tilemap.draw(screen, ox, oy, time_sec=elapsed_time)
    pal = BIOME_TILE_PALETTES.get(map_id, BIOME_TILE_PALETTES["valley"])
    for mp in sim.moving_platforms:
        r = pygame.Rect(int(round(mp.x - ox)), int(round(mp.y - oy)), mp.width, mp.height)
        if -40 <= r.right and r.left <= gs.SCREEN_WIDTH + 40:
            pygame.draw.rect(screen, pal["bridge"], r, border_radius=5)
            pygame.draw.rect(screen, (18, 16, 26), r, 2, border_radius=5)
    for cp in sim.crumbling_platforms:
        if cp.state != "respawning":
            r = pygame.Rect(int(round(cp.x - ox)), int(round(cp.y - oy)), cp.width, cp.height)
            pygame.draw.rect(screen, pal["brick"], r, border_radius=4)
            pygame.draw.rect(screen, (18, 16, 26), r, 2, border_radius=4)
    for cx, gy, act in sim.checkpoints:
        sx, sy = int(round(cx - ox)), int(round(gy - oy))
        if -60 <= sx <= gs.SCREEN_WIDTH + 60:
            pygame.draw.rect(screen, (230, 236, 250), (sx - 3, sy - 108, 6, 108))
            col = (72, 242, 152) if act else (232, 72, 92)
            pygame.draw.polygon(screen, col, [(sx + 3, sy - 96), (sx + 40, sy - 84), (sx + 3, sy - 70)])
    if sim.goal_x is not None:
        gx, gy = int(round(sim.goal_x - ox)), int(round(sim.goal_ground_y - oy))
        if -120 <= gx <= gs.SCREEN_WIDTH + 120:
            pygame.draw.rect(screen, (235, 242, 255), (gx - 4, gy - 288, 8, 288))
            pygame.draw.circle(screen, (255, 218, 62), (gx, gy - 288), 11)
            pygame.draw.polygon(screen, (255, 82, 82), [(gx + 4, gy - 270), (gx + 54, gy - 252), (gx + 4, gy - 232)])

    # 3. Items & Star Coins
    coin_sprite = get_item_sprite("coin")
    for it in sim.items:
        ix, iy = int(round(it.x - ox)), int(round(it.y - oy))
        if ix < -48 or ix > gs.SCREEN_WIDTH + 48:
            continue
        sp = coin_sprite if it.kind == "coin" else get_item_sprite(it.kind)
        if sp is not None:
            screen.blit(sp, (ix, iy))
        else:
            pygame.draw.circle(screen, (255, 215, 50), (ix + 16, iy + 16), 12)
    for sc in sim.star_coins:
        if not sc.collected:
            sx, sy = int(round(sc.x - ox)), int(round(sc.y - oy))
            pygame.draw.circle(screen, (255, 224, 58), (sx, sy), 18)
            pygame.draw.circle(screen, (255, 250, 185), (sx, sy), 12, 2)

    # 4. Enemies & Boss (Real biome pixel-art sprites — ZERO colored rectangles!)
    map_cfg = get_map_config(map_id)
    for en in sim.enemies:
        if not en.alive:
            continue
        ex, ey = int(round(en.x - ox)), int(round(en.y - oy))
        if ex < -80 or ex > gs.SCREEN_WIDTH + 80:
            continue
        eh = en.height // 2 if en.squashed_timer > 0.0 else en.height
        ey_draw = ey + (en.height - eh)
        if en.kind == "flyer" and map_cfg.aerial_frames:
            f_idx = int(elapsed_time * 9.0) % len(map_cfg.aerial_frames)
            f_img = load_image(map_cfg.aerial_frames[f_idx], (en.width, eh))
            if f_img is not None:
                if en.facing > 0:
                    f_img = pygame.transform.flip(f_img, True, False)
                screen.blit(f_img, (ex, ey_draw))
                continue
        sp_kind = "shell_idle" if (en.kind == "shell" and getattr(en, "shell_state", "walk") != "walk") else en.kind
        frames = get_enemy_sheet(map_id, sp_kind, 2, en.width, eh, flip_x=(en.facing > 0))
        if frames:
            idx = int(elapsed_time * 7.0) % len(frames)
            screen.blit(frames[idx], (ex, ey_draw))
        else:
            fallback_frames = get_enemy_sheet("valley", "walker", 2, en.width, eh, flip_x=(en.facing > 0))
            if fallback_frames:
                screen.blit(fallback_frames[0], (ex, ey_draw))

    if sim.boss is not None and sim.boss.alive:
        b = sim.boss
        br = pygame.Rect(int(round(b.x - ox)), int(round(b.y - oy)), b.width, b.height)
        biome_boss_map = {
            "valley": "storm_roc",
            "desert": "pharaoh_scorp",
            "volcano": "magma_wyrm",
            "glacier": "frost_titan",
            "cyber": "omega_99",
            "void_core": "chrono_rex",
        }
        sprite_boss_id = biome_boss_map.get(map_id, "storm_roc")
        b_frames = get_boss_sheet(sprite_boss_id, b.enraged, b.width, b.height, flip_x=(b.facing > 0))
        if b_frames:
            img = b_frames[int(elapsed_time * 7.0) % len(b_frames)]
            if b.hurt_timer > 0.0:
                img = img.copy()
                img.fill((110, 110, 110, 0), special_flags=pygame.BLEND_RGBA_ADD)
            screen.blit(img, br.topleft)
        # Boss HP bar at top center
        bw = 420
        bx = gs.SCREEN_WIDTH // 2 - bw // 2
        pygame.draw.rect(screen, (20, 22, 38), (bx, 18, bw, 22), border_radius=8)
        ratio = max(0.0, b.hp / max(1, b.max_hp))
        pygame.draw.rect(screen, (245, 75, 92), (bx + 2, 20, int((bw - 4) * ratio), 18), border_radius=6)
        pygame.draw.rect(screen, (255, 220, 95), (bx, 18, bw, 22), 2, border_radius=8)
        f_boss = get_cached_font("vn", 15, bold=True)
        bt = f_boss.render(f"BOSS: {b.hp}/{b.max_hp}", True, (255, 255, 255))
        screen.blit(bt, bt.get_rect(center=(gs.SCREEN_WIDTH // 2, 29)))

    # 5. Remote players & AI Bots (opacity ~60%)
    for pid, p in sim.players.items():
        if pid == local_player_id:
            continue
        _draw_sim_player(screen, p, cam_offset, is_local=False, anim_time=elapsed_time)

    # 6. Local player ON TOP (opacity 100% + golden ▼ indicator)
    local_p = sim.players.get(local_player_id)
    if local_p is not None:
        _draw_sim_player(screen, local_p, cam_offset, is_local=True, anim_time=elapsed_time)

    # 7. Projectiles
    for proj in sim.projectiles:
        if proj.alive:
            px, py = int(round(proj.x - ox)), int(round(proj.y - oy))
            col = (255, 195, 65) if proj.parriable else (255, 95, 110)
            pygame.draw.circle(screen, col, (px, py), int(proj.radius))
            pygame.draw.circle(screen, (255, 255, 255), (px, py), int(proj.radius), 2)

    # 8. Debug hitboxes (F3)
    if debug_hitboxes:
        for pid, p in sim.players.items():
            a = p.get_aabb()
            col = (60, 255, 115) if pid == local_player_id else (100, 220, 255)
            pygame.draw.rect(screen, col, (int(a.x - ox), int(a.y - oy), int(a.w), int(a.h)), 2)


class SingleLaneVersusSession:
    """Offline single-lane multi-actor session powering both PvE (vs 1-3 bots) and Local PvP (same lane)."""

    def __init__(
        self,
        screen: pygame.Surface,
        mode: str = "pve",  # pve | pvp
        map_id: str = "valley",
        bot_count: int = 2,
        bot_difficulty: str = "normal",
        boss_coop: bool = False,
        seed: Optional[int] = None,
    ) -> None:
        self.screen = screen
        self.mode = mode
        self.map_id = get_map_config(map_id).id
        self.bot_count = max(1, min(3, int(bot_count)))
        self.bot_difficulty = bot_difficulty
        self.boss_coop = bool(boss_coop)
        self.seed = seed if seed is not None else random.randint(1, 999999)
        self.ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
        self.camera = Camera2D(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT)
        self.debug_hitboxes = False
        self.reset()

    def reset(self) -> None:
        settings = get_settings()
        profile = get_profile()
        if self.boss_coop:
            from config.campaign import STAGES
            boss_stage = next((s for s in STAGES if s.boss_id and s.map_id == self.map_id), STAGES[9])
            built = build_boss_arena(boss_stage)
        else:
            built = build_solo_platformer_level("classic", self.map_id, seed=self.seed)

        self.room = built.main_room
        self.visual_tilemap = self.room.tilemap
        self.sim = room_to_world_sim(self.room, mode=self.mode, seed=self.seed, boss_coop=self.boss_coop)

        self.local_id = "p1"
        p_name = getattr(profile, "player_name", "Player 1")
        self.sim.add_player("p1", name=p_name, skin_id=settings.skin_dino, is_bot=False, spawn_offset_x=0.0)

        if self.mode == "pvp":
            p2_skin = "dino2" if settings.skin_dino != "dino2" else "dino3"
            self.sim.add_player("p2", name="Player 2", skin_id=p2_skin, is_bot=False, spawn_offset_x=38.0)
        else:
            skins = ["slime_king", "dino2", "dino3", "ghost_knight"]
            for i in range(self.bot_count):
                bid = f"bot_{i + 1}"
                self.sim.add_player(
                    bid,
                    name=BOT_NAMES[i % len(BOT_NAMES)],
                    skin_id=skins[i % len(skins)],
                    is_bot=True,
                    bot_difficulty=self.bot_difficulty,
                    spawn_offset_x=float((i + 1) * 32),
                )

        self.camera.set_bounds(self.visual_tilemap.pixel_width, self.visual_tilemap.pixel_height)
        lp = self.sim.players[self.local_id]
        self.camera.snap_to(lp.hb_cx, lp.hb_bottom - 40, facing=1)

        self.countdown = 1.6
        self.paused = False
        self.match_over = False
        self.result_recorded = False
        self.elapsed = 0.0
        self.winner_title = ""
        self.winner_col = GO_GREEN

    def step(self, inputs: dict[str, SimInput], dt: float = SIM_DT) -> list[SimEvent]:
        if self.paused or self.match_over:
            return []
        if self.countdown > 0.0:
            self.countdown = max(0.0, self.countdown - dt)
            return []

        self.elapsed += dt
        merged = dict(inputs)
        for pid, p in self.sim.players.items():
            if p.is_bot and pid not in merged:
                merged[pid] = _simple_bot_step(self.sim, p, self.sim.tick, difficulty=self.bot_difficulty)

        events = self.sim.step(merged, dt=dt)
        _sync_tilemap_visual_from_sim(self.visual_tilemap, self.sim)

        # Follow local player smoothly with Camera2D
        lp = self.sim.players.get(self.local_id)
        if lp is not None:
            self.camera.update(lp.hb_cx, lp.hb_bottom - 40, lp.facing, lp.is_on_ground, lp.is_climbing, dt)

        for ev in events:
            if ev.kind in ("coin_pickup",):
                play_sound("coin", volume=0.45)
            elif ev.kind == "enemy_stomp":
                play_sound("stomp", volume=0.6)
            elif ev.kind == "brick_break":
                play_sound("brick_break", volume=0.65)
            elif ev.kind == "pvp_hit":
                play_sound("hit", volume=0.7)

        if self.sim.match_over and not self.match_over:
            self.match_over = True
            self._record_outcome()
        return events

    def _record_outcome(self) -> None:
        if self.result_recorded:
            return
        self.result_recorded = True
        winner = self.sim.players.get(self.sim.winner_id or "")
        lp = self.sim.players[self.local_id]
        if winner is None:
            self.winner_title, self.winner_col = t("draw"), GO_RED
        elif winner.player_id == self.local_id:
            self.winner_title, self.winner_col = t("you_win"), GO_GREEN
            play_sound("victory", volume=0.8)
        elif winner.is_bot:
            self.winner_title, self.winner_col = f"{winner.name} WIN", GO_DANGER
            play_sound("gameover", volume=0.75)
        else:
            self.winner_title, self.winner_col = t("p2_wins"), (80, 200, 255)
            play_sound("victory", volume=0.75)

        if self.mode == "pve":
            get_profile().record_game_result(
                mode="pve",
                score=lp.score,
                obstacles_dodged=lp.enemies_killed,
                coins_earned=lp.coins + (10 if (winner and winner.player_id == self.local_id) else 0),
                won_pve=(winner is not None and winner.player_id == self.local_id),
                maps_visited=[self.map_id],
            )

    def draw(self, mouse_pos: tuple[int, int] = (0, 0)) -> None:
        cam_ox, cam_oy = self.camera.get_offset(0.0)
        _draw_world_sim_scene(
            self.screen,
            self.ui,
            self.visual_tilemap,
            self.sim,
            (int(round(cam_ox)), int(round(cam_oy))),
            local_player_id=self.local_id,
            map_id=self.map_id,
            elapsed_time=self.elapsed,
            debug_hitboxes=self.debug_hitboxes,
        )

        # Compact top-left live leaderboard for single-lane actors
        f = get_cached_font("vn", 15, bold=True)
        ranked = sorted(self.sim.players.values(), key=lambda pl: (pl.boss_damage_dealt if self.boss_coop else pl.score), reverse=True)
        panel_h = 22 * len(ranked) + 12
        panel = get_overlay_surface(250, panel_h, (14, 18, 32, 185))
        self.screen.blit(panel, (12, 12))
        pygame.draw.rect(self.screen, (255, 215, 75), (12, 12, 250, panel_h), 1, border_radius=8)
        for idx, pl in enumerate(ranked):
            tag = "[BOT] " if pl.is_bot else ""
            val = f"{pl.boss_damage_dealt} DMG" if self.boss_coop else f"{pl.score} pts | {pl.coins}c"
            col = (255, 235, 130) if pl.player_id == self.local_id else (210, 225, 250)
            txt = f.render(f"{idx + 1}. {tag}{pl.name[:10]}: {val}", True, col)
            self.screen.blit(txt, (20, 18 + idx * 22))

        self.ui.draw_pause_button(self.screen, mouse_pos=mouse_pos)
        if self.countdown > 0.0:
            self.ui.draw_countdown(self.screen, self.countdown)
        elif self.paused:
            self.ui.draw_pause_menu(self.screen, mouse_pos=mouse_pos)
        elif self.match_over:
            stats = [(pl.name, f"{pl.score} pts | {pl.coins}c | HP:{pl.hp}") for pl in ranked]
            lp = self.sim.players[self.local_id]
            self.ui.draw_game_over(
                self.screen,
                score=lp.score,
                highscore=get_profile().get_highscore("pve"),
                is_new_record=False,
                title_text=self.winner_title,
                title_color=self.winner_col,
                stats_rows=stats,
                mouse_pos=mouse_pos,
            )


async def _run_local_session(session: SingleLaneVersusSession) -> str:
    clock = pygame.time.Clock()
    dm = get_display_manager()
    accum = 0.0

    while True:
        dt = min(clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
        mouse_pos = get_virtual_mouse_pos()
        p1_jp = p1_jr = p1_dp = p1_sw = p1_sk = False
        p2_jp = p2_jr = p2_dp = p2_sw = p2_sk = False

        for event in pygame.event.get():
            if dm.handle_window_event(event):
                continue
            if event.type == pygame.QUIT:
                return "quit_app"

            if session.paused:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                        session.paused = False
                    elif event.key == pygame.K_r:
                        session.reset()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    act = session.ui.hit_test_pause(map_event_pos(event.pos))
                    if act == "resume":
                        session.paused = False
                    elif act == "restart":
                        session.reset()
                    elif act == "menu":
                        return "menu"
                continue

            if session.match_over:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_r, pygame.K_RETURN):
                        session.reset()
                    elif event.key == pygame.K_ESCAPE:
                        return "menu"
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    act = session.ui.hit_test_gameover(map_event_pos(event.pos))
                    if act == "restart":
                        session.reset()
                    elif act == "menu":
                        return "menu"
                continue

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if session.ui.is_pause_button_clicked(map_event_pos(event.pos)):
                    session.paused = True
                    continue

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F3:
                    session.debug_hitboxes = not session.debug_hitboxes
                elif event.key in (pygame.K_ESCAPE, pygame.K_p):
                    session.paused = True
                # P1 controls (arrows + Space/T/Q)
                elif event.key in (pygame.K_SPACE, pygame.K_UP):
                    p1_jp = True
                elif event.key == pygame.K_DOWN:
                    p1_dp = True
                elif event.key in (pygame.K_t, pygame.K_j):
                    p1_sw = True
                elif event.key in (pygame.K_q, pygame.K_RSHIFT):
                    p1_sk = True
                # P2 controls (WASD + F/E)
                elif event.key == pygame.K_w:
                    p2_jp = True
                elif event.key == pygame.K_s:
                    p2_dp = True
                elif event.key == pygame.K_f:
                    p2_sw = True
                elif event.key == pygame.K_e:
                    p2_sk = True
            elif event.type == pygame.KEYUP:
                if event.key in (pygame.K_SPACE, pygame.K_UP):
                    p1_jr = True
                elif event.key == pygame.K_w:
                    p2_jr = True

        keys = pygame.key.get_pressed()
        inps: dict[str, SimInput] = {}
        if session.mode == "pve":
            mx1 = (1 if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) else 0) - (1 if (keys[pygame.K_LEFT] or keys[pygame.K_a]) else 0)
            my1 = (1 if (keys[pygame.K_DOWN] or keys[pygame.K_s]) else 0) - (1 if (keys[pygame.K_UP] or keys[pygame.K_w]) else 0)
            inps["p1"] = SimInput(
                move_x=mx1,
                move_y=my1,
                jump_pressed=p1_jp or p2_jp,
                jump_held=bool(keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]),
                jump_released=p1_jr or p2_jr,
                down_pressed=p1_dp or p2_dp,
                sword_pressed=p1_sw or p2_sw,
                skill_pressed=p1_sk or p2_sk,
            )
        else:
            mx1 = (1 if keys[pygame.K_RIGHT] else 0) - (1 if keys[pygame.K_LEFT] else 0)
            my1 = (1 if keys[pygame.K_DOWN] else 0) - (1 if keys[pygame.K_UP] else 0)
            inps["p1"] = SimInput(
                move_x=mx1,
                move_y=my1,
                jump_pressed=p1_jp,
                jump_held=bool(keys[pygame.K_SPACE] or keys[pygame.K_UP]),
                jump_released=p1_jr,
                down_pressed=p1_dp,
                sword_pressed=p1_sw,
                skill_pressed=p1_sk,
            )
            mx2 = (1 if keys[pygame.K_d] else 0) - (1 if keys[pygame.K_a] else 0)
            my2 = (1 if keys[pygame.K_s] else 0) - (1 if keys[pygame.K_w] else 0)
            inps["p2"] = SimInput(
                move_x=mx2,
                move_y=my2,
                jump_pressed=p2_jp,
                jump_held=bool(keys[pygame.K_w]),
                jump_released=p2_jr,
                down_pressed=p2_dp,
                sword_pressed=p2_sw,
                skill_pressed=p2_sk,
            )

        accum = min(0.1, accum + dt)
        while accum + 1e-9 >= SIM_DT:
            session.step(inps, dt=SIM_DT)
            # Clear edge triggers after first sub-step
            for k, v in list(inps.items()):
                inps[k] = SimInput(move_x=v.move_x, move_y=v.move_y, jump_held=v.jump_held)
            accum = max(0.0, accum - SIM_DT)

        session.draw(mouse_pos=mouse_pos)
        present_frame()
        await asyncio.sleep(0)


async def run_pve_mode(
    screen: pygame.Surface,
    ai_type: str = "ppo",
    same_obstacles: Optional[bool] = None,
    bot_count: int = 2,
    boss_coop: bool = False,
) -> str:
    """Single-lane PvE: Player + 1-3 AI Bots on the same Mario course or Boss Arena."""
    s = get_settings()
    map_id = "valley" if s.selected_map == "cycle" else s.selected_map
    diff = "normal" if s.ai_difficulty == "medium" else s.ai_difficulty
    session = SingleLaneVersusSession(
        screen,
        mode="pve",
        map_id=map_id,
        bot_count=bot_count,
        bot_difficulty=diff,
        boss_coop=boss_coop,
    )
    return await _run_local_session(session)


async def run_online_session(
    screen: pygame.Surface,
    server_url: str = "ws://127.0.0.1:8000/ws",
    mode: str = "pve",
    map_id: str = "valley",
    action: str = "quick",
) -> str:
    """Connect to authoritative WebSocket server, play 1-lane with prediction + 100ms interpolation."""
    from server.game_room import build_headless_room_sim
    from src.net.prediction import ClientPredictor, EntityInterpolator
    from src.net.ws_client import AsyncWSClient

    s = get_settings()
    profile = get_profile()
    client = AsyncWSClient(server_url)
    ok = await client.connect(timeout=3.5)
    if not ok:
        # Clean graceful return when server is offline (show message briefly via caller)
        return f"error:Không kết nối được server ({client.last_error})"

    try:
        await client.send(
            "join",
            {
                "player_id": profile.player_id,
                "name": profile.player_name,
                "avatar_id": profile.avatar_id,
                "skin_id": s.skin_dino,
            },
        )
        welcome = await client.wait_for("welcome", timeout=3.0)
        if welcome is None:
            return "error:Không nhận được phản hồi welcome từ server."

        local_id = str(welcome.get("player_id", profile.player_id))
        if action == "create":
            await client.send("create_room", {"mode": mode, "map_id": map_id, "fill_bots": True})
        else:
            await client.send("quick_join", {"mode": mode, "map_id": map_id})
        await client.wait_for("room_state", timeout=2.0)
        if action == "create":
            await client.send("start_room", {})

        local_sim = build_headless_room_sim(mode=mode, map_id=map_id, seed=42)
        local_sim.add_player(local_id, name=profile.player_name, skin_id=s.skin_dino, is_bot=False)
        predictor = ClientPredictor(local_sim, local_id)
        interpolator = EntityInterpolator(delay_sec=gs.INTERPOLATION_DELAY_SEC)

        vis_tm = TileMap(local_sim.tilemap.cols, local_sim.tilemap.rows, map_id=map_id)
        for r in range(local_sim.tilemap.rows):
            for c in range(local_sim.tilemap.cols):
                vis_tm.grid[r][c] = local_sim.tilemap.grid[r][c]

        ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
        cam = Camera2D(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT)
        cam.set_bounds(vis_tm.pixel_width, vis_tm.pixel_height)
        clock = pygame.time.Clock()
        dm = get_display_manager()
        elapsed = 0.0
        ping_timer = 0.0

        while True:
            dt = min(clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
            elapsed += dt
            ping_timer += dt
            if ping_timer >= 2.0:
                ping_timer = 0.0
                await client.send_ping()

            jp = jr = dp = sw = sk = False
            for event in pygame.event.get():
                if dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    return "quit_app"
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        await client.send("leave", {})
                        return "menu"
                    elif event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        jp = True
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        dp = True
                    elif event.key in (pygame.K_t, pygame.K_f):
                        sw = True
                    elif event.key in (pygame.K_q, pygame.K_e):
                        sk = True
                elif event.type == pygame.KEYUP:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        jr = True

            keys = pygame.key.get_pressed()
            mx = (1 if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) else 0) - (1 if (keys[pygame.K_LEFT] or keys[pygame.K_a]) else 0)
            my = (1 if (keys[pygame.K_DOWN] or keys[pygame.K_s]) else 0) - (1 if (keys[pygame.K_UP] or keys[pygame.K_w]) else 0)
            raw_inp = SimInput(
                move_x=mx,
                move_y=my,
                jump_pressed=jp,
                jump_held=bool(keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]),
                jump_released=jr,
                down_pressed=dp,
                sword_pressed=sw,
                skill_pressed=sk,
            )
            stamped = predictor.predict_step(raw_inp, dt=SIM_DT)
            await client.send("input", stamped.to_dict())

            for msg in client.pop_messages():
                mtype = msg.get("type")
                if mtype == "snapshot":
                    snap = msg.get("snapshot", {})
                    interpolator.push_snapshot(snap)
                    predictor.reconcile(snap, dt=SIM_DT)
                    for pid, pdata in snap.get("players", {}).items():
                        if pid == local_id:
                            continue
                        if pid not in local_sim.players:
                            local_sim.add_player(pid, name=pdata.get("name", pid), skin_id=pdata.get("skin_id", "dino"), is_bot=bool(pdata.get("is_bot", False)))
                        interp_p = interpolator.sample_player(pid)
                        if interp_p is not None:
                            local_sim.players[pid].apply_snapshot(interp_p)
                    for c, r, nt in snap.get("blocks_delta", []):
                        if vis_tm.in_bounds(c, r):
                            vis_tm.grid[r][c] = int(nt)
                            local_sim.tilemap.grid[r][c] = int(nt)
                elif mtype == "rename_result" and msg.get("ok"):
                    profile.sync_from_server_profile(msg)

            lp = local_sim.players.get(local_id)
            if lp is not None:
                cam.update(lp.hb_cx, lp.hb_bottom - 40, lp.facing, lp.is_on_ground, lp.is_climbing, dt)
            cam_ox, cam_oy = cam.get_offset(0.0)
            _draw_world_sim_scene(
                screen, ui, vis_tm, local_sim, (int(cam_ox), int(cam_oy)), local_id, map_id, elapsed
            )
            f = get_cached_font("vn", 15, bold=True)
            rtt_surf = f.render(f"ONLINE {mode.upper()} | RTT: {client.rtt_ms:.0f} ms | ESC: Thoát", True, (150, 245, 195))
            screen.blit(rtt_surf, (16, 12))
            present_frame()
            await asyncio.sleep(0)
    finally:
        await client.close()
