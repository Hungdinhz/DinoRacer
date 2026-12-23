"""
Visual AI Lab Sessions (v3.0 — Real Pixel-Art Graphics Live AI Spectator, 4-AI Arena & Live Visual PPO Training!):
- 100% lazy imports for heavy ML packages (`torch`, `stable_baselines3`, `onnxruntime`, `numpy`) inside
  methods/worker threads so game startup stays instant and AST checks pass cleanly.
- Renders real pixel-art worlds (`_draw_world_sim_scene`: real Biome parallax, Amber Relics, enemy sprites, Dino sprites)
  + Live 36-dim AI Sensor Radar Overlay + Live Virtual Controller + Real-Time PPO Reward Curve!
"""
from __future__ import annotations

import asyncio
import math
from pathlib import Path
import random
import threading
import time
from typing import Any, Optional

import pygame

import config.settings as gs
from config.maps import get_map_config
from src.ai.bot_agent import BOT_NAME_POOL, BotAgent, RuleBasedPlatformerBot
from src.ai.observation import ACTION_NVEC, OBS_DIM, VIEW_RIGHT, VIEW_VERT, decode_action, extract_observation
from src.ai.platformer_env import DinoPlatformerEnv, _build_curriculum_sim
from src.core.display import get_display_manager, get_virtual_mouse_pos, map_event_pos, present_frame
from src.core.resources import play_sound
from src.core.utils import get_cached_font, get_overlay_surface
from src.entities.level_tiles import TileMap
from src.gameplay.camera import Camera2D
from src.gameplay.level_builder import build_solo_platformer_level, room_to_world_sim
from src.gameplay.versus_mode import _draw_world_sim_scene, _sync_tilemap_visual_from_sim
from src.sim.constants import SIM_DT
from src.sim.sim_types import SimInput
from src.sim.world_sim import WorldSim
from src.ui import UILayer


def discover_ai_models() -> list[tuple[str, str]]:
    """Quét tự động mọi model PPO (.zip) và ONNX (.onnx) có sẵn trên máy + Bot Luật Chuẩn."""
    found: list[tuple[str, str]] = []
    search_dirs = [
        (Path("models_ppo"), "*.zip", "PPO"),
        (Path("models_ppo") / "pool", "*.zip", "POOL"),
        (Path("assets") / "models", "*.onnx", "ONNX"),
    ]
    seen: set[str] = set()
    for folder, pat, tag in search_dirs:
        if folder.exists():
            for p in sorted(folder.glob(pat), key=lambda x: x.stat().st_mtime, reverse=True):
                key = str(p)
                if key not in seen:
                    seen.add(key)
                    found.append((key, f"{tag}: {p.name}"))
    found.append(("fallback", "Bot Luật Chuẩn (36-dim Fallback)"))
    return found


def check_ppo_stack_available() -> tuple[bool, str]:
    """Kiểm tra lazy xem máy có sẵn torch + stable_baselines3 + gymnasium để train PPO trực tiếp không."""
    try:
        import gymnasium  # noqa: F401
        import stable_baselines3  # noqa: F401
        import torch  # noqa: F401
        return True, f"PyTorch {torch.__version__} + SB3 {stable_baselines3.__version__}"
    except Exception as exc:
        return False, f"Chưa cài gói AI ({exc})"


class UniversalPolicyDriver:
    """Bộ điều khiển thống nhất cho mọi nguồn não AI: SB3 PPO (.zip), ONNX (.onnx), hoặc Fallback 36-dim."""

    def __init__(self, model_spec: str = "fallback", difficulty: str = "hard", seed: int = 42) -> None:
        self.model_spec = str(model_spec)
        self.difficulty = difficulty
        self.label = "Bot Luật Chuẩn"
        self._bot = BotAgent(difficulty=difficulty, model_path=(model_spec if model_spec.endswith(".onnx") else None), seed=seed)
        self._sb3_model = None
        self._prev_jump_held = False
        self.last_obs: list[float] = [0.0] * OBS_DIM
        self.last_action: tuple[int, int, int, int] = (1, 0, 0, 0)

        if self.model_spec.endswith(".zip") and Path(self.model_spec).exists():
            try:
                from stable_baselines3 import PPO
                self._sb3_model = PPO.load(self.model_spec, device="cpu")
                self.label = f"PPO: {Path(self.model_spec).name}"
            except Exception:
                self._sb3_model = None
                self.label = "Fallback (Lỗi nạp PPO)"
        elif self.model_spec.endswith(".onnx") and self._bot.using_onnx:
            self.label = f"ONNX: {Path(self.model_spec).name}"
        else:
            self.label = f"Bot Luật ({difficulty})"

    def act(self, sim: WorldSim, player_id: str) -> SimInput:
        obs = extract_observation(sim, player_id)
        self.last_obs = obs
        if self._sb3_model is not None:
            try:
                import numpy as np
                arr = np.asarray(obs, dtype=np.float32)
                raw, _ = self._sb3_model.predict(arr, deterministic=True)
                act = tuple(max(0, min(ACTION_NVEC[i] - 1, int(raw[i]))) for i in range(4))
            except Exception:
                act = self._bot.decide_from_obs(obs)
        else:
            act = self._bot.decide_from_obs(obs)
        self.last_action = act
        sinp = decode_action(act, prev_jump_held=self._prev_jump_held)
        self._prev_jump_held = sinp.jump_held
        return sinp


def _build_visual_tilemap_from_sim(sim: WorldSim, map_id: str) -> TileMap:
    tm = TileMap(sim.tilemap.cols, sim.tilemap.rows, map_id=map_id, tile_size=sim.tilemap.tile_size)
    for r in range(sim.tilemap.rows):
        for c in range(sim.tilemap.cols):
            tt = sim.tilemap.get_tile(c, r)
            if tt != 0:
                blk = sim.tilemap.blocks.get((c, r))
                if blk is not None:
                    tm.set_tile(c, r, tt, reward=blk.reward, hits=blk.hits_left)
                else:
                    tm.set_tile(c, r, tt)
    return tm


def _draw_ai_sensor_rays(
    screen: pygame.Surface,
    sim: WorldSim,
    player_id: str,
    obs: list[float],
    cam_offset: tuple[int, int],
) -> None:
    """Vẽ trực quan tia cảm biến 36 chiều (hố vực, tường, khối Hổ Phách, quái, đạn, đồng xu) từ Dino!"""
    p = sim.players.get(player_id)
    if p is None or not p.alive:
        return
    ox, oy = int(round(cam_offset[0])), int(round(cam_offset[1]))
    pr = p.get_aabb()
    cx = int(round(pr.centerx - ox))
    cy = int(round(pr.centery - oy))
    d = 1 if p.facing >= 0 else -1

    # 1. Tia quét hố vực phía trước (cyan/orange)
    pit_norm = obs[11]
    if pit_norm < 0.95:
        steps = max(1.0, ((pit_norm + 1.0) * 0.5) * 8.0)
        tx = int(cx + d * steps * sim.tilemap.tile_size)
        ty = int(pr.bottom + 24 - oy)
        pygame.draw.line(screen, (255, 165, 62), (cx, cy), (tx, ty), 2)
        pygame.draw.circle(screen, (255, 195, 78), (tx, ty), 5)

    # 2. Tia quét tường phía trước (blue)
    wall_norm = obs[13]
    if wall_norm < 0.95:
        steps = max(1.0, ((wall_norm + 1.0) * 0.5) * 8.0)
        tx = int(cx + d * steps * sim.tilemap.tile_size)
        pygame.draw.line(screen, (95, 205, 255), (cx, cy), (tx, cy), 2)
        pygame.draw.circle(screen, (145, 232, 255), (tx, cy), 5)

    # 3. Tia tới khối Hổ Phách gần nhất (vàng)
    if obs[20] > 0.5 and abs(obs[18]) < 0.98:
        bx = int(cx + obs[18] * VIEW_RIGHT)
        by = int(pr.bottom - oy + obs[19] * VIEW_VERT)
        pygame.draw.line(screen, (255, 224, 72), (cx, cy), (bx, by), 2)
        pygame.draw.circle(screen, (255, 245, 165), (bx, by), 5)

    # 4. Tia tới quái gần nhất (đỏ)
    if abs(obs[22]) < 0.96:
        ex = int(cx + obs[22] * VIEW_RIGHT)
        ey = int(pr.bottom - oy + obs[23] * VIEW_VERT)
        pygame.draw.line(screen, (255, 78, 96), (cx, cy), (ex, ey), 2)
        pygame.draw.circle(screen, (255, 118, 128), (ex, ey), 6, 2)

    # 5. Tia tới đồng xu gần nhất (xanh lá)
    if len(obs) > 29 and abs(obs[28]) < 0.96:
        ccx = int(cx + obs[28] * VIEW_RIGHT)
        ccy = int(pr.bottom - oy + obs[29] * VIEW_VERT)
        pygame.draw.line(screen, (95, 245, 152), (cx, cy), (ccx, ccy), 1)


def _draw_virtual_controller(
    screen: pygame.Surface,
    action: tuple[int, int, int, int],
    x: int,
    y: int,
) -> None:
    """Vẽ bộ nút tay cầm ảo sáng đèn theo thời gian thực khi AI ra quyết định."""
    panel = get_overlay_surface(322, 62, (12, 16, 30, 218))
    screen.blit(panel, (x, y))
    pygame.draw.rect(screen, (85, 118, 168), (x, y, 322, 62), 1, border_radius=10)
    f = get_cached_font("vn", 14, bold=True)
    mx, vert, sword, skill = action
    keys = [
        ("<-", mx == 0, (95, 205, 255)),
        ("->", mx == 2, (95, 205, 255)),
        ("NHẢY", vert == 1, (95, 245, 152)),
        ("CÚI", vert == 2, (255, 206, 72)),
        ("KIẾM", sword == 1, (255, 138, 72)),
        ("SKILL", skill == 1, (215, 118, 255)),
    ]
    kx = x + 10
    for lbl, on, col in keys:
        kw = 46 if len(lbl) <= 4 else 52
        kr = pygame.Rect(kx, y + 14, kw, 34)
        pygame.draw.rect(screen, col if on else (26, 34, 58), kr, border_radius=7)
        pygame.draw.rect(screen, (255, 255, 255) if on else (82, 98, 138), kr, 2 if on else 1, border_radius=7)
        ts = f.render(lbl, True, (14, 18, 30) if on else (175, 192, 224))
        screen.blit(ts, ts.get_rect(center=kr.center))
        kx += kw + 5


def _draw_reward_chart(
    screen: pygame.Surface,
    rect: pygame.Rect,
    values: list[float],
    title: str = "Biểu Đồ Phần Thưởng (Mean Reward)",
) -> None:
    """Vẽ biểu đồ đường Reward thời gian thực bằng Pygame thuần (60 FPS, không cần Matplotlib)."""
    pygame.draw.rect(screen, (14, 18, 36), rect, border_radius=10)
    pygame.draw.rect(screen, (82, 114, 168), rect, 1, border_radius=10)
    ft = get_cached_font("vn", 15, bold=True)
    ft_sm = get_cached_font("vn", 13)
    screen.blit(ft.render(title, True, (255, 226, 110)), (rect.x + 12, rect.y + 8))

    plot = pygame.Rect(rect.x + 48, rect.y + 34, rect.width - 62, rect.height - 50)
    pygame.draw.rect(screen, (20, 26, 48), plot, border_radius=6)
    for k in range(1, 4):
        gy = plot.y + int(plot.height * k / 4)
        pygame.draw.line(screen, (38, 48, 78), (plot.x, gy), (plot.right, gy), 1)

    if len(values) < 2:
        hint = ft_sm.render("Đang thu thập chu kỳ đầu tiên...", True, (165, 184, 218))
        screen.blit(hint, hint.get_rect(center=plot.center))
        return

    lo = min(values)
    hi = max(values)
    if abs(hi - lo) < 1e-3:
        lo -= 1.0
        hi += 1.0
    screen.blit(ft_sm.render(f"{hi:.1f}", True, (158, 228, 178)), (rect.x + 6, plot.y - 4))
    screen.blit(ft_sm.render(f"{lo:.1f}", True, (228, 152, 158)), (rect.x + 6, plot.bottom - 14))

    pts: list[tuple[int, int]] = []
    n = len(values)
    for i, v in enumerate(values):
        px = plot.x + int((i / max(1, n - 1)) * (plot.width - 4)) + 2
        norm = (v - lo) / (hi - lo)
        py = plot.bottom - 2 - int(norm * (plot.height - 4))
        pts.append((px, py))
    pygame.draw.lines(screen, (88, 245, 165), False, pts, 3)
    pygame.draw.circle(screen, (255, 232, 92), pts[-1], 4)


class AISpectatorSession:
    """Xem 1 AI hoặc Đấu Trường 4 AI chơi game trực tiếp bằng đồ họa thật + Tia Cảm Biến 36 chiều!"""

    def __init__(
        self,
        screen: pygame.Surface,
        model_spec: str = "fallback",
        map_id: str = "valley",
        arena_mode: bool = False,
        seed: Optional[int] = None,
    ) -> None:
        self.screen = screen
        self.model_spec = model_spec
        self.map_id = map_id  # 'valley'..'void_core' or 'curriculum_0' | 'curriculum_1'
        self.arena_mode = bool(arena_mode)
        self.seed = seed if seed is not None else random.randint(1, 999999)
        self.ui = UILayer(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT, gs.GROUND_Y)
        self.camera = Camera2D(gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT)
        self.clock = pygame.time.Clock()
        self.dm = get_display_manager()

        self.speed_mult: float = 1.0
        self.show_vision: bool = True
        self.paused: bool = False
        self.episode_num: int = 0
        self.elapsed: float = 0.0
        self.follow_idx: int = 0
        self.drivers: dict[str, UniversalPolicyDriver] = {}
        self.sim: WorldSim
        self.visual_tilemap: TileMap
        self.render_map_id: str = "valley"
        self.score_history: list[float] = []
        self._btn_rects: list[tuple[pygame.Rect, str]] = []
        self._reset_episode()

    def _reset_episode(self) -> None:
        self.episode_num += 1
        self.elapsed = 0.0
        cur_seed = self.seed + self.episode_num * 37
        if self.map_id.startswith("curriculum_"):
            st = int(self.map_id.split("_")[1])
            self.sim = _build_curriculum_sim(st, seed=cur_seed, domain_randomization=False)
            self.render_map_id = self.sim.map_id
        else:
            self.render_map_id = get_map_config(self.map_id).id
            built = build_solo_platformer_level("classic", self.render_map_id, seed=cur_seed)
            self.sim = room_to_world_sim(built.main_room, mode="pve", seed=cur_seed, boss_coop=False)
        self.visual_tilemap = _build_visual_tilemap_from_sim(self.sim, self.render_map_id)
        self.camera.set_bounds(self.visual_tilemap.pixel_width, self.visual_tilemap.pixel_height)

        self.drivers.clear()
        if self.arena_mode:
            models = discover_ai_models()
            skins = ("dino", "slime_king", "ninja_cat", "cyber_bot")
            slots: list[tuple[str, str, str]] = []
            for m_spec, m_lbl in models[:3]:
                slots.append((m_spec, m_lbl[:14], "hard"))
            while len(slots) < 4:
                diff = ("hard", "normal", "easy")[len(slots) % 3]
                slots.append(("fallback", f"Bot-{diff.upper()}", diff))
            for idx, (mspec, mname, diff) in enumerate(slots[:4]):
                pid = f"ai_{idx}"
                drv = UniversalPolicyDriver(mspec, difficulty=diff, seed=cur_seed + idx * 19)
                self.sim.add_player(
                    pid,
                    name=mname,
                    skin_id=skins[idx % len(skins)],
                    is_bot=True,
                    bot_difficulty=diff,
                    spawn_offset_x=idx * 18.0,
                )
                self.drivers[pid] = drv
        else:
            drv = UniversalPolicyDriver(self.model_spec, difficulty="hard", seed=cur_seed)
            self.sim.add_player("ai_0", name=drv.label[:14], skin_id="dino", is_bot=True)
            self.drivers["ai_0"] = drv

        self.follow_idx = 0
        fp = self.sim.players["ai_0"]
        self.camera.snap_to(fp.hb_cx, fp.hb_bottom - 40, facing=1)

    def step_once(self) -> None:
        inputs: dict[str, SimInput] = {}
        for pid, drv in self.drivers.items():
            p = self.sim.players.get(pid)
            if p is not None and p.alive:
                inputs[pid] = drv.act(self.sim, pid)
        self.sim.step(inputs, dt=SIM_DT)
        _sync_tilemap_visual_from_sim(self.visual_tilemap, self.sim)
        self.elapsed += SIM_DT

        # Nếu tập kết thúc (chạm cờ / chết / hết giờ) -> ghi lịch sử điểm & tự chạy tập mới!
        all_done = self.sim.match_over or all((not p.alive) or p.finished for p in self.sim.players.values())
        if all_done or self.elapsed > 75.0:
            p0 = self.sim.players.get("ai_0")
            if p0 is not None:
                self.score_history.append(float(p0.score))
                if len(self.score_history) > 30:
                    self.score_history.pop(0)
            self._reset_episode()

    def draw(self, mouse_pos: tuple[int, int]) -> None:
        pids = list(self.drivers.keys())
        focus_pid = pids[self.follow_idx % len(pids)]
        fp = self.sim.players[focus_pid]
        self.camera.update(fp.hb_cx, fp.hb_bottom - 40, fp.facing, fp.is_on_ground, fp.is_climbing, SIM_DT)
        cam_ox, cam_oy = self.camera.get_offset(0.0)
        cam_offset = (int(round(cam_ox)), int(round(cam_oy)))

        _draw_world_sim_scene(
            self.screen,
            self.ui,
            self.visual_tilemap,
            self.sim,
            cam_offset=cam_offset,
            local_player_id=focus_pid,
            map_id=self.render_map_id,
            elapsed_time=self.elapsed,
            debug_hitboxes=False,
        )

        # Lớp phủ Cảm biến Não AI + Tay Cầm Ảo!
        focus_drv = self.drivers[focus_pid]
        if self.show_vision:
            _draw_ai_sensor_rays(self.screen, self.sim, focus_pid, focus_drv.last_obs, cam_offset)
        _draw_virtual_controller(self.screen, focus_drv.last_action, 16, gs.SCREEN_HEIGHT - 78)

        # Thanh Telemetry góc trên phải
        f_hd = get_cached_font("vn", 17, bold=True)
        f_sm = get_cached_font("vn", 14)
        card = pygame.Rect(gs.SCREEN_WIDTH - 392, 12, 378, 148 if not self.arena_mode else 194)
        self.screen.blit(get_overlay_surface(card.width, card.height, (12, 16, 32, 220)), card.topleft)
        pygame.draw.rect(self.screen, (88, 224, 182), card, 2, border_radius=10)

        hdr = "ĐẤU TRƯỜNG 4 AI" if self.arena_mode else "XEM AI CHƠI TRỰC TIẾP"
        self.screen.blit(f_hd.render(hdr, True, (255, 220, 78)), (card.x + 12, card.y + 8))
        prog = int(max(0.0, min(100.0, (fp.hb_cx / max(1.0, self.sim.goal_x or self.sim.tilemap.pixel_width)) * 100.0)))
        lines = [
            f"Não AI: {focus_drv.label}",
            f"Tập #{self.episode_num}  |  Tốc độ: {self.speed_mult:.1f}x  |  Đích: {prog}%",
            f"Điểm: {fp.score}  |  Xu: {fp.coins}  |  HP: {fp.hp}/{fp.max_hp}",
            "Phím: [1-4] Tốc độ | [V] Tia | [R] Map | [ESC] Thoát",
        ]
        for i, ln in enumerate(lines):
            col = (165, 220, 255) if i == 3 else (235, 244, 255)
            self.screen.blit(f_sm.render(ln, True, col), (card.x + 12, card.y + 34 + i * 24))

        if self.arena_mode:
            ranked = sorted(self.sim.players.values(), key=lambda x: (x.finished, x.hb_cx, x.score), reverse=True)
            ry = card.y + 132
            for rk, rp in enumerate(ranked[:3], start=1):
                tag = f"#{rk} {rp.name[:12]} — {rp.score}đ"
                self.screen.blit(f_sm.render(tag, True, (255, 228, 112) if rp.player_id == focus_pid else (200, 214, 238)), (card.x + 12, ry))
                ry += 20

        # Nút bấm nhanh ở dưới phải
        self._btn_rects = []
        btns = [
            ("spd_1", "1x", self.speed_mult == 1.0),
            ("spd_2", "2x", self.speed_mult == 2.0),
            ("spd_4", "4x", self.speed_mult == 4.0),
            ("vision", "Tia Não", self.show_vision),
            ("next_seed", "Map Mới", False),
            ("exit", "Thoát", False),
        ]
        bx = gs.SCREEN_WIDTH - 486
        by = gs.SCREEN_HEIGHT - 56
        for act_id, lbl, active in btns:
            bw = 74 if len(lbl) > 3 else 44
            r = pygame.Rect(bx, by, bw, 38)
            self._btn_rects.append((r, act_id))
            hov = r.collidepoint(mouse_pos)
            bg = (48, 132, 96) if active else ((46, 58, 92) if hov else (22, 28, 52))
            bd = (115, 248, 185) if active else (105, 132, 178)
            if act_id == "exit":
                bg, bd = (118, 42, 54), (248, 102, 112)
            pygame.draw.rect(self.screen, bg, r, border_radius=8)
            pygame.draw.rect(self.screen, bd, r, 2 if active else 1, border_radius=8)
            ts = f_sm.render(lbl, True, (255, 255, 255))
            self.screen.blit(ts, ts.get_rect(center=r.center))
            bx += bw + 8

    async def run(self) -> str:
        accum = 0.0
        while True:
            dt = min(self.clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
            mouse_pos = get_virtual_mouse_pos()
            for event in pygame.event.get():
                if self.dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    return "quit_app"
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return "ai_lab"
                    elif event.key == pygame.K_SPACE:
                        self.paused = not self.paused
                    elif event.key == pygame.K_v:
                        self.show_vision = not self.show_vision
                    elif event.key == pygame.K_r:
                        self._reset_episode()
                    elif event.key == pygame.K_TAB and self.arena_mode:
                        self.follow_idx = (self.follow_idx + 1) % max(1, len(self.drivers))
                    elif event.key == pygame.K_1:
                        self.speed_mult = 0.5
                    elif event.key == pygame.K_2:
                        self.speed_mult = 1.0
                    elif event.key == pygame.K_3:
                        self.speed_mult = 2.0
                    elif event.key == pygame.K_4:
                        self.speed_mult = 4.0
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = map_event_pos(event.pos)
                    for r, act_id in self._btn_rects:
                        if r.collidepoint(pos):
                            play_sound("menu_click", volume=0.6)
                            if act_id == "spd_1":
                                self.speed_mult = 1.0
                            elif act_id == "spd_2":
                                self.speed_mult = 2.0
                            elif act_id == "spd_4":
                                self.speed_mult = 4.0
                            elif act_id == "vision":
                                self.show_vision = not self.show_vision
                            elif act_id == "next_seed":
                                self._reset_episode()
                            elif act_id == "exit":
                                return "ai_lab"
                            break

            if not self.paused:
                accum = min(0.25, accum + dt * self.speed_mult)
                steps = 0
                while accum >= SIM_DT and steps < 8:
                    self.step_once()
                    accum -= SIM_DT
                    steps += 1

            self.draw(mouse_pos)
            present_frame()
            await asyncio.sleep(0)


class LivePPOTrainingSession:
    """
    Studio Huấn Luyện PPO Trực Quan (Live Visual PPO Training):
    - Luồng nền chạy Stable-Baselines3 PPO thật trên DinoPlatformerEnv.
    - Sau mỗi chu kỳ rollout (1024 bước), đồng bộ bản sao trọng số Actor sang luồng hiển thị 60 FPS
      để người chơi XEM TRỰC TIẾP con Dino đang học chơi thật kèm biểu đồ Reward & nút Xuất ONNX 1 chạm!
    """

    def __init__(
        self,
        screen: pygame.Surface,
        stage: int = 0,
        target_timesteps: int = 100_000,
        resume_path: Optional[str] = None,
    ) -> None:
        self.screen = screen
        self.stage = int(stage)
        self.target_timesteps = max(8192, int(target_timesteps))
        self.resume_path = resume_path
        self.clock = pygame.time.Clock()
        self.dm = get_display_manager()
        self.ui = UILayer(832, 608, 520)
        self.camera = Camera2D(832, 608)
        self.viewport = pygame.Surface((832, 608))

        # Shared thread-safe telemetry & actor snapshot
        self._lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._pause_evt = threading.Event()
        self._save_req = threading.Event()
        self._export_req = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None

        self.timesteps: int = 0
        self.updates_count: int = 0
        self.mean_reward: float = 0.0
        self.best_reward: float = -999.0
        self.win_rate: float = 0.0
        self.steps_per_sec: float = 0.0
        self.reward_history: list[float] = []
        self.status_text: str = "Đang khởi tạo PPO..."
        self.toast_msg: str = ""
        self.toast_timer: float = 0.0
        self.training_done: bool = False
        self.training_error: str = ""

        # Lightweight thread-safe mirrored actor weights for zero-stall 60 FPS live preview
        self._eval_actor = None
        self._pending_state_dict = None
        self._actor_version: int = 0

        self._demo_ep: int = 0
        self._demo_elapsed: float = 0.0
        self._demo_prev_jump: bool = False
        self._demo_last_obs: list[float] = [0.0] * OBS_DIM
        self._demo_last_act: tuple[int, int, int, int] = (1, 0, 0, 0)
        self._fallback = RuleBasedPlatformerBot()
        self._btn_rects: list[tuple[pygame.Rect, str]] = []
        self._reset_demo_sim()

    def _reset_demo_sim(self) -> None:
        self._demo_ep += 1
        self._demo_elapsed = 0.0
        self._demo_prev_jump = False
        self.demo_sim = _build_curriculum_sim(self.stage, seed=500 + self._demo_ep * 17, domain_randomization=False)
        self.demo_sim.add_player("agent", name="PPO-Live", skin_id="dino", is_bot=True)
        if self.stage >= 2:
            self.demo_sim.add_player("opp", name="BotOpp", skin_id="slime_king", is_bot=True)
        self.demo_tm = _build_visual_tilemap_from_sim(self.demo_sim, self.demo_sim.map_id)
        self.camera.set_bounds(self.demo_tm.pixel_width, self.demo_tm.pixel_height)
        p = self.demo_sim.players["agent"]
        self.camera.snap_to(p.hb_cx, p.hb_bottom - 40, facing=1)

    def _start_training_worker(self) -> None:
        ok, msg = check_ppo_stack_available()
        if not ok:
            self.training_error = msg
            self.status_text = "Thiếu thư viện ML (torch / stable-baselines3)"
            return

        def _worker() -> None:
            try:
                import copy
                import numpy as np
                import torch
                import torch.nn as nn
                from stable_baselines3 import PPO
                from stable_baselines3.common.callbacks import BaseCallback

                torch.set_num_threads(2)

                class _ActorMirror(nn.Module):
                    def __init__(self, sb3_policy):
                        super().__init__()
                        self.features_extractor = copy.deepcopy(sb3_policy.features_extractor)
                        self.mlp_extractor = copy.deepcopy(sb3_policy.mlp_extractor)
                        self.action_net = copy.deepcopy(sb3_policy.action_net)

                    def forward(self, obs_t):
                        feats = self.features_extractor(obs_t)
                        latent = self.mlp_extractor.forward_actor(feats)
                        return self.action_net(latent)

                env = DinoPlatformerEnv(
                    curriculum_stage=self.stage,
                    seed=42 + self.stage,
                    domain_randomization=(self.stage >= 1),
                )
                out_dir = Path("models_ppo")
                out_dir.mkdir(parents=True, exist_ok=True)

                if self.resume_path and Path(self.resume_path).exists():
                    model = PPO.load(self.resume_path, env=env, device="cpu")
                    self.status_text = f"Đang train tiếp từ {Path(self.resume_path).name}"
                else:
                    model = PPO(
                        "MlpPolicy",
                        env,
                        learning_rate=3e-4,
                        n_steps=1024,
                        batch_size=256,
                        n_epochs=6,
                        gamma=0.99,
                        gae_lambda=0.95,
                        clip_range=0.2,
                        ent_coef=0.015,
                        policy_kwargs={"net_arch": [128, 128]},
                        verbose=0,
                        seed=42 + self.stage,
                        device="cpu",
                    )
                    self.status_text = f"Đang huấn luyện PPO Stage {self.stage}..."

                # Tạo bản sao nhẹ ban đầu để viewport chạy ngay frame 1
                mirror = _ActorMirror(model.policy)
                mirror.eval()
                with self._lock:
                    self._eval_actor = mirror

                t_start = time.monotonic()
                session_ref = self

                def _export_onnx_now(m_ref) -> str:
                    w = _ActorMirror(m_ref.policy)
                    w.eval()
                    dummy = torch.zeros((1, OBS_DIM), dtype=torch.float32)
                    out_hard = Path("assets") / "models" / "bot_hard.onnx"
                    out_hard.parent.mkdir(parents=True, exist_ok=True)
                    torch.onnx.export(
                        w,
                        dummy,
                        str(out_hard),
                        opset_version=17,
                        input_names=["obs"],
                        output_names=["action_logits"],
                        dynamic_axes={"obs": {0: "batch"}, "action_logits": {0: "batch"}},
                    )
                    return str(out_hard)

                class _LiveVisualCallback(BaseCallback):
                    def __init__(self) -> None:
                        super().__init__()
                        self._ep_rew = 0.0
                        self._recent_rews: list[float] = []
                        self._recent_wins: list[float] = []

                    def _on_step(self) -> bool:
                        while session_ref._pause_evt.is_set() and not session_ref._stop_evt.is_set():
                            time.sleep(0.08)
                        if session_ref._stop_evt.is_set():
                            return False

                        rews = self.locals.get("rewards")
                        dones = self.locals.get("dones")
                        infos = self.locals.get("infos")
                        if rews is not None and len(rews) > 0:
                            self._ep_rew += float(rews[0])
                        if dones is not None and len(dones) > 0 and bool(dones[0]):
                            self._recent_rews.append(self._ep_rew)
                            if len(self._recent_rews) > 25:
                                self._recent_rews.pop(0)
                            won = 0.0
                            if infos and len(infos) > 0 and isinstance(infos[0], dict):
                                won = 1.0 if infos[0].get("finished", False) else 0.0
                            self._recent_wins.append(won)
                            if len(self._recent_wins) > 25:
                                self._recent_wins.pop(0)
                            self._ep_rew = 0.0

                        if session_ref._save_req.is_set():
                            session_ref._save_req.clear()
                            ckpt = out_dir / f"visual_stage{session_ref.stage}_latest.zip"
                            self.model.save(str(ckpt))
                            with session_ref._lock:
                                session_ref.toast_msg = f"Đã lưu {ckpt.name}!"
                                session_ref.toast_timer = 3.0

                        if session_ref._export_req.is_set():
                            session_ref._export_req.clear()
                            try:
                                p_out = _export_onnx_now(self.model)
                                with session_ref._lock:
                                    session_ref.toast_msg = f"Đã xuất ONNX -> {Path(p_out).name}!"
                                    session_ref.toast_timer = 3.5
                            except Exception as ex:
                                with session_ref._lock:
                                    session_ref.toast_msg = f"Lỗi xuất ONNX: {ex}"
                                    session_ref.toast_timer = 3.5

                        elapsed_s = max(0.1, time.monotonic() - t_start)
                        with session_ref._lock:
                            session_ref.timesteps = int(self.num_timesteps)
                            session_ref.steps_per_sec = self.num_timesteps / elapsed_s
                        return True

                    def _on_rollout_end(self) -> None:
                        snap_actor = _ActorMirror(self.model.policy)
                        snap_actor.eval()
                        mean_r = float(np.mean(self._recent_rews)) if self._recent_rews else 0.0
                        win_r = float(np.mean(self._recent_wins) * 100.0) if self._recent_wins else 0.0
                        with session_ref._lock:
                            session_ref._pending_state_dict = snap_actor
                            session_ref.updates_count += 1
                            session_ref.mean_reward = mean_r
                            session_ref.win_rate = win_r
                            if mean_r > session_ref.best_reward:
                                session_ref.best_reward = mean_r
                            session_ref.reward_history.append(mean_r)
                            if len(session_ref.reward_history) > 60:
                                session_ref.reward_history.pop(0)

                model.learn(
                    total_timesteps=self.target_timesteps,
                    callback=_LiveVisualCallback(),
                    reset_num_timesteps=False,
                )
                final_path = out_dir / f"stage{self.stage}_final.zip"
                model.save(str(final_path))
                with self._lock:
                    self.training_done = True
                    self.status_text = f"HOÀN TẤT! Đã lưu {final_path.name}"
                    self.toast_msg = f"Lưu thành công {final_path.name}!"
                    self.toast_timer = 4.0
            except Exception as exc:
                with self._lock:
                    self.training_error = str(exc)
                    self.status_text = "Huấn luyện dừng do lỗi"

        self._worker_thread = threading.Thread(target=_worker, daemon=True, name="PPOVisualTrainer")
        self._worker_thread.start()

    def _step_demo_preview(self) -> None:
        with self._lock:
            if self._pending_state_dict is not None:
                self._eval_actor = self._pending_state_dict
                self._pending_state_dict = None
                self._actor_version += 1
            actor = self._eval_actor

        obs = extract_observation(self.demo_sim, "agent")
        self._demo_last_obs = obs
        act: tuple[int, int, int, int]
        if actor is not None:
            try:
                import torch
                with torch.no_grad():
                    t_obs = torch.tensor([obs], dtype=torch.float32)
                    logits = actor(t_obs)[0]
                    idx = 0
                    picks = []
                    for n in ACTION_NVEC:
                        seg = logits[idx : idx + n]
                        idx += n
                        picks.append(int(torch.argmax(seg).item()))
                    act = (picks[0], picks[1], picks[2], picks[3])
            except Exception:
                act = self._fallback.decide_action(obs)
        else:
            act = self._fallback.decide_action(obs)

        self._demo_last_act = act
        sinp = decode_action(act, prev_jump_held=self._demo_prev_jump)
        self._demo_prev_jump = sinp.jump_held
        inp_map: dict[str, SimInput] = {"agent": sinp}
        if "opp" in self.demo_sim.players and self.demo_sim.players["opp"].alive:
            o_obs = extract_observation(self.demo_sim, "opp")
            inp_map["opp"] = decode_action(self._fallback.decide_action(o_obs))

        self.demo_sim.step(inp_map, dt=SIM_DT)
        _sync_tilemap_visual_from_sim(self.demo_tm, self.demo_sim)
        self._demo_elapsed += SIM_DT

        ag = self.demo_sim.players["agent"]
        if (not ag.alive) or ag.finished or self._demo_elapsed > 35.0:
            self._reset_demo_sim()

    def draw(self, mouse_pos: tuple[int, int]) -> None:
        self.screen.fill((12, 16, 30))
        f_title = get_cached_font("vn", 22, bold=True)
        f_sm = get_cached_font("vn", 16)
        f_xs = get_cached_font("vn", 14)

        # Header Studio
        pygame.draw.rect(self.screen, (18, 24, 46), (0, 0, gs.SCREEN_WIDTH, 48))
        pygame.draw.line(self.screen, (88, 128, 188), (0, 48), (gs.SCREEN_WIDTH, 48), 2)
        hdr_txt = f_title.render(f"AI TRAINING STUDIO — PPO STAGE {self.stage} (HÌNH ẢNH TRỰC TIẾP)", True, (255, 222, 82))
        self.screen.blit(hdr_txt, (18, 11))

        with self._lock:
            ts_done = self.timesteps
            upd_cnt = self.updates_count
            m_rew = self.mean_reward
            b_rew = self.best_reward
            w_rate = self.win_rate
            sps = self.steps_per_sec
            hist = list(self.reward_history)
            status_str = self.status_text
            err_str = self.training_error
            toast_s = self.toast_msg if self.toast_timer > 0.0 else ""

        # 1. Khung Trái (832x608): Gameplay Trực Tiếp với não AI đang học!
        ag = self.demo_sim.players["agent"]
        self.camera.update(ag.hb_cx, ag.hb_bottom - 40, ag.facing, ag.is_on_ground, ag.is_climbing, SIM_DT)
        cam_ox, cam_oy = self.camera.get_offset(0.0)
        cam_off = (int(round(cam_ox)), int(round(cam_oy)))
        _draw_world_sim_scene(
            self.viewport,
            self.ui,
            self.demo_tm,
            self.demo_sim,
            cam_offset=cam_off,
            local_player_id="agent",
            map_id=self.demo_sim.map_id,
            elapsed_time=self._demo_elapsed,
            debug_hitboxes=False,
        )
        _draw_ai_sensor_rays(self.viewport, self.demo_sim, "agent", self._demo_last_obs, cam_off)
        _draw_virtual_controller(self.viewport, self._demo_last_act, 12, self.viewport.get_height() - 72)

        # Nhãn live góc trên trái viewport
        live_tag = get_overlay_surface(445, 32, (12, 16, 30, 215))
        self.viewport.blit(live_tag, (12, 12))
        pygame.draw.circle(self.viewport, (255, 72, 86) if not self.training_done else (88, 245, 165), (28, 28), 6)
        lt = f_xs.render(
            f"TRỰC TIẾP: Não lần #{self._actor_version} | Tập xem #{self._demo_ep} | Điểm: {ag.score}",
            True,
            (242, 248, 255),
        )
        self.viewport.blit(lt, (42, 19))

        vp_rect = pygame.Rect(14, 62, 832, 608)
        self.screen.blit(self.viewport, vp_rect.topleft)
        pygame.draw.rect(self.screen, (88, 224, 182), vp_rect, 2, border_radius=6)

        # 2. Khung Phải (408x608): Telemetry + Biểu đồ Reward + 4 nút điều khiển
        panel = pygame.Rect(858, 62, 408, 608)
        pygame.draw.rect(self.screen, (18, 24, 48), panel, border_radius=12)
        pygame.draw.rect(self.screen, (84, 114, 168), panel, 2, border_radius=12)

        st_col = (255, 108, 118) if err_str else ((95, 245, 165) if self.training_done else (255, 218, 78))
        self.screen.blit(f_sm.render(status_str[:42], True, st_col), (panel.x + 14, panel.y + 12))

        # Thanh tiến độ timesteps
        ratio = max(0.0, min(1.0, ts_done / max(1, self.target_timesteps)))
        pb = pygame.Rect(panel.x + 14, panel.y + 42, panel.width - 28, 22)
        pygame.draw.rect(self.screen, (26, 34, 62), pb, border_radius=7)
        if ratio > 0:
            pygame.draw.rect(self.screen, (85, 232, 168), (pb.x + 2, pb.y + 2, max(6, int((pb.width - 4) * ratio)), 18), border_radius=6)
        pygame.draw.rect(self.screen, (128, 158, 205), pb, 1, border_radius=7)
        pt = f_xs.render(f"{ts_done:,} / {self.target_timesteps:,} bước ({int(ratio * 100)}%)", True, (255, 255, 255))
        self.screen.blit(pt, pt.get_rect(center=pb.center))

        # Bảng 4 thông số
        stats = [
            f"Tốc độ train: {sps:,.0f} steps/s",
            f"Chu kỳ cập nhật não: {upd_cnt}",
            f"Reward trung bình: {m_rew:+.1f}  (Best: {b_rew:+.1f})" if b_rew > -900 else "Reward trung bình: đang đo...",
            f"Tỷ lệ Về Đích (25 tập gần): {w_rate:.1f}%",
        ]
        for i, s_line in enumerate(stats):
            self.screen.blit(f_xs.render(s_line, True, (224, 236, 255)), (panel.x + 16, panel.y + 76 + i * 24))

        # Biểu đồ Reward trực tiếp
        chart_r = pygame.Rect(panel.x + 14, panel.y + 182, panel.width - 28, 188)
        _draw_reward_chart(self.screen, chart_r, hist)

        if err_str:
            self.screen.blit(f_xs.render(err_str[:48], True, (255, 130, 138)), (panel.x + 14, chart_r.bottom + 10))
            self.screen.blit(f_xs.render("Cài đặt: pip install -r requirements-ai.txt", True, (255, 224, 118)), (panel.x + 14, chart_r.bottom + 32))

        # 4 nút điều khiển lớn
        self._btn_rects = []
        paused = self._pause_evt.is_set()
        btn_specs = [
            ("pause", "TIẾP TỤC HUẤN LUYỆN" if paused else "TẠM DỪNG HUẤN LUYỆN", (62, 118, 186)),
            ("save", "LƯU CHECKPOINT (.ZIP)", (72, 148, 108)),
            ("export", "XUẤT ONNX VÀO GAME (1 CHẠM)", (186, 128, 42)),
            ("stop", "DỪNG & QUAY LẠI AI LAB", (162, 52, 68)),
        ]
        by = panel.bottom - 216
        for bid, blbl, bcol in btn_specs:
            br = pygame.Rect(panel.x + 16, by, panel.width - 32, 44)
            self._btn_rects.append((br, bid))
            hov = br.collidepoint(mouse_pos)
            fill = tuple(min(255, c + 24) for c in bcol) if hov else bcol
            pygame.draw.rect(self.screen, fill, br, border_radius=9)
            pygame.draw.rect(self.screen, (235, 244, 255) if hov else (130, 152, 195), br, 2 if hov else 1, border_radius=9)
            ts = f_sm.render(blbl, True, (255, 255, 255))
            self.screen.blit(ts, ts.get_rect(center=br.center))
            by += 52

        if toast_s:
            tb = pygame.Rect(gs.SCREEN_WIDTH // 2 - 220, gs.SCREEN_HEIGHT - 44, 440, 34)
            pygame.draw.rect(self.screen, (26, 78, 56), tb, border_radius=8)
            pygame.draw.rect(self.screen, (112, 248, 178), tb, 2, border_radius=8)
            ts = f_sm.render(toast_s, True, (255, 248, 220))
            self.screen.blit(ts, ts.get_rect(center=tb.center))

    async def run(self) -> str:
        self._start_training_worker()
        try:
            while True:
                dt = min(self.clock.tick(gs.FPS) / 1000.0, gs.MAX_DT)
                with self._lock:
                    if self.toast_timer > 0.0:
                        self.toast_timer = max(0.0, self.toast_timer - dt)
                mouse_pos = get_virtual_mouse_pos()
                for event in pygame.event.get():
                    if self.dm.handle_window_event(event):
                        continue
                    if event.type == pygame.QUIT:
                        self._stop_evt.set()
                        return "quit_app"
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            self._stop_evt.set()
                            return "ai_lab"
                        elif event.key == pygame.K_SPACE:
                            if self._pause_evt.is_set():
                                self._pause_evt.clear()
                            else:
                                self._pause_evt.set()
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        pos = map_event_pos(event.pos)
                        for r, bid in self._btn_rects:
                            if r.collidepoint(pos):
                                play_sound("menu_click", volume=0.65)
                                if bid == "pause":
                                    if self._pause_evt.is_set():
                                        self._pause_evt.clear()
                                    else:
                                        self._pause_evt.set()
                                elif bid == "save":
                                    self._save_req.set()
                                elif bid == "export":
                                    self._export_req.set()
                                elif bid == "stop":
                                    self._stop_evt.set()
                                    return "ai_lab"
                                break

                self._step_demo_preview()
                self.draw(mouse_pos)
                present_frame()
                await asyncio.sleep(0)
        finally:
            self._stop_evt.set()
            if self._worker_thread is not None and self._worker_thread.is_alive():
                self._worker_thread.join(timeout=1.5)


async def run_ai_lab_action(screen: pygame.Surface, action_str: str) -> str:
    """Bộ điều phối chạy các chế độ AI Lab trực quan từ MenuRouter (`AILAB:watch:...` / `arena` / `train`)."""
    parts = action_str.split(":")
    sub = parts[1] if len(parts) > 1 else "watch"
    if sub == "watch":
        idx = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
        map_id = parts[3] if len(parts) > 3 else "valley"
        models = discover_ai_models()
        mspec = models[idx % len(models)][0] if models else "fallback"
        return await AISpectatorSession(screen, model_spec=mspec, map_id=map_id, arena_mode=False).run()
    if sub == "arena":
        map_id = parts[2] if len(parts) > 2 else "valley"
        return await AISpectatorSession(screen, model_spec="fallback", map_id=map_id, arena_mode=True).run()
    if sub == "train":
        stage = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
        steps = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 100000
        resume_idx = int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else -1
        resume_path = None
        if resume_idx >= 0:
            models = discover_ai_models()
            if resume_idx < len(models) and models[resume_idx][0].endswith(".zip"):
                resume_path = models[resume_idx][0]
        return await LivePPOTrainingSession(
            screen,
            stage=stage,
            target_timesteps=steps,
            resume_path=resume_path,
        ).run()
    return "ai_lab"
