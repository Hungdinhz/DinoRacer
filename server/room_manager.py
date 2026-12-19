"""
RoomManager - Coordinates WebSocket sessions, rooms, quick-matchmaking,
30s reconnect grace, and server-authoritative SQLite ProfileDB rename/avatar.
"""
from __future__ import annotations

import secrets
import time
from typing import Any, Callable, Optional

import config.settings as gs
from server.db import ProfileDB
from server.game_room import GameRoom, SendFn
from src.net.protocol import decode_msg, encode_msg, validate_client_input


class RoomManager:
    """Central authoritative multiplayer coordinator."""

    def __init__(
        self,
        db: ProfileDB,
        max_players_per_room: int = gs.MAX_PLAYERS_PER_ROOM,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self.db = db
        self.max_players_per_room = int(max_players_per_room)
        self._clock: Callable[[], float] = clock or time.monotonic
        self.rooms: dict[str, GameRoom] = {}
        self.player_room: dict[str, str] = {}

    def list_rooms(self) -> list[dict[str, Any]]:
        out = []
        for room in self.rooms.values():
            if not room.closed:
                out.append(room.get_room_state_payload())
        return out

    def create_room(
        self,
        mode: str = "pve",
        map_id: str = "valley",
        fill_bots: bool = True,
        boss_coop: bool = False,
        room_id: Optional[str] = None,
    ) -> GameRoom:
        rid = (room_id or secrets.token_hex(3)).upper()
        while rid in self.rooms:
            rid = secrets.token_hex(3).upper()
        room = GameRoom(
            room_id=rid,
            mode=mode,
            map_id=map_id,
            max_players=self.max_players_per_room,
            fill_bots=fill_bots,
            boss_coop=boss_coop,
            clock=self._clock,
        )
        self.rooms[rid] = room
        return room

    async def handle_connection(self, send_fn: SendFn, recv_fn, peer_ip: str = "unknown") -> None:
        """Drive one client WebSocket session speaking protocol v1."""
        player_id: Optional[str] = None
        player_name: str = "Player"
        skin_id: str = "dino"

        try:
            while True:
                raw = await recv_fn()
                if raw is None:
                    break
                ok, msg, err = decode_msg(raw)
                if not ok:
                    await send_fn(encode_msg("error", {"error": err}))
                    continue

                mtype = msg["type"]

                if mtype == "ping":
                    await send_fn(
                        encode_msg(
                            "pong",
                            {"client_time": msg.get("client_time", 0.0), "server_time": self._clock()},
                        )
                    )
                    continue

                if mtype == "join":
                    pid = str(msg.get("player_id") or "").strip()[:32]
                    if not pid:
                        pid = f"p_{secrets.token_hex(5)}"
                    pref_name = str(msg.get("name") or f"Slime_{pid[:4]}")
                    pref_av = str(msg.get("avatar_id") or "slime_king")
                    skin_id = str(msg.get("skin_id") or "dino")
                    prof = self.db.ensure_player(pid, default_name=pref_name, avatar_id=pref_av)
                    player_id = prof["player_id"]
                    player_name = prof["name"]

                    rejoined_room = None
                    old_rid = self.player_room.get(player_id)
                    if old_rid and old_rid in self.rooms and not self.rooms[old_rid].closed:
                        r_old = self.rooms[old_rid]
                        if player_id in r_old.members:
                            r_old.add_or_reconnect_player(player_id, player_name, skin_id, send_fn)
                            rejoined_room = r_old

                    await send_fn(
                        encode_msg(
                            "welcome",
                            {
                                "player_id": player_id,
                                "profile": prof,
                                "server_time": self._clock(),
                                "rejoined_room_id": rejoined_room.room_id if rejoined_room else None,
                            },
                        )
                    )
                    if rejoined_room is not None:
                        await rejoined_room.broadcast("room_state", rejoined_room.get_room_state_payload())
                    continue

                if player_id is None:
                    await send_fn(encode_msg("error", {"error": "not_joined"}))
                    continue

                if mtype == "rename":
                    res = self.db.rename_player_atomic(
                        player_id,
                        str(msg.get("name", "")),
                        rate_key=f"{player_id}:{peer_ip}",
                    )
                    if res.get("ok"):
                        player_name = res["name"]
                        rid = self.player_room.get(player_id)
                        if rid and rid in self.rooms:
                            self.rooms[rid].update_member_name(player_id, player_name)
                            await self.rooms[rid].broadcast("room_state", self.rooms[rid].get_room_state_payload())
                    await send_fn(encode_msg("rename_result", res))
                    continue

                if mtype == "list_rooms":
                    await send_fn(encode_msg("room_list", {"rooms": self.list_rooms()}))
                    continue

                if mtype == "create_room":
                    room = self.create_room(
                        mode=str(msg.get("mode", "pve")),
                        map_id=str(msg.get("map_id", "valley")),
                        fill_bots=bool(msg.get("fill_bots", True)),
                        boss_coop=bool(msg.get("boss_coop", False)),
                        room_id=msg.get("room_id"),
                    )
                    room.add_or_reconnect_player(player_id, player_name, skin_id, send_fn)
                    self.player_room[player_id] = room.room_id
                    await room.broadcast("room_state", room.get_room_state_payload())
                    continue

                if mtype in ("join_room", "quick_join"):
                    room: Optional[GameRoom] = None
                    if mtype == "join_room":
                        rid = str(msg.get("room_id", "")).upper().strip()
                        room = self.rooms.get(rid)
                    else:
                        want_mode = str(msg.get("mode", "pve"))
                        for cand in self.rooms.values():
                            if not cand.closed and not cand.started and cand.mode == want_mode and cand.human_count() < cand.max_players:
                                room = cand
                                break
                        if room is None:
                            room = self.create_room(mode=want_mode, map_id=str(msg.get("map_id", "valley")))
                    if room is None or room.closed:
                        await send_fn(encode_msg("error", {"error": "room_not_found"}))
                        continue
                    ok_j, j_err, _ = room.add_or_reconnect_player(player_id, player_name, skin_id, send_fn)
                    if not ok_j:
                        await send_fn(encode_msg("error", {"error": j_err}))
                        continue
                    self.player_room[player_id] = room.room_id
                    await room.broadcast("room_state", room.get_room_state_payload())
                    continue

                if mtype == "start_room":
                    rid = self.player_room.get(player_id)
                    room = self.rooms.get(rid) if rid else None
                    if room is None:
                        await send_fn(encode_msg("error", {"error": "no_room"}))
                        continue
                    room.start()
                    await room.broadcast("room_state", room.get_room_state_payload())
                    continue

                if mtype == "input":
                    rid = self.player_room.get(player_id)
                    room = self.rooms.get(rid) if rid else None
                    if room is None:
                        continue
                    ok_i, sim_inp, err_i = validate_client_input(msg)
                    if not ok_i:
                        await send_fn(encode_msg("error", {"error": err_i}))
                        continue
                    accepted = room.submit_input(player_id, sim_inp)
                    if not accepted:
                        await send_fn(encode_msg("error", {"error": "input_rate_limited"}))
                    continue

                if mtype == "leave":
                    rid = self.player_room.pop(player_id, None)
                    if rid and rid in self.rooms:
                        r = self.rooms[rid]
                        r.members.pop(player_id, None)
                        r.sim.players.pop(player_id, None)
                        await r.broadcast("room_state", r.get_room_state_payload())
                    continue
        finally:
            if player_id is not None:
                rid = self.player_room.get(player_id)
                if rid and rid in self.rooms:
                    self.rooms[rid].mark_disconnected(player_id)

    async def shutdown(self) -> None:
        for room in list(self.rooms.values()):
            await room.stop()
