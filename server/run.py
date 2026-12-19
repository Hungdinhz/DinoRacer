"""
Standalone Authoritative Multiplayer Server (`python -m server.run --host 127.0.0.1 --port 8000`).
Uses pure-Python RFC 6455 asyncio transport so it works immediately with zero extra pip installs!
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Optional

from server.db import ProfileDB
from server.room_manager import RoomManager
from server.ws_transport import WSTransportConn, make_http_handler


class StandaloneWSServer:
    """Embeddable async server exposing `/ws`, `/health`, `/api/rooms`, and `/api/profile/rename`."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8000,
        db_path: str | Path = Path("server_data") / "profiles.sqlite3",
        db: Optional[ProfileDB] = None,
    ) -> None:
        self.host = host
        self.port = int(port)
        self.owns_db = db is None
        self.db = db or ProfileDB(db_path)
        self.manager = RoomManager(self.db)
        self._server: Optional[asyncio.base_events.Server] = None

    async def _http_handler(self, method: str, path: str, body: bytes) -> tuple[int, str, bytes]:
        if method == "GET" and path == "/health":
            return 200, "application/json", json.dumps({"ok": True, "rooms": len(self.manager.rooms)}).encode("utf-8")
        if method == "GET" and path == "/api/rooms":
            return 200, "application/json", json.dumps({"rooms": self.manager.list_rooms()}).encode("utf-8")
        if method == "POST" and path == "/api/profile/rename":
            try:
                data = json.loads(body.decode("utf-8"))
                pid = str(data.get("player_id", "")).strip()
                raw_name = str(data.get("name", ""))
                if not pid:
                    return 400, "application/json", b'{"ok":false,"error":"missing_player_id"}'
                self.db.ensure_player(pid)
                res = self.db.rename_player_atomic(pid, raw_name, rate_key=pid)
                code = 200 if res.get("ok") else (429 if res.get("error") == "rate_limited" else 400)
                return code, "application/json", json.dumps(res, ensure_ascii=False).encode("utf-8")
            except Exception as exc:
                return 400, "application/json", json.dumps({"ok": False, "error": str(exc)}).encode("utf-8")
        return 404, "application/json", b'{"error":"not_found"}'

    async def _ws_handler(self, conn: WSTransportConn, path: str) -> None:
        await self.manager.handle_connection(conn.send_text, conn.recv_text, peer_ip=conn.peer_ip)

    async def start(self) -> tuple[str, int]:
        handler = make_http_handler(self._ws_handler, self._http_handler)
        self._server = await asyncio.start_server(handler, self.host, self.port)
        sock = self._server.sockets[0]
        addr = sock.getsockname()
        self.port = int(addr[1])
        return str(addr[0]), self.port

    async def serve_forever(self) -> None:
        host, port = await self.start()
        print(f"DinoRacer Authoritative Server listening on ws://{host}:{port}/ws (HTTP /health)")
        assert self._server is not None
        async with self._server:
            await self._server.serve_forever()

    async def stop(self) -> None:
        await self.manager.shutdown()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        if self.owns_db:
            self.db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="DinoRacer Authoritative WebSocket Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default=str(Path("server_data") / "profiles.sqlite3"))
    args = parser.parse_args()
    srv = StandaloneWSServer(host=args.host, port=args.port, db_path=args.db)
    try:
        asyncio.run(srv.serve_forever())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
