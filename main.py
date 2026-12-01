"""
DinoRacer Ultimate - Điểm khởi chạy chính (Desktop PC, PyInstaller .exe, Web Pygbag WASM).
100% Offline-First, thuần Python + Pygame ở runtime, không phụ thuộc nặng khi khởi động.
"""
from __future__ import annotations

import asyncio

from src.app import AppController


async def main() -> None:
    app = AppController(title="DinoRacer Ultimate")
    await app.run()


if __name__ == "__main__":
    asyncio.run(main())
