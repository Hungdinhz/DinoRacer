"""
Pure-Python asyncio RFC 6455 WebSocket Client (`AsyncWSClient`).
Connects to either `server/run.py` (stdlib transport) or FastAPI/uvicorn `/ws`.
Non-blocking send/recv queues allow 60fps Pygame loop integration without stalling!
"""
from __future__ import annotations

import asyncio
import base64
from collections import deque
import os
import time
from typing import Any, Optional
from urllib.parse import urlparse

from server.ws_transport import WSTransportConn, compute_ws_accept, read_http_headers
from src.net.protocol import decode_msg, encode_msg


class AsyncWSClient:
    """Async RFC 6455 WebSocket client speaking DinoRacer JSON protocol v1."""

    def __init__(self, url: str = "ws://127.0.0.1:8000/ws") -> None:
        self.url = url
        self.conn: Optional[WSTransportConn] = None
        self.connected = False
        self.last_error = ""
        self.rtt_ms: float = 0.0
        self.incoming: deque[dict[str, Any]] = deque(maxlen=256)
        self._recv_task: Optional[asyncio.Task] = None

    async def connect(self, timeout: float = 5.0) -> bool:
        parsed = urlparse(self.url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if parsed.scheme == "wss" else 80)
        path = parsed.path or "/ws"
        if parsed.query:
            path = f"{path}?{parsed.query}"

        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port, ssl=(parsed.scheme == "wss")),
                timeout=timeout,
            )
            ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
            req = (
                f"GET {path} HTTP/1.1\r\n"
                f"Host: {host}:{port}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {ws_key}\r\n"
                "Sec-WebSocket-Version: 13\r\n"
                "\r\n"
            ).encode("ascii")
            writer.write(req)
            await writer.drain()

            # Read HTTP 101 response
            first = await asyncio.wait_for(reader.readline(), timeout=timeout)
            if b"101" not in first:
                self.last_error = f"Handshake failed: {first.decode('latin-1', errors='replace').strip()}"
                writer.close()
                await writer.wait_closed()
                return False
            headers: dict[str, str] = {}
            while True:
                line = await reader.readline()
                if not line or line in (b"\r\n", b"\n"):
                    break
                raw = line.decode("latin-1").strip()
                if ":" in raw:
                    k, v = raw.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            expected_accept = compute_ws_accept(ws_key)
            if headers.get("sec-websocket-accept", "") != expected_accept:
                self.last_error = "Invalid Sec-WebSocket-Accept header"
                writer.close()
                await writer.wait_closed()
                return False

            self.conn = WSTransportConn(reader, writer, is_client=True)
            self.connected = True
            self.last_error = ""
            self._recv_task = asyncio.create_task(self._recv_loop())
            return True
        except Exception as exc:
            self.last_error = str(exc)
            self.connected = False
            return False

    async def _recv_loop(self) -> None:
        while self.conn is not None and not self.conn.closed:
            raw = await self.conn.recv_text()
            if raw is None:
                break
            ok, msg, _ = decode_msg(raw)
            if not ok:
                continue
            if msg.get("type") == "pong":
                sent = float(msg.get("client_time", 0.0))
                if sent > 0.0:
                    self.rtt_ms = max(0.0, (time.monotonic() - sent) * 1000.0)
            self.incoming.append(msg)
        self.connected = False

    async def send(self, msg_type: str, payload: Optional[dict[str, Any]] = None) -> bool:
        if not self.connected or self.conn is None or self.conn.closed:
            return False
        try:
            await self.conn.send_text(encode_msg(msg_type, payload))
            return True
        except Exception as exc:
            self.last_error = str(exc)
            self.connected = False
            return False

    async def send_ping(self) -> bool:
        return await self.send("ping", {"client_time": time.monotonic()})

    def pop_messages(self) -> list[dict[str, Any]]:
        out = list(self.incoming)
        self.incoming.clear()
        return out

    async def wait_for(self, msg_type: str, timeout: float = 3.0) -> Optional[dict[str, Any]]:
        deadline = time.monotonic() + timeout
        stash: list[dict[str, Any]] = []
        found: Optional[dict[str, Any]] = None
        while time.monotonic() < deadline:
            while self.incoming:
                m = self.incoming.popleft()
                if m.get("type") == msg_type and found is None:
                    found = m
                else:
                    stash.append(m)
            if found is not None:
                break
            await asyncio.sleep(0.01)
        # Restore non-matching messages preserving order
        for m in reversed(stash):
            self.incoming.appendleft(m)
        return found

    async def close(self) -> None:
        self.connected = False
        if self._recv_task is not None:
            self._recv_task.cancel()
            try:
                await self._recv_task
            except (asyncio.CancelledError, Exception):
                pass
            self._recv_task = None
        if self.conn is not None:
            await self.conn.close()
            self.conn = None
