"""
Versioned JSON WebSocket Protocol (v1) + Strict Input Sanitizer.
Clients send ONLY inputs (never coordinates); server ignores any injected x/y fields.
"""
from __future__ import annotations

import json
from typing import Any

from src.sim.sim_types import SimInput

PROTOCOL_VERSION = 1

CLIENT_MSG_TYPES: frozenset[str] = frozenset({
    "join",
    "list_rooms",
    "create_room",
    "join_room",
    "quick_join",
    "start_room",
    "input",
    "ping",
    "leave",
    "rename",
})

SERVER_MSG_TYPES: frozenset[str] = frozenset({
    "welcome",
    "room_list",
    "room_state",
    "snapshot",
    "event",
    "pong",
    "rename_result",
    "error",
})

ALL_MSG_TYPES: frozenset[str] = CLIENT_MSG_TYPES | SERVER_MSG_TYPES


def encode_msg(msg_type: str, payload: dict[str, Any] | None = None) -> str:
    body: dict[str, Any] = {"v": PROTOCOL_VERSION, "type": str(msg_type)}
    if payload:
        body.update(payload)
    return json.dumps(body, ensure_ascii=False, separators=(",", ":"))


def decode_msg(raw_text: str) -> tuple[bool, dict[str, Any], str]:
    """Validate versioned JSON envelope -> (ok, data, error_code)."""
    try:
        obj = json.loads(raw_text)
    except (TypeError, ValueError, json.JSONDecodeError):
        return False, {}, "invalid_json"
    if not isinstance(obj, dict):
        return False, {}, "invalid_envelope"
    if obj.get("v") != PROTOCOL_VERSION:
        return False, {}, "version_mismatch"
    mtype = obj.get("type")
    if not isinstance(mtype, str) or mtype not in ALL_MSG_TYPES:
        return False, {}, "unknown_type"
    return True, obj, ""


def validate_client_input(payload: dict[str, Any]) -> tuple[bool, SimInput, str]:
    """Strictly sanitize client input packet.

    CRITICAL ANTI-CHEAT:
    - Ignores any `x`, `y`, `hb_cx`, `hb_bottom`, `score`, `coins`, `hp` fields sent by client!
    - Clamps move_x / move_y to {-1, 0, 1}.
    - Enforces booleans on buttons and integer seq >= 0.
    """
    try:
        raw_seq = payload.get("seq", 0)
        if not isinstance(raw_seq, int) or isinstance(raw_seq, bool) or raw_seq < 0:
            return False, SimInput(), "bad_seq"

        raw_mx = payload.get("move_x", 0)
        raw_my = payload.get("move_y", 0)
        if isinstance(raw_mx, bool) or not isinstance(raw_mx, (int, float)):
            return False, SimInput(), "bad_move_x"
        if isinstance(raw_my, bool) or not isinstance(raw_my, (int, float)):
            return False, SimInput(), "bad_move_y"

        mx = -1 if raw_mx < 0 else (1 if raw_mx > 0 else 0)
        my = -1 if raw_my < 0 else (1 if raw_my > 0 else 0)

        sim_inp = SimInput(
            move_x=mx,
            move_y=my,
            jump_pressed=bool(payload.get("jump_pressed", False)),
            jump_held=bool(payload.get("jump_held", False)),
            jump_released=bool(payload.get("jump_released", False)),
            down_pressed=bool(payload.get("down_pressed", False)),
            sword_pressed=bool(payload.get("sword_pressed", False)),
            skill_pressed=bool(payload.get("skill_pressed", False)),
            seq=raw_seq,
        )
        return True, sim_inp, ""
    except Exception:
        return False, SimInput(), "bad_input"
