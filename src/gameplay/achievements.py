"""
Achievements System - Hệ thống 22 thành tựu Offline-First lưu trong User Data Dir.
Hỗ trợ song ngữ VI/EN, dùng mã huy hiệu gọn (không dùng Unicode emoji bị lỗi ô vuông trên SDL_ttf).
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from src.core.i18n import get_language
from src.core.paths import get_user_file

ACHIEVEMENTS: dict[str, dict[str, Any]] = {
    # Score achievements
    "score_100": {
        "name_en": "Beginner Runner",
        "name_vi": "Tân Binh Tốc Độ",
        "desc_en": "Score 100 points in a run",
        "desc_vi": "Đạt 100 điểm trong một ván",
        "badge": "100",
        "color": (120, 210, 120),
        "requirement": {"type": "score", "value": 100},
    },
    "score_500": {
        "name_en": "Intermediate Runner",
        "name_vi": "Chiến Binh Đường Đua",
        "desc_en": "Score 500 points in a run",
        "desc_vi": "Đạt 500 điểm trong một ván",
        "badge": "500",
        "color": (80, 190, 255),
        "requirement": {"type": "score", "value": 500},
    },
    "score_1000": {
        "name_en": "Expert Runner",
        "name_vi": "Chuyên Gia Khủng Long",
        "desc_en": "Score 1000 points in a run",
        "desc_vi": "Đạt 1000 điểm trong một ván",
        "badge": "1K",
        "color": (255, 190, 60),
        "requirement": {"type": "score", "value": 1000},
    },
    "score_5000": {
        "name_en": "Master Runner",
        "name_vi": "Huyền Thoại Tốc Độ",
        "desc_en": "Score 5000 points in Endless",
        "desc_vi": "Đạt 5000 điểm ở chế độ Vô Tận",
        "badge": "5K",
        "color": (255, 110, 220),
        "requirement": {"type": "score", "value": 5000},
    },
    # Obstacles passed
    "obstacles_50": {
        "name_en": "Dodger",
        "name_vi": "Người Né Đòn",
        "desc_en": "Dodge 50 obstacles total",
        "desc_vi": "Vượt tổng cộng 50 chướng ngại vật",
        "badge": "D50",
        "color": (130, 220, 170),
        "requirement": {"type": "obstacles", "value": 50},
    },
    "obstacles_200": {
        "name_en": "Expert Dodger",
        "name_vi": "Bậc Thầy Nhảy Né",
        "desc_en": "Dodge 200 obstacles total",
        "desc_vi": "Vượt tổng cộng 200 chướng ngại vật",
        "badge": "D200",
        "color": (90, 200, 255),
        "requirement": {"type": "obstacles", "value": 200},
    },
    "obstacles_500": {
        "name_en": "Dodge Master",
        "name_vi": "Thần Né Vật Cản",
        "desc_en": "Dodge 500 obstacles total",
        "desc_vi": "Vượt tổng cộng 500 chướng ngại vật",
        "badge": "D500",
        "color": (255, 205, 70),
        "requirement": {"type": "obstacles", "value": 500},
    },
    # Games played
    "games_10": {
        "name_en": "Regular Player",
        "name_vi": "Người Chơi Quen Thuộc",
        "desc_en": "Complete 10 games",
        "desc_vi": "Hoàn thành 10 ván chơi",
        "badge": "G10",
        "color": (160, 210, 255),
        "requirement": {"type": "games", "value": 10},
    },
    "games_50": {
        "name_en": "Dedicated Player",
        "name_vi": "Đam Mê Bất Tận",
        "desc_en": "Complete 50 games",
        "desc_vi": "Hoàn thành 50 ván chơi",
        "badge": "G50",
        "color": (255, 180, 90),
        "requirement": {"type": "games", "value": 50},
    },
    "games_100": {
        "name_en": "Game Enthusiast",
        "name_vi": "Cựu Binh DinoRacer",
        "desc_en": "Complete 100 games",
        "desc_vi": "Hoàn thành 100 ván chơi",
        "badge": "G100",
        "color": (255, 130, 170),
        "requirement": {"type": "games", "value": 100},
    },
    # Training data (AI Lab / PVE)
    "data_100": {
        "name_en": "Data Collector",
        "name_vi": "Nhà Thu Thập Dữ Liệu",
        "desc_en": "Record 100 AI training samples",
        "desc_vi": "Thu thập 100 mẫu huấn luyện AI",
        "badge": "AI1",
        "color": (120, 230, 220),
        "requirement": {"type": "data", "value": 100},
    },
    "data_1000": {
        "name_en": "Data Master",
        "name_vi": "Kỹ Sư Dữ Liệu AI",
        "desc_en": "Record 1000 AI training samples",
        "desc_vi": "Thu thập 1000 mẫu huấn luyện AI",
        "badge": "AI2",
        "color": (100, 180, 255),
        "requirement": {"type": "data", "value": 1000},
    },
    "data_10000": {
        "name_en": "Big Data Expert",
        "name_vi": "Chuyên Gia Big Data",
        "desc_en": "Record 10000 AI training samples",
        "desc_vi": "Thu thập 10000 mẫu huấn luyện AI",
        "badge": "AI3",
        "color": (210, 140, 255),
        "requirement": {"type": "data", "value": 10000},
    },
    # Time Attack
    "time_attack_20": {
        "name_en": "Speed Demon",
        "name_vi": "Ác Quỷ Tốc Độ",
        "desc_en": "Pass 20 obstacles in Time Attack",
        "desc_vi": "Vượt 20 vật cản trong Đua Thời Gian",
        "badge": "T20",
        "color": (255, 215, 80),
        "requirement": {"type": "time_attack", "value": 20},
    },
    "time_attack_50": {
        "name_en": "Time Lord",
        "name_vi": "Chúa Tể Thời Gian",
        "desc_en": "Pass 50 obstacles in Time Attack",
        "desc_vi": "Vượt 50 vật cản trong Đua Thời Gian",
        "badge": "T50",
        "color": (255, 130, 60),
        "requirement": {"type": "time_attack", "value": 50},
    },
    # PVE Win Streak
    "win_streak_5": {
        "name_en": "On Fire",
        "name_vi": "Chuỗi Thắng Rực Lửa",
        "desc_en": "Win 5 PVE matches in a row",
        "desc_vi": "Thắng 5 trận PVE liên tiếp",
        "badge": "W5",
        "color": (255, 120, 70),
        "requirement": {"type": "streak", "value": 5},
    },
    "win_streak_10": {
        "name_en": "Unstoppable",
        "name_vi": "Bất Khả Chiến Bại",
        "desc_en": "Win 10 PVE matches in a row",
        "desc_vi": "Thắng 10 trận PVE liên tiếp",
        "badge": "W10",
        "color": (255, 70, 120),
        "requirement": {"type": "streak", "value": 10},
    },
    # Expansion v2 achievements (Maps, Items, Skins)
    "world_traveler": {
        "name_en": "World Explorer",
        "name_vi": "Nhà Thám Hiểm 5 Vùng Đất",
        "desc_en": "Play across all 5 themed maps",
        "desc_vi": "Trải nghiệm đủ cả 5 bản đồ chủ đề",
        "badge": "M5",
        "color": (105, 225, 255),
        "requirement": {"type": "maps_count", "value": 5},
    },
    "treasure_hunter": {
        "name_en": "Treasure Hunter",
        "name_vi": "Thợ Săn Kho Báu",
        "desc_en": "Open 5 Mystery Chests",
        "desc_vi": "Mở tổng cộng 5 Rương Bí Ẩn",
        "badge": "CH5",
        "color": (255, 215, 70),
        "requirement": {"type": "chests", "value": 5},
    },
    "skin_collector": {
        "name_en": "Style Collector",
        "name_vi": "Nhà Sưu Tầm Nhân Vật",
        "desc_en": "Unlock 4 different character skins",
        "desc_vi": "Sở hữu ít nhất 4 Skin nhân vật",
        "badge": "SK4",
        "color": (195, 115, 255),
        "requirement": {"type": "skins", "value": 4},
    },
    "neon_runner": {
        "name_en": "Neon Runner 2099",
        "name_vi": "Chiến Binh Neon 2099",
        "desc_en": "Score 300 points in Cyber Neon City",
        "desc_vi": "Đạt 300 điểm tại Thành Phố Neon 2099",
        "badge": "CYB",
        "color": (90, 245, 255),
        "requirement": {"type": "cyber_score", "value": 300},
    },
    "air_acrobat": {
        "name_en": "Sky Acrobat",
        "name_vi": "Vũ Công Không Trung",
        "desc_en": "Perform 10 mid-air Double Jumps",
        "desc_vi": "Thực hiện 10 pha Nhảy Kép trên không",
        "badge": "2J",
        "color": (125, 245, 200),
        "requirement": {"type": "double_jumps", "value": 10},
    },
    # Expansion v3 achievements (Story Campaign, Bosses, Active Skills, FEVER, Upgrades)
    "story_first_clear": {
        "name_en": "Chrono Explorer",
        "name_vi": "Khởi Đầu Huyền Thoại",
        "desc_en": "Clear your first Story stage",
        "desc_vi": "Hoàn thành màn chơi Cốt Truyện đầu tiên",
        "badge": "ST1",
        "color": (95, 225, 145),
        "requirement": {"type": "campaign_stages", "value": 1},
    },
    "boss_slayer_1": {
        "name_en": "First Boss Slayer",
        "name_vi": "Kẻ Săn Trùm Đầu Tiên",
        "desc_en": "Defeat any Chapter Boss",
        "desc_vi": "Đánh bại 1 Boss cuối chương bất kỳ",
        "badge": "B1",
        "color": (255, 165, 70),
        "requirement": {"type": "bosses_defeated", "value": 1},
    },
    "boss_slayer_all": {
        "name_en": "Master of 6 Bosses",
        "name_vi": "Thợ Săn 6 Trùm Huyền Thoại",
        "desc_en": "Defeat all 6 Chapter Bosses",
        "desc_vi": "Hạ gục trọn bộ cả 6 Boss cuối chương",
        "badge": "B6",
        "color": (255, 95, 115),
        "requirement": {"type": "bosses_defeated", "value": 6},
    },
    "story_champion": {
        "name_en": "Chrono Savior",
        "name_vi": "Phá Đảo Lõi Thời Không",
        "desc_en": "Clear Stage 6-10 and beat Story Mode",
        "desc_vi": "Đánh bại Chrono Rex (6-10) và phá đảo",
        "badge": "END",
        "color": (255, 215, 65),
        "requirement": {"type": "story_cleared", "value": 1},
    },
    "star_hunter": {
        "name_en": "Star Collector",
        "name_vi": "Thợ Săn 30 Sao",
        "desc_en": "Earn 30 total stars in Story Mode",
        "desc_vi": "Thu thập tổng cộng 30 Sao trong Cốt Truyện",
        "badge": "30S",
        "color": (255, 225, 85),
        "requirement": {"type": "campaign_stars", "value": 30},
    },
    "star_legend": {
        "name_en": "Galaxy Star Master",
        "name_vi": "Huyền Thoại 100 Sao",
        "desc_en": "Earn 100 total stars in Story Mode",
        "desc_vi": "Thu thập tổng cộng 100 Sao trong Cốt Truyện",
        "badge": "100S",
        "color": (255, 195, 65),
        "requirement": {"type": "campaign_stars", "value": 100},
    },
    "mini_boss_hunter": {
        "name_en": "Ambush Breaker",
        "name_vi": "Khắc Tinh Mini-Boss",
        "desc_en": "Defeat 3 Chapter Mini-Bosses (X-5)",
        "desc_vi": "Hạ gục 3 Mini-Boss giữa chương (X-5)",
        "badge": "MB3",
        "color": (245, 128, 72),
        "requirement": {"type": "mini_bosses_defeated", "value": 3},
    },
    "skill_master": {
        "name_en": "Ultimate Unleashed",
        "name_vi": "Bậc Thầy Tuyệt Chiêu",
        "desc_en": "Activate Hero Active Skills 15 times",
        "desc_vi": "Kích hoạt Kỹ Năng Chủ Động 15 lần",
        "badge": "SKL",
        "color": (90, 235, 255),
        "requirement": {"type": "skills_used", "value": 15},
    },
    "near_miss_pro": {
        "name_en": "Razor Reflex",
        "name_vi": "Phản Xạ Sát Nút",
        "desc_en": "Pull off 25 Near-Miss dodges",
        "desc_vi": "Thực hiện 25 pha Né Sát Nút cực đỉnh",
        "badge": "NM",
        "color": (255, 135, 215),
        "requirement": {"type": "near_misses", "value": 25},
    },
    "fever_king": {
        "name_en": "FEVER Overdrive",
        "name_vi": "Vua Trạng Thái FEVER",
        "desc_en": "Trigger FEVER Mode 5 times",
        "desc_vi": "Kích hoạt bùng nổ FEVER Mode 5 lần",
        "badge": "FVR",
        "color": (255, 185, 65),
        "requirement": {"type": "fevers", "value": 5},
    },
}


def _localize_achievement(aid: str, ach: dict[str, Any]) -> dict[str, Any]:
    lang = get_language()
    name = ach["name_vi"] if lang == "vi" else ach["name_en"]
    desc = ach["desc_vi"] if lang == "vi" else ach["desc_en"]
    return {
        "id": aid,
        "name": name,
        "description": desc,
        "badge": ach.get("badge", "*"),
        "icon": ach.get("badge", "*"),
        "color": ach.get("color", (255, 215, 0)),
        "requirement": ach.get("requirement", {}),
    }


def get_achievements_file() -> Path:
    """Đường dẫn file achievements trong thư mục User Data."""
    return get_user_file("achievements.json")


class Achievements:
    """Quản lý trạng thái thành tựu (ghi atomic an toàn)."""

    def __init__(self) -> None:
        self.achievements: dict[str, Any] = {}
        self.unlocked: set[str] = set()
        self.load()

    def load(self) -> None:
        path = get_achievements_file()
        try:
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.achievements = data.get("achievements", {})
                    self.unlocked = set(data.get("unlocked", []))
        except (OSError, json.JSONDecodeError, TypeError):
            self.achievements = {}
            self.unlocked = set()

    def save(self) -> None:
        path = get_achievements_file()
        tmp = path.with_suffix(".json.tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "achievements": self.achievements,
                        "unlocked": sorted(self.unlocked),
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
                f.flush()
            os.replace(tmp, path)
        except OSError:
            pass

    def unlock(self, achievement_id: str) -> bool:
        if achievement_id in ACHIEVEMENTS and achievement_id not in self.unlocked:
            self.unlocked.add(achievement_id)
            self.achievements[achievement_id] = {
                "unlocked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self.save()
            return True
        return False

    def check_and_unlock(self, stats: dict[str, int]) -> list[dict[str, Any]]:
        newly_unlocked: list[dict[str, Any]] = []
        for aid, ach in ACHIEVEMENTS.items():
            if aid in self.unlocked:
                continue
            req = ach.get("requirement", {})
            req_type = req.get("type")
            req_value = req.get("value", 0)
            current_value = stats.get(req_type, 0)
            if current_value >= req_value:
                if self.unlock(aid):
                    newly_unlocked.append(_localize_achievement(aid, ach))
        return newly_unlocked

    def get_all_achievements(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for aid, ach in ACHIEVEMENTS.items():
            item = _localize_achievement(aid, ach)
            item["unlocked"] = aid in self.unlocked
            item["unlocked_at"] = self.achievements.get(aid, {}).get("unlocked_at")
            result.append(item)
        return result

    def get_unlocked_count(self) -> int:
        return len(self.unlocked)

    def get_total_count(self) -> int:
        return len(ACHIEVEMENTS)


_achievements: Achievements | None = None


def get_achievements() -> Achievements:
    global _achievements
    if _achievements is None:
        _achievements = Achievements()
    return _achievements


def reset_achievements_cache() -> None:
    """Dùng cho unit test khi đổi DINORACER_DATA_DIR."""
    global _achievements
    _achievements = None


def check_achievements(
    score: int = 0,
    obstacles: int = 0,
    games: int = 0,
    data: int = 0,
    time_attack: int = 0,
    streak: int = 0,
    maps_count: int = 0,
    chests: int = 0,
    skins: int = 0,
    cyber_score: int = 0,
    double_jumps: int = 0,
    campaign_stages: int = 0,
    campaign_stars: int = 0,
    bosses_defeated: int = 0,
    mini_bosses_defeated: int = 0,
    story_cleared: int = 0,
    skills_used: int = 0,
    near_misses: int = 0,
    fevers: int = 0,
) -> list[dict[str, Any]]:
    stats = {
        "score": score,
        "obstacles": obstacles,
        "games": games,
        "data": data,
        "time_attack": time_attack,
        "streak": streak,
        "maps_count": maps_count,
        "chests": chests,
        "skins": skins,
        "cyber_score": cyber_score,
        "double_jumps": double_jumps,
        "campaign_stages": campaign_stages,
        "campaign_stars": campaign_stars,
        "bosses_defeated": bosses_defeated,
        "mini_bosses_defeated": mini_bosses_defeated,
        "story_cleared": story_cleared,
        "skills_used": skills_used,
        "near_misses": near_misses,
        "fevers": fevers,
    }
    return get_achievements().check_and_unlock(stats)
