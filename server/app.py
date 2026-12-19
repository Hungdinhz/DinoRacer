"""
FastAPI ASGI Application (optional `uvicorn server.app:app` deployment).
Exposes REST profile endpoints + WebSocket `/ws`.
For zero-extra-dependency standalone launch, run: `python -m server.run`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from server.db import ProfileDB
from server.room_manager import RoomManager

app = FastAPI(title="DinoRacer Authoritative Server", version="1.0.0")
_db = ProfileDB(Path("server_data") / "profiles.sqlite3")
_manager = RoomManager(_db)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {"ok": True, "rooms": len(_manager.rooms)}


@app.get("/api/rooms")
async def api_rooms() -> dict[str, Any]:
    return {"rooms": _manager.list_rooms()}


@app.post("/api/profile/rename")
async def api_rename(request: Request) -> JSONResponse:
    body = await request.json()
    pid = str(body.get("player_id", "")).strip()
    raw_name = str(body.get("name", ""))
    if not pid:
        return JSONResponse({"ok": False, "error": "missing_player_id"}, status_code=400)
    _db.ensure_player(pid)
    ip = request.client.host if request.client else "unknown"
    res = _db.rename_player_atomic(pid, raw_name, rate_key=f"{pid}:{ip}")
    status = 200 if res.get("ok") else (429 if res.get("error") == "rate_limited" else 400)
    return JSONResponse(res, status_code=status)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    peer_ip = ws.client.host if ws.client else "unknown"

    async def _send(text: str) -> None:
        await ws.send_text(text)

    async def _recv():
        try:
            return await ws.receive_text()
        except WebSocketDisconnect:
            return None

    await _manager.handle_connection(_send, _recv, peer_ip=peer_ip)
