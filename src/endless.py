"""
Endless Mode - Chế độ chạy vô tận chuẩn thương mại, dùng chung engine lõi với GameManager
(đầy đủ đồ họa nền, vật phẩm, pixel-perfect collision, pause, cảm ứng, skin, lưu kỷ lục & thành tựu).
"""
from __future__ import annotations

import pygame
from src.game_manager import GameManager


class EndlessGame(GameManager):
    """Chế độ Endless: không giới hạn điểm, tốc độ tăng dần."""

    def __init__(self, screen: pygame.Surface) -> None:
        super().__init__(screen, is_ai_mode=False, mode="endless")


async def run_endless(screen: pygame.Surface) -> str:
    """Chạy chế độ Endless (async tương thích Pygbag)."""
    game = EndlessGame(screen)
    return await game.run_human_mode()
