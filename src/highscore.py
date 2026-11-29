"""
High Score - Lớp tương thích quản lý điểm cao nhất thông qua Offline-First Storage.
Không gọi trực tiếp PostgreSQL từ game client.
"""
from __future__ import annotations

from src.storage import get_profile


def load_highscore() -> tuple[int, int]:
    """Trả về (human_highscore, ai_highscore) từ hồ sơ cục bộ."""
    profile = get_profile()
    return profile.get_best_human_score(), profile.get_highscore("ai")


def load_mode_highscore(mode: str = "classic") -> int:
    """Lấy kỷ lục riêng của từng chế độ chơi."""
    return get_profile().get_highscore(mode)


def save_highscore(human: int | None = None, ai: int | None = None, mode: str = "classic") -> bool:
    """Cập nhật kỷ lục người chơi / AI vào local storage. Trả về True nếu có kỷ lục mới."""
    profile = get_profile()
    updated = False
    if human is not None:
        if profile.update_highscore(mode, human):
            updated = True
    if ai is not None:
        if profile.update_highscore("ai", ai):
            updated = True
    return updated
