"""Stage 4 Unit Tests: Real Loopback Authoritative WebSocket Server + 2 Clients, Prediction, 100ms Interpolation, Anti-Cheat, Rename & 30s Reconnect."""
from __future__ import annotations

import asyncio
from pathlib import Path
import tempfile

from server.db import ProfileDB
from server.game_room import GameRoom, build_headless_room_sim
from server.run import StandaloneWSServer
from src.net.prediction import ClientPredictor, EntityInterpolator
from src.net.protocol import decode_msg, encode_msg, validate_client_input
from src.net.ws_client import AsyncWSClient
from src.sim.constants import SIM_DT
from src.sim.sim_types import SimInput
from src.ui.screens.menu_router import MenuRouter
from tests._helpers import HeadlessGameTestCase


class TestStage4OnlineMultiplayer(HeadlessGameTestCase):
    def test_protocol_sanitizer_ignores_injected_coords(self) -> None:
        raw = encode_msg(
            "input",
            {
                "seq": 7,
                "move_x": 999,
                "move_y": -5,
                "jump_pressed": True,
                "x": 99999,
                "y": -500,
                "hb_cx": 8888,
                "score": 999999,
                "coins": 999999,
            },
        )
        ok, msg, _ = decode_msg(raw)
        self.assertTrue(ok)
        ok_i, sinp, _ = validate_client_input(msg)
        self.assertTrue(ok_i)
        self.assertEqual(sinp.seq, 7)
        self.assertEqual(sinp.move_x, 1)  # clamped!
        self.assertEqual(sinp.move_y, -1)
        self.assertTrue(sinp.jump_pressed)

    def test_client_prediction_reconciliation_and_100ms_interpolation(self) -> None:
        # Prediction + reconciliation replay
        srv_sim = build_headless_room_sim(mode="pvp", seed=123)
        cli_sim = build_headless_room_sim(mode="pvp", seed=123)
        srv_sim.add_player("p1", name="Hero")
        cli_sim.add_player("p1", name="Hero")
        pred = ClientPredictor(cli_sim, "p1")

        # Client predicts 10 ticks ahead; server only processes first 4
        for t in range(10):
            stamped = pred.predict_step(SimInput(move_x=1), dt=SIM_DT)
            if t < 4:
                srv_sim.step({"p1": stamped}, dt=SIM_DT)

        snap = srv_sim.get_snapshot(server_time=1.0)
        pred.reconcile(snap, dt=SIM_DT)
        self.assertEqual(pred.last_reconciled_seq, 4)
        self.assertEqual(len(pred.pending_inputs), 6)

        # Now server catches up remaining 6 ticks -> positions must match identically!
        for _, rem_inp in list(pred.pending_inputs):
            srv_sim.step({"p1": rem_inp}, dt=SIM_DT)
        self.assertAlmostEqual(
            cli_sim.players["p1"].hb_cx,
            srv_sim.players["p1"].hb_cx,
            delta=0.5,
        )

        # 100ms EntityInterpolator linear midpoint check
        interp = EntityInterpolator(delay_sec=0.100)
        interp.push_snapshot({"server_time": 1.00, "players": {"p2": {"hb_cx": 100.0, "hb_bottom": 600.0, "vx": 100.0, "vy": 0.0}}})
        interp.push_snapshot({"server_time": 1.10, "players": {"p2": {"hb_cx": 200.0, "hb_bottom": 600.0, "vx": 100.0, "vy": 0.0}}})
        interp.push_snapshot({"server_time": 1.20, "players": {"p2": {"hb_cx": 300.0, "hb_bottom": 600.0, "vx": 100.0, "vy": 0.0}}})
        # render_time = 1.20 - 0.10 = 1.10 -> exact 200.0
        s1 = interp.sample_player("p2")
        self.assertAlmostEqual(s1["hb_cx"], 200.0, delta=0.1)
        # explicit render_time = 1.05 -> midpoint 150.0
        s2 = interp.sample_player("p2", render_time=1.05)
        self.assertAlmostEqual(s2["hb_cx"], 150.0, delta=0.1)

    def test_anticheat_rate_limit_and_30s_reconnect_grace(self) -> None:
        now = [100.0]
        room = GameRoom("TEST", mode="pvp", max_players=4, fill_bots=True, reconnect_grace_sec=30.0, clock=lambda: now[0])

        async def _noop(_msg: str) -> None:
            return

        ok, _, was_rec = room.add_or_reconnect_player("p1", "Alice", "dino", _noop)
        self.assertTrue(ok)
        self.assertFalse(was_rec)
        room.started = True
        room._populate_bots()
        # Bot auto-fill brings total members to 4
        self.assertEqual(len(room.members), 4)

        # Rate cap: 75 inputs accepted in 1s, 76th dropped!
        accepted = sum(1 for i in range(90) if room.submit_input("p1", SimInput(move_x=1, seq=i + 1)))
        self.assertEqual(accepted, 75)
        self.assertEqual(room.members["p1"].dropped_inputs, 15)

        # Disconnect & reconnect at +15s (inside 30s grace) -> slot preserved!
        room.mark_disconnected("p1")
        self.assertFalse(room.members["p1"].connected)
        now[0] += 15.0
        room.step_once()
        self.assertIn("p1", room.members)
        ok_r, _, was_rec2 = room.add_or_reconnect_player("p1", "Alice", "dino", _noop)
        self.assertTrue(ok_r)
        self.assertTrue(was_rec2)
        self.assertTrue(room.members["p1"].connected)

        # Disconnect and expire > 30s -> evicted cleanly
        room.mark_disconnected("p1")
        now[0] += 35.0
        room.step_once()
        self.assertNotIn("p1", room.members)

    def test_live_loopback_ws_two_clients_rename_and_lobby_ui(self) -> None:
        async def _scenario() -> None:
            with tempfile.TemporaryDirectory() as td:
                db = ProfileDB(Path(td) / "srv.sqlite3")
                srv = StandaloneWSServer(host="127.0.0.1", port=0, db=db)
                host, port = await srv.start()
                url = f"ws://{host}:{port}/ws"
                c1 = AsyncWSClient(url)
                c2 = AsyncWSClient(url)
                try:
                    self.assertTrue(await c1.connect())
                    self.assertTrue(await c2.connect())

                    await c1.send("join", {"player_id": "p_alpha", "name": "AlphaOne", "skin_id": "dino"})
                    await c2.send("join", {"player_id": "p_beta", "name": "BetaTwo", "skin_id": "slime_king"})
                    w1 = await c1.wait_for("welcome", timeout=2.0)
                    w2 = await c2.wait_for("welcome", timeout=2.0)
                    self.assertIsNotNone(w1)
                    self.assertIsNotNone(w2)

                    # Ping/Pong RTT
                    await c1.send_ping()
                    pong = await c1.wait_for("pong", timeout=2.0)
                    self.assertIsNotNone(pong)

                    # Server-authoritative rename via WS (1st free, 2nd costs 50 gems)
                    await c1.send("rename", {"name": "Rồng Alpha"})
                    rr1 = await c1.wait_for("rename_result", timeout=2.0)
                    self.assertTrue(rr1["ok"])
                    self.assertEqual(rr1["cost"], 0)
                    db.set_gems("p_alpha", 80)
                    await c1.send("rename", {"name": "Chiến Thần"})
                    rr2 = await c1.wait_for("rename_result", timeout=2.0)
                    self.assertTrue(rr2["ok"])
                    self.assertEqual(rr2["cost"], 50)
                    self.assertEqual(rr2["gems"], 30)

                    # Create room, join from c2, start with bots auto-filled to 4
                    await c1.send("create_room", {"mode": "pvp", "map_id": "valley", "fill_bots": True})
                    rs1 = await c1.wait_for("room_state", timeout=2.0)
                    self.assertIsNotNone(rs1)
                    rid = rs1["room_id"]
                    await c2.send("join_room", {"room_id": rid})
                    await asyncio.sleep(0.08)
                    await c1.send("start_room", {})

                    # Send movement inputs (plus fake injected x/y which server MUST ignore!)
                    start_x = srv.manager.rooms[rid].sim.players["p_alpha"].hb_cx
                    for seq in range(1, 22):
                        await c1.send("input", {"seq": seq, "move_x": 1, "x": 999999, "hb_cx": 999999})
                        await asyncio.sleep(0.016)
                    await asyncio.sleep(0.10)

                    # Read latest snapshot delivered after inputs ran
                    msgs_c1 = c1.pop_messages()
                    snaps_c1 = [m for m in msgs_c1 if m.get("type") == "snapshot"]
                    if not snaps_c1:
                        sm = await c1.wait_for("snapshot", timeout=2.0)
                        if sm:
                            snaps_c1.append(sm)
                    self.assertTrue(len(snaps_c1) >= 1)
                    snap = snaps_c1[-1]["snapshot"]
                    self.assertEqual(len(snap["players"]), 4)  # 2 humans + 2 server bots!
                    p_a = snap["players"]["p_alpha"]
                    self.assertEqual(p_a["name"], "Chiến Thần")
                    self.assertGreater(p_a["hb_cx"], start_x + 5.0)
                    self.assertLess(p_a["hb_cx"], 2000.0)  # Fake x=999999 ignored!
                    self.assertGreater(p_a["ack_seq"], 0)
                    # Snapshot also arrives at c2
                    msgs_c2 = [m for m in c2.pop_messages() if m.get("type") == "snapshot"]
                    if not msgs_c2:
                        sc2 = await c2.wait_for("snapshot", timeout=2.0)
                        self.assertIsNotNone(sc2)
                finally:
                    await c1.close()
                    await c2.close()
                    await srv.stop()
                    db.close()

        asyncio.run(_scenario())

        # Lobby UI smoke test
        menu = MenuRouter(self.screen)
        menu._set_state(MenuRouter.STATE_ONLINE_LOBBY)
        menu._render_active_screen((640, 360))
        self.assertEqual(len(menu._button_rects), 2)
