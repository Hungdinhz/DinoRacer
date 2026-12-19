"""
Pure-Python RFC 6455 asyncio WebSocket Server & Client Frame Codec.
Allows real loopback/LAN WebSocket multiplayer out-of-the-box with zero extra installs
(no dependency on external `websockets` or `wsproto` packages).
Also serves lightweight HTTP JSON endpoints (`/health`, `/api/rooms`, `/api/profile/rename`)
on the very same port!
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import struct
from typing import Awaitable, Callable, Optional

WS_MAGIC_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

OPCODE_TEXT = 0x1
OPCODE_CLOSE = 0x8
OPCODE_PING = 0x9
OPCODE_PONG = 0xA


def compute_ws_accept(sec_ws_key: str) -> str:
    digest = hashlib.sha1((sec_ws_key.strip() + WS_MAGIC_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


def encode_ws_frame(payload: bytes, opcode: int = OPCODE_TEXT, mask: bool = False) -> bytes:
    header = bytearray()
    header.append(0x80 | (opcode & 0x0F))
    n = len(payload)
    mask_bit = 0x80 if mask else 0x00
    if n < 126:
        header.append(mask_bit | n)
    elif n < 65536:
        header.append(mask_bit | 126)
        header.extend(struct.pack("!H", n))
    else:
        header.append(mask_bit | 127)
        header.extend(struct.pack("!Q", n))

    if mask:
        key = os.urandom(4)
        header.extend(key)
        masked = bytes(b ^ key[i & 3] for i, b in enumerate(payload))
        return bytes(header) + masked
    return bytes(header) + payload


async def read_ws_frame(reader: asyncio.StreamReader, max_size: int = 1_048_576) -> tuple[int, bytes]:
    """Read one RFC 6455 frame -> (opcode, unmasked_payload)."""
    head = await reader.readexactly(2)
    b0, b1 = head[0], head[1]
    opcode = b0 & 0x0F
    masked = bool(b1 & 0x80)
    length = b1 & 0x7F
    if length == 126:
        ext = await reader.readexactly(2)
        (length,) = struct.unpack("!H", ext)
    elif length == 127:
        ext = await reader.readexactly(8)
        (length,) = struct.unpack("!Q", ext)
    if length > max_size:
        raise ValueError(f"WebSocket frame too large: {length}")
    mask_key = await reader.readexactly(4) if masked else b""
    data = await reader.readexactly(length) if length > 0 else b""
    if masked:
        data = bytes(b ^ mask_key[i & 3] for i, b in enumerate(data))
    return opcode, data


class WSTransportConn:
    """Thin async wrapper over one RFC 6455 connection (server or client side)."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, is_client: bool = False) -> None:
        self.reader = reader
        self.writer = writer
        self.is_client = is_client
        self.closed = False
        self._write_lock = asyncio.Lock()

    @property
    def peer_ip(self) -> str:
        try:
            info = self.writer.get_extra_info("peername")
            if info and isinstance(info, (tuple, list)):
                return str(info[0])
        except Exception:
            pass
        return "unknown"

    async def send_text(self, text: str) -> None:
        if self.closed:
            return
        frame = encode_ws_frame(text.encode("utf-8"), opcode=OPCODE_TEXT, mask=self.is_client)
        async with self._write_lock:
            if self.closed:
                return
            self.writer.write(frame)
            await self.writer.drain()

    async def recv_text(self) -> Optional[str]:
        while not self.closed:
            try:
                opcode, payload = await read_ws_frame(self.reader)
            except (asyncio.IncompleteReadError, ConnectionError, OSError, ValueError):
                self.closed = True
                return None

            if opcode == OPCODE_CLOSE:
                await self.close()
                return None
            if opcode == OPCODE_PING:
                try:
                    pong = encode_ws_frame(payload, opcode=OPCODE_PONG, mask=self.is_client)
                    async with self._write_lock:
                        if not self.closed:
                            self.writer.write(pong)
                            await self.writer.drain()
                except Exception:
                    self.closed = True
                    return None
                continue
            if opcode == OPCODE_PONG:
                continue
            if opcode == OPCODE_TEXT:
                return payload.decode("utf-8", errors="replace")
        return None

    async def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            frame = encode_ws_frame(b"", opcode=OPCODE_CLOSE, mask=self.is_client)
            self.writer.write(frame)
            await self.writer.drain()
        except Exception:
            pass
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except Exception:
            pass


HttpHandler = Callable[[str, str, bytes], Awaitable[tuple[int, str, bytes]]]
WSHandler = Callable[[WSTransportConn, str], Awaitable[None]]


async def read_http_headers(reader: asyncio.StreamReader) -> tuple[str, str, dict[str, str]]:
    """Parse HTTP/1.1 request line + headers."""
    first = await reader.readline()
    if not first:
        raise EOFError("empty request")
    parts = first.decode("latin-1").strip().split(" ")
    if len(parts) < 2:
        raise ValueError("malformed HTTP request line")
    method, path = parts[0].upper(), parts[1]
    headers: dict[str, str] = {}
    while True:
        line = await reader.readline()
        if not line or line in (b"\r\n", b"\n"):
            break
        raw = line.decode("latin-1").strip()
        if ":" in raw:
            k, v = raw.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    return method, path, headers


def make_http_handler(ws_handler: WSHandler, http_handler: Optional[HttpHandler] = None):
    """Build asyncio.start_server client callback handling both WS upgrades & HTTP requests."""

    async def _handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            method, path, headers = await asyncio.wait_for(read_http_headers(reader), timeout=10.0)
        except Exception:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
            return

        upgrade = headers.get("upgrade", "").lower()
        ws_key = headers.get("sec-websocket-key", "")
        if upgrade == "websocket" and ws_key:
            accept = compute_ws_accept(ws_key)
            resp = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n"
                "\r\n"
            ).encode("ascii")
            writer.write(resp)
            await writer.drain()
            conn = WSTransportConn(reader, writer, is_client=False)
            try:
                await ws_handler(conn, path)
            finally:
                await conn.close()
            return

        # Plain HTTP endpoint (e.g., /health, /api/rooms, /api/profile/rename)
        content_len = int(headers.get("content-length", "0") or 0)
        body = b""
        if 0 < content_len <= 1_048_576:
            body = await reader.readexactly(content_len)
        if http_handler is not None:
            status, ctype, resp_body = await http_handler(method, path, body)
        else:
            status, ctype, resp_body = 404, "application/json", b'{"error":"not_found"}'

        reason = {200: "OK", 400: "Bad Request", 404: "Not Found", 429: "Too Many Requests"}.get(status, "OK")
        hdr = (
            f"HTTP/1.1 {status} {reason}\r\n"
            f"Content-Type: {ctype}\r\n"
            f"Content-Length: {len(resp_body)}\r\n"
            "Connection: close\r\n\r\n"
        ).encode("ascii")
        try:
            writer.write(hdr + resp_body)
            await writer.drain()
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass

    return _handle
