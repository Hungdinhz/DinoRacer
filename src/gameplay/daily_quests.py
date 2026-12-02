"""
Daily Quests & 7-Day Login Streak - Cơ chế giữ chân người chơi quay lại mỗi ngày (Offline-First).
Sinh 3 nhiệm vụ cố định theo ngày hiện tại, tự cập nhật tiến độ sau mỗi ván chơi và cho phép nhận Xu + Kim Cương.
"""
from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

from src.core.storage import get_profile

QUEST_POOL: tuple[dict[str, Any], ...] = (
    {
        "id": "q_coins_40",
        "kind": "coins",
        "target": 40,
        "name_key": "dq_coins_40",
        "reward_coins": 60,
        "reward_gems": 5,
    },
    {
        "id": "q_obstacles_35",
        "kind": "obstacles",
        "target": 35,
        "name_key": "dq_obstacles_35",
        "reward_coins": 55,
        "reward_gems": 5,
    },
    {
        "id": "q_skills_3",
        "kind": "skills",
        "target": 3,
        "name_key": "dq_skills_3",
        "reward_coins": 65,
        "reward_gems": 6,
    },
    {
        "id": "q_near_miss_4",
        "kind": "near_miss",
        "target": 4,
        "name_key": "dq_near_miss_4",
        "reward_coins": 70,
        "reward_gems": 7,
    },
    {
        "id": "q_fever_1",
        "kind": "fever",
        "target": 1,
        "name_key": "dq_fever_1",
        "reward_coins": 75,
        "reward_gems": 8,
    },
    {
        "id": "q_story_1",
        "kind": "story_clear",
        "target": 1,
        "name_key": "dq_story_1",
        "reward_coins": 80,
        "reward_gems": 8,
    },
)

LOGIN_STREAK_REWARDS: tuple[dict[str, Any], ...] = (
    {"day": 1, "coins": 50, "gems": 5, "skin": None},
    {"day": 2, "coins": 80, "gems": 8, "skin": None},
    {"day": 3, "coins": 120, "gems": 10, "skin": None},
    {"day": 4, "coins": 150, "gems": 12, "skin": None},
    {"day": 5, "coins": 200, "gems": 15, "skin": None},
    {"day": 6, "coins": 260, "gems": 20, "skin": None},
    {"day": 7, "coins": 400, "gems": 40, "skin": "ninja_cat"},
)


def _today_str(today: str | None = None) -> str:
    return today if today else datetime.now().strftime("%Y-%m-%d")


def ensure_daily_quests(today: str | None = None) -> list[dict[str, Any]]:
    """Đảm bảo 3 nhiệm vụ ngày hôm nay đã được khởi tạo nhất quán."""
    date_key = _today_str(today)
    profile = get_profile()
    dq = profile.data.setdefault("daily_quests", {"date": "", "quests": []})
    if dq.get("date") == date_key and len(dq.get("quests", [])) == 3:
        return dq["quests"]

    # Chọn 3 nhiệm vụ khác nhau xác định theo hash của ngày hiện tại
    seed_int = int(hashlib.sha256(date_key.encode("utf-8")).hexdigest()[:8], 16)
    pool = list(QUEST_POOL)
    chosen: list[dict[str, Any]] = []
    for i in range(3):
        idx = (seed_int + i * 7) % len(pool)
        tpl = pool.pop(idx)
        chosen.append(
            {
                "id": tpl["id"],
                "kind": tpl["kind"],
                "name_key": tpl["name_key"],
                "target": int(tpl["target"]),
                "progress": 0,
                "reward_coins": int(tpl["reward_coins"]),
                "reward_gems": int(tpl["reward_gems"]),
                "claimed": False,
            }
        )
    dq["date"] = date_key
    dq["quests"] = chosen
    profile.save()
    return chosen


def update_daily_quest_progress(
    coins: int = 0,
    obstacles: int = 0,
    skills: int = 0,
    near_miss: int = 0,
    fever: int = 0,
    story_clear: int = 0,
    today: str | None = None,
) -> None:
    """Cộng dồn tiến độ sau mỗi ván chơi (Solo / Story / Boss Rush)."""
    quests = ensure_daily_quests(today=today)
    deltas = {
        "coins": max(0, int(coins)),
        "obstacles": max(0, int(obstacles)),
        "skills": max(0, int(skills)),
        "near_miss": max(0, int(near_miss)),
        "fever": max(0, int(fever)),
        "story_clear": max(0, int(story_clear)),
    }
    changed = False
    for q in quests:
        inc = deltas.get(q.get("kind", ""), 0)
        if inc > 0 and not q.get("claimed", False):
            new_prog = min(int(q["target"]), int(q.get("progress", 0)) + inc)
            if new_prog != q.get("progress", 0):
                q["progress"] = new_prog
                changed = True
    if changed:
        get_profile().save()


def claim_daily_quest(quest_id: str, today: str | None = None) -> tuple[bool, int, int]:
    """Nhận thưởng nhiệm vụ ngày nếu đã đủ tiến độ. Trả về (success, coins, gems)."""
    quests = ensure_daily_quests(today=today)
    profile = get_profile()
    for q in quests:
        if q["id"] == quest_id:
            if q.get("claimed", False) or int(q.get("progress", 0)) < int(q["target"]):
                return False, 0, 0
            q["claimed"] = True
            c = int(q["reward_coins"])
            g = int(q["reward_gems"])
            profile.data["coins"] = profile.coins + c
            profile.data["gems"] = profile.gems + g
            profile.save()
            return True, c, g
    return False, 0, 0


def get_login_streak_status(today: str | None = None) -> dict[str, Any]:
    """Trả về trạng thái điểm danh 7 ngày: ngày hiện tại (1..7) và có thể nhận hôm nay không."""
    date_key = _today_str(today)
    profile = get_profile()
    ls = profile.data.setdefault("login_streak", {"last_claim_date": "", "streak_day": 0})
    last_date = str(ls.get("last_claim_date", ""))
    streak_day = int(ls.get("streak_day", 0))
    can_claim = last_date != date_key
    next_day = (streak_day % 7) + 1 if can_claim else max(1, streak_day)
    return {
        "streak_day": streak_day,
        "next_day": next_day,
        "can_claim": can_claim,
        "last_claim_date": last_date,
        "rewards": LOGIN_STREAK_REWARDS,
    }


def claim_daily_login(today: str | None = None) -> tuple[bool, dict[str, Any] | None]:
    """Nhận quà điểm danh ngày hôm nay (chu kỳ 7 ngày; Ngày 7 tặng thêm Ninja Cat nếu chưa có)."""
    date_key = _today_str(today)
    profile = get_profile()
    ls = profile.data.setdefault("login_streak", {"last_claim_date": "", "streak_day": 0})
    if str(ls.get("last_claim_date", "")) == date_key:
        return False, None

    new_day = (int(ls.get("streak_day", 0)) % 7) + 1
    reward = LOGIN_STREAK_REWARDS[new_day - 1]
    ls["last_claim_date"] = date_key
    ls["streak_day"] = new_day

    profile.data["coins"] = profile.coins + int(reward["coins"])
    profile.data["gems"] = profile.gems + int(reward["gems"])
    skin_id = reward.get("skin")
    if skin_id:
        profile.grant_skin(skin_id, save=False)
    profile.save()
    return True, reward


def has_claimable_rewards(today: str | None = None) -> bool:
    """True nếu có ít nhất 1 nhiệm vụ ngày hoàn thành chưa nhận hoặc chưa điểm danh hôm nay."""
    if get_login_streak_status(today=today)["can_claim"]:
        return True
    for q in ensure_daily_quests(today=today):
        if not q.get("claimed", False) and int(q.get("progress", 0)) >= int(q["target"]):
            return True
    return False
