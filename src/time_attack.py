"""
Time Attack Mode - Chế độ đua thời gian chuẩn thương mại, dùng chung engine lõi với GameManager
(đầy đủ đếm ngược 3-2-1, đồ họa nền, vật phẩm, pixel-perfect collision, pause, cảm ứng,
phân biệt TIME'S UP vs GAME OVER, lưu kỷ lục & mở khóa thành tựu time_attack_20/50).
"""
from __future__ import annotations

import pygame
import config.settings as gs
from src.game_manager import GameManager


class TimeAttackGame(GameManager):
    """Chế độ Time Attack: ghi điểm tối đa trước khi hết thời gian."""

    def __init__(self, screen: pygame.Surface, difficulty: str = "normal") -> None:
        limit = gs.TIME_ATTACK_LIMITS.get(difficulty, 90.0)
        super().__init__(screen, is_ai_mode=False, mode="time_attack", time_limit=limit)


async def run_time_attack(screen: pygame.Surface, difficulty: str = "normal") -> str:
    """Chạy chế độ Time Attack (async tương thích Pygbag)."""
    game = TimeAttackGame(screen, difficulty=difficulty)
    return await game.run_human_mode()
