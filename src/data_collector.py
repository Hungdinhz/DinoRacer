"""
Data Collector - Thu thập dữ liệu huấn luyện AI (Offline-First, append-only JSONL).
Lưu tại thư mục User Data (không ghi đè file lớn trên main thread, không gọi PostgreSQL).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.ai_inference import extract_ai_features
from src.paths import get_user_file, is_web


def get_data_file_path() -> Path:
    """Đường dẫn file dữ liệu training định dạng JSONL (nhanh, append-only)."""
    return get_user_file("training_data.jsonl")


class DataCollector:
    """Thu thập dữ liệu huấn luyện AI cho AI Lab (tắt tự động ghi file trên Web)."""

    MAX_SESSION_SAMPLES = 2500

    def __init__(self) -> None:
        self.current_session_data: list[dict[str, Any]] = []
        self.use_database = False

    def get_inputs_from_game(self, dino, obstacles, game_speed: float, ground_y: float | None = None) -> list[float]:
        """Trả về vector 8 đặc trưng thống nhất qua extract_ai_features()."""
        return extract_ai_features(dino, obstacles, game_speed, ground_y=ground_y)

    def record_sample(
        self,
        dino,
        obstacles,
        game_speed: float,
        action: tuple[int, int],
        source: str = "human",
        ground_y: float | None = None,
        score: int = 0,
    ) -> None:
        """Ghi 1 mẫu dữ liệu vào bộ đệm session hiện tại."""
        if is_web() or len(self.current_session_data) >= self.MAX_SESSION_SAMPLES:
            return
        inputs = self.get_inputs_from_game(dino, obstacles, game_speed, ground_y=ground_y)
        self.current_session_data.append(
            {
                "inputs": [round(float(x), 4) for x in inputs],
                "outputs": {"jump": int(action[0]), "duck": int(action[1])},
                "source": source,
                "score": int(score),
            }
        )

    def save_session_data(self) -> int:
        """Append dữ liệu session hiện tại vào file JSONL và cập nhật bộ đếm profile."""
        if not self.current_session_data:
            return 0
        count = len(self.current_session_data)
        if not is_web():
            path = get_data_file_path()
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with open(path, "a", encoding="utf-8") as f:
                    for sample in self.current_session_data:
                        f.write(json.dumps(sample, separators=(",", ":")) + "\n")
            except OSError:
                count = 0
        self.current_session_data = []
        return count

    def load_data(self) -> list[dict[str, Any]]:
        """Đọc dữ liệu từ JSONL của người dùng."""
        samples: list[dict[str, Any]] = []
        path = get_data_file_path()
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            samples.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
            except OSError:
                pass
        return samples

    def get_training_data(self) -> list[dict[str, Any]]:
        return self.load_data()

    def get_data_stats(self) -> dict[str, Any]:
        data = self.load_data()
        human_count = sum(1 for d in data if d.get("source") == "human")
        ai_count = sum(1 for d in data if d.get("source") == "ai")
        return {
            "total": len(data),
            "human": human_count,
            "ai": ai_count,
            "source": "local",
        }

    def clear_data(self) -> bool:
        path = get_data_file_path()
        try:
            if path.exists():
                path.unlink()
            self.current_session_data = []
            return True
        except OSError:
            return False


_collector: DataCollector | None = None


def get_collector() -> DataCollector:
    global _collector
    if _collector is None:
        _collector = DataCollector()
    return _collector
