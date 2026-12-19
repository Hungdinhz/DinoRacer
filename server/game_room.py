"""
Authoritative GameRoom running `src/sim/WorldSim` at 60Hz fixed tick
and broadcasting versioned JSON snapshots at 25Hz.
Features:
- Max N players (default 4); empty slots auto-filled by Server-Side AI Bots.
- 30-second reconnect grace holding slot & sim entity state.
- Basic anti-cheat: input-only schema validation, input rate cap (<= 75/s), velocity bounds.
- Supports both PvE (1-lane co-op course/boss) and PvP (1-lane competitive).
"""
from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
import random
import time
from typing import Awaitable, Callable, Optional

import config.settings as gs
from src.net.protocol import encode_msg
from src.sim.constants import SIM_DT, SIM_HZ, TILE_SIZE, TileId
from src.sim.sim_types import SimBoss, SimInput, SimPlayer
from src.sim.world_sim import SimTileMap, WorldSim

MAX_INPUTS_PER_SEC = 75
SERVER_BOT_NAMES: tuple[str, ...] = ("RexBot", "SlimeAI", "NovaBot", "CapyZero")

SendFn = Callable[[str], Awaitable[None]]


def build_headless_room_sim(
    mode: str = "pve",
    map_id: str = "valley",
    seed: int = 42,
    boss_coop: bool = False,
) -> WorldSim:
    """Build deterministic headless WorldSim course with zero Pygame dependencies."""
    rng = random.Random(seed)
    cols = 42 if boss_coop else 110
    rows = 17
    floor_row = 14
    tm = SimTileMap(cols, rows, tile_size=TILE_SIZE)

    for c in range(cols):
        for r in range(floor_row, rows):
            tm.set_tile(c, r, TileId.SOLID)
    for r in range(rows):
        tm.set_tile(0, r, TileId.SOLID)
        tm.set_tile(cols - 1, r, TileId.SOLID)

    if boss_coop:
        for c in range(6, 12):
            tm.set_tile(c, 10, TileId.ONE_WAY)
        for c in range(16, 24):
            tm.set_tile(c, 8, TileId.ONE_WAY)
        for c in range(28, 34):
            tm.set_tile(c, 10, TileId.ONE_WAY)
        tm.set_tile(18, 11, TileId.QUESTION, reward="sword")
        tm.set_tile(22, 11, TileId.QUESTION, reward="shield")
    else:
        # Mario-style blocks (ALWAYS >= 2 tiles clear above ground row 14!), tunnels & platforms
        for base in range(10, cols - 14, 16):
            tm.set_tile(base, 11, TileId.QUESTION, reward="coin")
            tm.set_tile(base + 2, 11, TileId.BRICK, reward="none")
            tm.set_tile(base + 3, 11, TileId.QUESTION, reward=rng.choice(["shield", "sword", "mushroom_big"]))
            tm.set_tile(base + 4, 11, TileId.BRICK, reward="none")
            for oc in range(base + 6, min(cols - 6, base + 10)):
                tm.set_tile(oc, 10, TileId.ONE_WAY)

    sim = WorldSim(
        tm,
        seed=seed,
        mode=("boss_coop" if boss_coop else mode),
        map_id=map_id,
        spawn_pos=(160.0, float(floor_row * TILE_SIZE)),
        goal_x=(None if boss_coop else float((cols - 8) * TILE_SIZE)),
        goal_ground_y=float(floor_row * TILE_SIZE),
        max_time_sec=180.0,
    )

    if boss_coop:
        sim.boss = SimBoss(
            boss_id="mega_golem",
            x=float(26 * TILE_SIZE),
            y=float(floor_row * TILE_SIZE - 136),
            hp=260,
            max_hp=260,
            min_x=float(4 * TILE_SIZE),
            max_x=float((cols - 4) * TILE_SIZE),
        )
    else:
        for c in range(8, cols - 12, 4):
            sim.add_coin(float(c * TILE_SIZE + 6), float((floor_row - 2) * TILE_SIZE))
        for c in range(18, cols - 14, 14):
            kind = rng.choice(["walker", "shell", "walker"])
            sim.add_enemy(kind, float(c * TILE_SIZE), float(floor_row * TILE_SIZE - 44))
    return sim


@dataclass
class RoomMember:
    player_id: str
    name: str
    skin_id: str = "dino"
    is_bot: bool = False
    connected: bool = True
    disconnected_at: Optional[float] = None
    send_fn: Optional[SendFn] = None
    latest_input: SimInput = field(default_factory=SimInput)
    pending_edge_inputs: deque[SimInput] = field(default_factory=lambda: deque(maxlen=16))
    input_timestamps: deque[float] = field(default_factory=lambda: deque(maxlen=120))
    dropped_inputs: int = 0


class GameRoom:
    """One authoritative online multiplayer room."""

    def __init__(
        self,
        room_id: str,
        mode: str = "pve",
        map_id: str = "valley",
        max_players: int = gs.MAX_PLAYERS_PER_ROOM,
        fill_bots: bool = True,
        boss_coop: bool = False,
        seed: Optional[int] = None,
        sim_hz: int = SIM_HZ,
        broadcast_hz: int = gs.SERVER_BROADCAST_HZ,
        reconnect_grace_sec: float = gs.RECONNECT_GRACE_SEC,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self.room_id = room_id
        self.mode = mode if mode in ("pve", "pvp") else "pve"
        self.map_id = map_id
        self.max_players = max(2, min(8, int(max_players)))
        self.fill_bots = bool(fill_bots)
        self.boss_coop = bool(boss_coop)
        self.seed = seed if seed is not None else random.randint(1, 999999)
        self.sim_hz = int(sim_hz)
        self.broadcast_every = max(1, round(self.sim_hz / max(1, int(broadcast_hz))))
        self.reconnect_grace_sec = float(reconnect_grace_sec)
        self._clock: Callable[[], float] = clock or time.monotonic

        self.members: dict[str, RoomMember] = {}
        self.host_id: Optional[str] = None
        self.started = False
        self.closed = False
        self.sim: WorldSim = build_headless_room_sim(
            mode=self.mode, map_id=self.map_id, seed=self.seed, boss_coop=self.boss_coop
        )
        self._tick_task: Optional[asyncio.Task] = None
        self._bot_agents: dict[str, object] = {}

    def human_count(self) -> int:
        return sum(1 for m in self.members.values() if not m.is_bot)

    def add_or_reconnect_player(
        self,
        player_id: str,
        name: str,
        skin_id: str,
        send_fn: SendFn,
    ) -> tuple[bool, str, bool]:
        """Add new human or seamlessly resume disconnected player within 30s grace.
        Returns (ok, error_code, was_reconnect).
        """
        existing = self.members.get(player_id)
        if existing is not None:
            now = self._clock()
            if (
                not existing.connected
                and existing.disconnected_at is not None
                and (now - existing.disconnected_at) <= self.reconnect_grace_sec
            ):
                existing.connected = True
                existing.disconnected_at = None
                existing.send_fn = send_fn
                existing.name = name
                existing.skin_id = skin_id
                if player_id in self.sim.players:
                    self.sim.players[player_id].connected = True
                    self.sim.players[player_id].name = name
                return True, "", True
            existing.send_fn = send_fn
            existing.connected = True
            return True, "", True

        # Evict a bot slot if room full of bots? If started we only allow joining if free non-bot slot
        if len(self.members) >= self.max_players:
            bot_key = next((k for k, m in self.members.items() if m.is_bot and not self.started), None)
            if bot_key is not None:
                self.members.pop(bot_key, None)
                self.sim.players.pop(bot_key, None)
                self._bot_agents.pop(bot_key, None)
            else:
                return False, "room_full", False

        slot_idx = len(self.members)
        m = RoomMember(player_id=player_id, name=name, skin_id=skin_id, is_bot=False, connected=True, send_fn=send_fn)
        self.members[player_id] = m
        if self.host_id is None:
            self.host_id = player_id
        self.sim.add_player(player_id, name=name, skin_id=skin_id, is_bot=False, spawn_offset_x=float(slot_idx * 34))
        return True, "", False

    def mark_disconnected(self, player_id: str) -> None:
        m = self.members.get(player_id)
        if m is None or m.is_bot:
            return
        m.connected = False
        m.disconnected_at = self._clock()
        m.send_fn = None
        if player_id in self.sim.players:
            self.sim.players[player_id].connected = False

    def update_member_name(self, player_id: str, new_name: str) -> None:
        m = self.members.get(player_id)
        if m is not None:
            m.name = new_name
        if player_id in self.sim.players:
            self.sim.players[player_id].name = new_name

    def _populate_bots(self) -> None:
        if not self.fill_bots:
            return
        bot_idx = 0
        while len(self.members) < self.max_players:
            bot_idx += 1
            bid = f"bot_{bot_idx}"
            while bid in self.members:
                bot_idx += 1
                bid = f"bot_{bot_idx}"
            bname = SERVER_BOT_NAMES[(bot_idx - 1) % len(SERVER_BOT_NAMES)]
            skins = ["slime_king", "dino2", "dino3", "ghost_knight"]
            bm = RoomMember(player_id=bid, name=bname, skin_id=skins[bot_idx % len(skins)], is_bot=True, connected=True)
            self.members[bid] = bm
            self.sim.add_player(
                bid,
                name=bname,
                skin_id=bm.skin_id,
                is_bot=True,
                bot_difficulty="normal",
                spawn_offset_x=float(len(self.members) * 30),
            )
            # Attach Stage 6 BotAgent (ONNX or fair 36-dim fallback) when available
            try:
                from src.ai.bot_agent import BotAgent
                self._bot_agents[bid] = BotAgent(difficulty="normal", seed=self.seed + bot_idx)
            except Exception:
                self._bot_agents[bid] = None

    def submit_input(self, player_id: str, inp: SimInput) -> bool:
        """Anti-cheat rate-limited input submission. Returns False if dropped."""
        m = self.members.get(player_id)
        if m is None or m.is_bot:
            return False
        now = self._clock()
        while m.input_timestamps and (now - m.input_timestamps[0]) >= 1.0:
            m.input_timestamps.popleft()
        if len(m.input_timestamps) >= MAX_INPUTS_PER_SEC:
            m.dropped_inputs += 1
            return False
        m.input_timestamps.append(now)
        m.latest_input = inp
        if inp.jump_pressed or inp.jump_released or inp.down_pressed or inp.sword_pressed or inp.skill_pressed:
            m.pending_edge_inputs.append(inp)
        return True

    def _compute_bot_input(self, bid: str, p: SimPlayer) -> SimInput:
        agent = self._bot_agents.get(bid)
        if agent is not None and hasattr(agent, "act"):
            try:
                return agent.act(self.sim, bid, dt=SIM_DT)
            except Exception:
                pass
        # Fair minimal forward fallback
        col_ahead = int((p.hb_cx + 44) // TILE_SIZE)
        foot_row = int(p.hb_bottom // TILE_SIZE)
        jp = p.is_on_ground and (
            self.sim.tilemap.is_solid(col_ahead, foot_row - 1)
            or (foot_row < self.sim.tilemap.rows and not self.sim.tilemap.is_solid(col_ahead, foot_row))
        )
        return SimInput(move_x=1, jump_pressed=jp, jump_held=jp)

    def start(self) -> None:
        if self.started:
            return
        self.started = True
        self._populate_bots()
        self._tick_task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        self.closed = True
        if self._tick_task is not None:
            self._tick_task.cancel()
            try:
                await self._tick_task
            except (asyncio.CancelledError, Exception):
                pass
            self._tick_task = None

    def step_once(self) -> list:
        """Advance exactly one authoritative tick (exposed for deterministic unit tests)."""
        now = self._clock()
        # Evict expired disconnected players (> 30s grace)
        for pid, m in list(self.members.items()):
            if not m.is_bot and not m.connected and m.disconnected_at is not None:
                if (now - m.disconnected_at) > self.reconnect_grace_sec:
                    self.members.pop(pid, None)
                    self.sim.players.pop(pid, None)

        inps: dict[str, SimInput] = {}
        for pid, m in self.members.items():
            if m.is_bot:
                p = self.sim.players.get(pid)
                if p is not None and p.alive:
                    inps[pid] = self._compute_bot_input(pid, p)
            elif m.connected:
                if m.pending_edge_inputs:
                    edge = m.pending_edge_inputs.popleft()
                    inps[pid] = edge
                else:
                    inps[pid] = SimInput(
                        move_x=m.latest_input.move_x,
                        move_y=m.latest_input.move_y,
                        jump_held=m.latest_input.jump_held,
                        seq=m.latest_input.seq,
                    )
        return self.sim.step(inps, dt=SIM_DT)

    def get_room_state_payload(self) -> dict:
        return {
            "room_id": self.room_id,
            "mode": self.mode,
            "map_id": self.map_id,
            "boss_coop": self.boss_coop,
            "max_players": self.max_players,
            "started": self.started,
            "host_id": self.host_id,
            "members": [
                {
                    "player_id": m.player_id,
                    "name": m.name,
                    "skin_id": m.skin_id,
                    "is_bot": m.is_bot,
                    "connected": m.connected,
                }
                for m in self.members.values()
            ],
        }

    async def broadcast(self, msg_type: str, payload: dict) -> None:
        raw = encode_msg(msg_type, payload)
        for m in list(self.members.values()):
            if m.connected and m.send_fn is not None:
                try:
                    await m.send_fn(raw)
                except Exception:
                    self.mark_disconnected(m.player_id)

    async def _run_loop(self) -> None:
        dt = 1.0 / self.sim_hz
        await self.broadcast("room_state", self.get_room_state_payload())
        while not self.closed:
            t0 = time.monotonic()
            events = self.step_once()
            for ev in events:
                if ev.kind in ("brick_break", "question_bump", "goal_reached", "pvp_hit", "boss_defeat", "match_end"):
                    await self.broadcast("event", {"event": ev.to_dict()})

            if self.sim.tick % self.broadcast_every == 0 or self.sim.match_over:
                snap = self.sim.get_snapshot(server_time=self._clock(), include_delta_clear=True)
                await self.broadcast("snapshot", {"snapshot": snap})

            if self.sim.match_over:
                break
            elapsed = time.monotonic() - t0
            await asyncio.sleep(max(0.001, dt - elapsed))
