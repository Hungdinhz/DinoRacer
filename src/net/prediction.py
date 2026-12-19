"""
Client-Side Prediction, Server Reconciliation & 100ms Entity Interpolation.
Uses the exact same `src/sim/WorldSim` module as the authoritative server.
"""
from __future__ import annotations

from collections import deque
from typing import Any, Optional

from src.sim.constants import SIM_DT
from src.sim.sim_types import SimInput
from src.sim.world_sim import WorldSim


class ClientPredictor:
    """Predicts local player immediately at 60Hz and reconciles cleanly against server snapshots."""

    def __init__(self, local_sim: WorldSim, local_player_id: str, max_pending: int = 180) -> None:
        self.sim = local_sim
        self.local_id = local_player_id
        self.next_seq: int = 1
        self.pending_inputs: deque[tuple[int, SimInput]] = deque(maxlen=max_pending)
        self.last_reconciled_seq: int = 0
        self.last_correction_px: float = 0.0

    def predict_step(self, inp: SimInput, dt: float = SIM_DT) -> SimInput:
        """Assign monotonic seq, save input for reconciliation, and step local sim immediately."""
        seq = self.next_seq
        self.next_seq += 1
        stamped = SimInput(
            move_x=inp.move_x,
            move_y=inp.move_y,
            jump_pressed=inp.jump_pressed,
            jump_held=inp.jump_held,
            jump_released=inp.jump_released,
            down_pressed=inp.down_pressed,
            sword_pressed=inp.sword_pressed,
            skill_pressed=inp.skill_pressed,
            seq=seq,
        )
        self.pending_inputs.append((seq, stamped))
        self.sim.step({self.local_id: stamped}, dt=dt)
        return stamped

    def reconcile(self, server_snapshot: dict[str, Any], dt: float = SIM_DT) -> None:
        """Snap local player to authoritative server state at `ack_seq` and replay unacked inputs."""
        players = server_snapshot.get("players", {})
        srv_p = players.get(self.local_id)
        local_p = self.sim.players.get(self.local_id)
        if srv_p is None or local_p is None:
            return

        prev_x, prev_y = local_p.hb_cx, local_p.hb_bottom
        ack_seq = int(srv_p.get("ack_seq", 0))
        self.last_reconciled_seq = max(self.last_reconciled_seq, ack_seq)

        # Apply authoritative server state for local player
        local_p.apply_snapshot(srv_p)

        # Drop acknowledged inputs & replay remaining unacked inputs in order
        while self.pending_inputs and self.pending_inputs[0][0] <= ack_seq:
            self.pending_inputs.popleft()

        for _, p_inp in self.pending_inputs:
            self.sim._step_player(local_p, p_inp, dt, [])

        self.last_correction_px = ((local_p.hb_cx - prev_x) ** 2 + (local_p.hb_bottom - prev_y) ** 2) ** 0.5


class EntityInterpolator:
    """100ms buffered linear interpolation for smooth 60fps remote players & bots from 25Hz snapshots."""

    def __init__(self, delay_sec: float = 0.100, max_snapshots: int = 30) -> None:
        self.delay_sec = float(delay_sec)
        self.snapshots: deque[tuple[float, dict[str, Any]]] = deque(maxlen=max_snapshots)
        self._latest_server_time: float = 0.0

    def push_snapshot(self, snapshot: dict[str, Any]) -> None:
        ts = float(snapshot.get("server_time", 0.0))
        if self.snapshots and ts < self.snapshots[-1][0]:
            return
        self.snapshots.append((ts, snapshot))
        self._latest_server_time = ts

    def sample_player(self, player_id: str, render_time: Optional[float] = None) -> Optional[dict[str, Any]]:
        if not self.snapshots:
            return None
        rt = (self._latest_server_time - self.delay_sec) if render_time is None else float(render_time)

        # Find bracketing snapshots (t0 <= rt <= t1)
        prev_pair: Optional[tuple[float, dict[str, Any]]] = None
        next_pair: Optional[tuple[float, dict[str, Any]]] = None
        for pair in self.snapshots:
            if pair[0] <= rt:
                prev_pair = pair
            else:
                next_pair = pair
                break

        if prev_pair is None:
            return self.snapshots[0][1].get("players", {}).get(player_id)
        if next_pair is None:
            return prev_pair[1].get("players", {}).get(player_id)

        t0, s0 = prev_pair
        t1, s1 = next_pair
        p0 = s0.get("players", {}).get(player_id)
        p1 = s1.get("players", {}).get(player_id)
        if p0 is None:
            return p1
        if p1 is None:
            return p0

        span = max(1e-6, t1 - t0)
        alpha = max(0.0, min(1.0, (rt - t0) / span))
        out = dict(p1)
        out["hb_cx"] = p0["hb_cx"] + (p1["hb_cx"] - p0["hb_cx"]) * alpha
        out["hb_bottom"] = p0["hb_bottom"] + (p1["hb_bottom"] - p0["hb_bottom"]) * alpha
        out["vx"] = p0["vx"] + (p1["vx"] - p0["vx"]) * alpha
        out["vy"] = p0["vy"] + (p1["vy"] - p0["vy"]) * alpha
        return out
