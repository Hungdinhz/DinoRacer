"""
Storage - Hệ thống lưu trữ Offline-First an toàn (Atomic JSON + HMAC-SHA256).
Lưu cài đặt, hồ sơ người chơi, kỷ lục, xu, skin và thống kê trong thư mục User Data của HĐH.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any

from src.core.paths import get_user_file

_INTEGRITY_KEY = b"DinoRacerUltimate-v1.0-LocalSave-Salt"

DEFAULT_SETTINGS: dict[str, Any] = {
    "music_enabled": True,
    "sound_enabled": True,
    "music_volume": 0.4,
    "sfx_volume": 0.8,
    "difficulty": "normal",
    "ai_difficulty": "medium",
    "skin_dino": "dino",
    "selected_map": "valley",  # 'valley' | 'desert' | 'volcano' | 'glacier' | 'cyber' | 'void_core' | 'cycle'
    "language": "vi",
    "fullscreen": False,
    "touch_controls": "auto",  # 'auto' | 'on' | 'off'
    "tutorial_seen": False,
    "dev_unlock_all": False,   # Mở khóa test toàn bộ 60 màn & 6 Boss khi phát triển
    "screen_shake_enabled": True,
    "pixel_perfect_scale": False,
    "server_url": "ws://127.0.0.1:8000/ws",
}

DEFAULT_PROFILE: dict[str, Any] = {
    "highscores": {
        "classic": 0,
        "endless": 0,
        "time_attack": 0,
        "pve": 0,
        "ai": 0,
        "boss_rush": 0,
    },
    "coins": 0,
    "gems": 15,
    "player_id": "",
    "player_name": "SlimePlayer",
    "avatar_id": "slime_king",
    "name_change_count": 0,
    "unlocked_skins": ["dino"],
    "maps_played": [],
    "chests_opened": 0,
    "total_double_jumps": 0,
    "cyber_best": 0,
    "total_games": 0,
    "total_obstacles": 0,
    "best_time_attack_obstacles": 0,
    "current_win_streak": 0,
    "best_win_streak": 0,
    "training_samples": 0,
    "total_skills_used": 0,
    "total_near_misses": 0,
    "total_fevers": 0,
    "campaign": {
        "version": 0,
        "unlocked_stages": ["1-1"],
        "stars": {},
        "star_coins": {},
        "bosses_defeated": [],
        "mini_bosses_defeated": 0,
        "story_cleared": False,
    },
    "upgrades": {
        "max_hp": 0,
        "skill_charge": 0,
        "boss_damage": 0,
        "buff_duration": 0,
        "coin_magnet": 0,
        "coin_bonus": 0,
        "sword_mastery": 0,
        "stomp_shockwave": 0,
        "armor_iframes": 0,
        "dash_agility": 0,
        "fever_mastery": 0,
        "relic_fortune": 0,
    },
    "fossils_collected": [],
    "daily_quests": {
        "date": "",
        "quests": [],
    },
    "login_streak": {
        "last_claim_date": "",
        "streak_day": 0,
    },
    "purchases": {
        "remove_ads": False,
        "packs_bought": [],
    },
}


def _sign_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hmac.new(_INTEGRITY_KEY, raw, hashlib.sha256).hexdigest()[:16]


def _atomic_write_json(path: Path, payload: dict[str, Any], signed: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wrapper = {"data": payload, "sig": _sign_payload(payload)} if signed else payload
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(wrapper, f, indent=2, ensure_ascii=False)
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError:
            pass
    os.replace(tmp_path, path)


def _deep_merge(defaults: dict[str, Any], loaded: dict[str, Any]) -> dict[str, Any]:
    merged = json.loads(json.dumps(defaults))
    for k, v in loaded.items():
        if k in merged and isinstance(merged[k], dict) and isinstance(v, dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def _safe_read_json(path: Path, default: dict[str, Any], signed: bool = False) -> dict[str, Any]:
    if not path.exists():
        return json.loads(json.dumps(default))
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if signed and isinstance(raw, dict) and "data" in raw and "sig" in raw:
            data = raw["data"]
            expected = _sign_payload(data)
            if hmac.compare_digest(str(raw["sig"]), expected):
                return _deep_merge(default, data)
            return json.loads(json.dumps(default))
        if isinstance(raw, dict):
            return _deep_merge(default, raw)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        pass
    return json.loads(json.dumps(default))


class GameSettingsStore:
    """Singleton quản lý cấu hình game lưu local an toàn."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self.load()

    @property
    def path(self) -> Path:
        return get_user_file("settings.json")

    def load(self) -> None:
        self._data = _safe_read_json(self.path, DEFAULT_SETTINGS, signed=False)
        from src.core.i18n import set_language
        set_language(self._data.get("language", "vi"))

    def save(self) -> None:
        try:
            _atomic_write_json(self.path, self._data, signed=False)
        except OSError:
            pass

    @property
    def music_enabled(self) -> bool:
        return bool(self._data.get("music_enabled", True))

    @music_enabled.setter
    def music_enabled(self, val: bool) -> None:
        self._data["music_enabled"] = bool(val)

    @property
    def sound_enabled(self) -> bool:
        return bool(self._data.get("sound_enabled", True))

    @sound_enabled.setter
    def sound_enabled(self, val: bool) -> None:
        self._data["sound_enabled"] = bool(val)

    @property
    def music_volume(self) -> float:
        return max(0.0, min(1.0, float(self._data.get("music_volume", 0.4))))

    @music_volume.setter
    def music_volume(self, val: float) -> None:
        self._data["music_volume"] = round(max(0.0, min(1.0, float(val))), 2)

    @property
    def sfx_volume(self) -> float:
        return max(0.0, min(1.0, float(self._data.get("sfx_volume", 0.8))))

    @sfx_volume.setter
    def sfx_volume(self, val: float) -> None:
        self._data["sfx_volume"] = round(max(0.0, min(1.0, float(val))), 2)

    @property
    def difficulty(self) -> str:
        val = self._data.get("difficulty", "normal")
        return val if val in ("easy", "normal", "hard") else "normal"

    @difficulty.setter
    def difficulty(self, val: str) -> None:
        if val in ("easy", "normal", "hard"):
            self._data["difficulty"] = val

    @property
    def ai_difficulty(self) -> str:
        val = self._data.get("ai_difficulty", "medium")
        return val if val in ("easy", "medium", "hard") else "medium"

    @ai_difficulty.setter
    def ai_difficulty(self, val: str) -> None:
        if val in ("easy", "medium", "hard"):
            self._data["ai_difficulty"] = val

    @property
    def skin_dino(self) -> str:
        from config.skins import get_valid_skin_ids
        val = self._data.get("skin_dino", "dino")
        return val if val in get_valid_skin_ids() else "dino"

    @skin_dino.setter
    def skin_dino(self, val: str) -> None:
        from config.skins import get_valid_skin_ids
        if val in get_valid_skin_ids():
            self._data["skin_dino"] = val

    @property
    def selected_map(self) -> str:
        from config.maps import VALID_MAP_SELECTIONS
        val = self._data.get("selected_map", "valley")
        return val if val in VALID_MAP_SELECTIONS else "valley"

    @selected_map.setter
    def selected_map(self, val: str) -> None:
        from config.maps import VALID_MAP_SELECTIONS
        if val in VALID_MAP_SELECTIONS:
            self._data["selected_map"] = val

    @property
    def language(self) -> str:
        val = self._data.get("language", "vi")
        return val if val in ("vi", "en") else "vi"

    @language.setter
    def language(self, val: str) -> None:
        if val in ("vi", "en"):
            self._data["language"] = val
            from src.core.i18n import set_language
            set_language(val)

    @property
    def fullscreen(self) -> bool:
        return bool(self._data.get("fullscreen", False))

    @fullscreen.setter
    def fullscreen(self, val: bool) -> None:
        self._data["fullscreen"] = bool(val)

    @property
    def touch_controls(self) -> str:
        val = self._data.get("touch_controls", "auto")
        return val if val in ("auto", "on", "off") else "auto"

    @touch_controls.setter
    def touch_controls(self, val: str) -> None:
        if val in ("auto", "on", "off"):
            self._data["touch_controls"] = val

    @property
    def tutorial_seen(self) -> bool:
        return bool(self._data.get("tutorial_seen", False))

    @tutorial_seen.setter
    def tutorial_seen(self, val: bool) -> None:
        self._data["tutorial_seen"] = bool(val)

    @property
    def screen_shake_enabled(self) -> bool:
        return bool(self._data.get("screen_shake_enabled", True))

    @screen_shake_enabled.setter
    def screen_shake_enabled(self, val: bool) -> None:
        self._data["screen_shake_enabled"] = bool(val)

    @property
    def pixel_perfect_scale(self) -> bool:
        return bool(self._data.get("pixel_perfect_scale", False))

    @pixel_perfect_scale.setter
    def pixel_perfect_scale(self, val: bool) -> None:
        self._data["pixel_perfect_scale"] = bool(val)

    @property
    def server_url(self) -> str:
        return str(self._data.get("server_url", "ws://127.0.0.1:8000/ws"))

    @server_url.setter
    def server_url(self, val: str) -> None:
        self._data["server_url"] = str(val).strip() or "ws://127.0.0.1:8000/ws"

    @property
    def dev_unlock_all(self) -> bool:
        return bool(self._data.get("dev_unlock_all", False))

    @dev_unlock_all.setter
    def dev_unlock_all(self, val: bool) -> None:
        self._data["dev_unlock_all"] = bool(val)

    def get_difficulty_multiplier(self) -> float:
        from config.settings import DIFFICULTY_MULTIPLIERS
        return DIFFICULTY_MULTIPLIERS.get(self.difficulty, 1.0)

    def get_ai_difficulty_multiplier(self) -> float:
        from config.settings import AI_DIFFICULTY_MULTIPLIERS
        return AI_DIFFICULTY_MULTIPLIERS.get(self.ai_difficulty, 1.0)


class PlayerProfileStore:
    """Singleton quản lý điểm cao, xu, skin mở khóa và thống kê thành tích."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self.load()

    @property
    def path(self) -> Path:
        return get_user_file("profile.json")

    def load(self) -> None:
        self._data = _safe_read_json(self.path, DEFAULT_PROFILE, signed=True)
        self._migrate_campaign_if_needed()

    def _migrate_campaign_if_needed(self) -> None:
        """
        Nâng cấp an toàn save cũ (bản 18 màn v1) sang cấu trúc 60 màn (v2):
        Giữ nguyên 100% Xu, Gem, Skin, Nâng cấp & Thành tựu; đặt lại lộ trình Cốt Truyện về 1-1.
        """
        from config.campaign import CAMPAIGN_SCHEMA_VERSION

        camp = self._data.get("campaign")
        if not isinstance(camp, dict):
            self._data["campaign"] = {
                "version": CAMPAIGN_SCHEMA_VERSION,
                "unlocked_stages": ["1-1"],
                "stars": {},
                "bosses_defeated": [],
                "mini_bosses_defeated": 0,
                "story_cleared": False,
            }
            return
        ver = int(camp.get("version", 1))
        has_legacy_data = ver < CAMPAIGN_SCHEMA_VERSION and (
            bool(camp.get("stars")) or len(camp.get("unlocked_stages", [])) > 1 or bool(camp.get("story_cleared"))
        )
        if has_legacy_data:
            self._data["campaign"] = {
                "version": CAMPAIGN_SCHEMA_VERSION,
                "unlocked_stages": ["1-1"],
                "stars": {},
                "bosses_defeated": [],
                "mini_bosses_defeated": 0,
                "story_cleared": False,
            }
            self.save()
        elif ver < CAMPAIGN_SCHEMA_VERSION:
            camp["version"] = CAMPAIGN_SCHEMA_VERSION
            camp.setdefault("mini_bosses_defeated", 0)

    def save(self) -> None:
        try:
            _atomic_write_json(self.path, self._data, signed=True)
        except OSError:
            pass

    @property
    def data(self) -> dict[str, Any]:
        return self._data

    def get_highscore(self, mode: str = "classic") -> int:
        return int(self._data.get("highscores", {}).get(mode, 0))

    def get_best_human_score(self) -> int:
        hs = self._data.get("highscores", {})
        return max(
            int(hs.get("classic", 0)),
            int(hs.get("endless", 0)),
            int(hs.get("time_attack", 0)),
            int(hs.get("pve", 0)),
        )

    def update_highscore(self, mode: str, score: int) -> bool:
        score = max(0, int(score))
        hs = self._data.setdefault("highscores", {})
        prev = int(hs.get(mode, 0))
        if score > prev:
            hs[mode] = score
            self.save()
            return True
        return False

    @property
    def coins(self) -> int:
        return int(self._data.get("coins", 0))

    def add_coins(self, amount: int) -> int:
        amount = max(0, int(amount))
        self._data["coins"] = self.coins + amount
        self.save()
        return self._data["coins"]

    @property
    def gems(self) -> int:
        return int(self._data.get("gems", 0))

    def add_gems(self, amount: int) -> int:
        amount = max(0, int(amount))
        self._data["gems"] = self.gems + amount
        self.save()
        return self._data["gems"]

    def spend_gems(self, amount: int) -> bool:
        amount = max(0, int(amount))
        if self.gems < amount:
            return False
        self._data["gems"] = self.gems - amount
        self.save()
        return True

    @property
    def player_id(self) -> str:
        pid = str(self._data.get("player_id", "")).strip()
        if not pid:
            import uuid
            pid = f"p_{uuid.uuid4().hex[:12]}"
            self._data["player_id"] = pid
            self.save()
        return pid

    @property
    def player_name(self) -> str:
        return str(self._data.get("player_name", "SlimePlayer") or "SlimePlayer")

    @property
    def avatar_id(self) -> str:
        return str(self._data.get("avatar_id", "slime_king") or "slime_king")

    @avatar_id.setter
    def avatar_id(self, val: str) -> None:
        from config.skins import get_valid_skin_ids
        if val in get_valid_skin_ids():
            self._data["avatar_id"] = val
            self.save()

    @property
    def name_change_count(self) -> int:
        return int(self._data.get("name_change_count", 0))

    def sync_from_server_profile(self, payload: dict[str, Any]) -> None:
        """Apply authoritative server profile response (name, gems, avatar, name_change_count)."""
        if "name" in payload:
            self._data["player_name"] = str(payload["name"])
        if "gems" in payload:
            self._data["gems"] = max(0, int(payload["gems"]))
        if "name_change_count" in payload:
            self._data["name_change_count"] = max(0, int(payload["name_change_count"]))
        if "avatar_id" in payload:
            self._data["avatar_id"] = str(payload["avatar_id"])
        self.save()

    def rename_offline_via_db(self, raw_name: str) -> dict[str, Any]:
        """Run exact server-authoritative SQLite transaction locally when offline."""
        from server.db import ProfileDB

        db = ProfileDB(get_user_file("profiles.sqlite3"))
        try:
            pid = self.player_id
            db.ensure_player(pid, default_name=self.player_name, initial_gems=self.gems, avatar_id=self.avatar_id)
            db.set_gems(pid, self.gems)
            # Keep local name_change_count authoritative in DB if higher
            row = db.get_player(pid)
            if row and row["name_change_count"] < self.name_change_count:
                with db._lock:
                    db._conn.execute(
                        "UPDATE players SET name_change_count = ? WHERE player_id = ?",
                        (self.name_change_count, pid),
                    )
            res = db.rename_player_atomic(pid, raw_name)
            if res.get("ok"):
                self.sync_from_server_profile(res)
            return res
        finally:
            db.close()

    def unlocked_skins(self) -> list[str]:
        skins = self._data.get("unlocked_skins", ["dino"])
        if "dino" not in skins:
            skins.insert(0, "dino")
        return list(skins)

    def grant_skin(self, skin_id: str, save: bool = True) -> bool:
        skins = self.unlocked_skins()
        if skin_id in skins:
            return False
        skins.append(skin_id)
        self._data["unlocked_skins"] = skins
        if save:
            self.save()
        return True

    def unlock_skin(self, skin_id: str, cost: int) -> bool:
        skins = self.unlocked_skins()
        if skin_id in skins:
            return True
        if self.coins < cost:
            return False
        self._data["coins"] = self.coins - cost
        skins.append(skin_id)
        self._data["unlocked_skins"] = skins
        self.save()
        return True

    def unlock_skin_with_gems(self, skin_id: str, cost_gems: int) -> bool:
        skins = self.unlocked_skins()
        if skin_id in skins:
            return True
        if cost_gems <= 0 or self.gems < cost_gems:
            return False
        self._data["gems"] = self.gems - cost_gems
        skins.append(skin_id)
        self._data["unlocked_skins"] = skins
        self.save()
        return True

    # ==================== WORKSHOP PERMANENT UPGRADES ====================

    def get_upgrade_level(self, upgrade_id: str) -> int:
        return int(self._data.get("upgrades", {}).get(upgrade_id, 0))

    def upgrade_stat(self, upgrade_id: str) -> tuple[bool, int]:
        """Nâng 1 cấp chỉ số vĩnh viễn bằng Xu. Trả về (success, new_level)."""
        from config.upgrades import UPGRADE_BY_ID, get_upgrade_cost

        spec = UPGRADE_BY_ID.get(upgrade_id)
        if spec is None:
            return False, 0
        upgrades = self._data.setdefault("upgrades", {})
        cur = int(upgrades.get(upgrade_id, 0))
        cost = get_upgrade_cost(upgrade_id, cur)
        if cost is None:
            return False, cur
        if self.coins < cost:
            return False, cur
        self._data["coins"] = self.coins - cost
        upgrades[upgrade_id] = cur + 1
        self.save()
        return True, cur + 1

    def buy_upgrade(self, upgrade_id: str) -> tuple[bool, int]:
        return self.upgrade_stat(upgrade_id)

    # ==================== STORY CAMPAIGN PROGRESSION ====================

    def is_stage_unlocked(self, stage_id: str, ignore_dev: bool = False) -> bool:
        if not ignore_dev and get_settings().dev_unlock_all:
            return True
        camp = self._data.get("campaign", {})
        unlocked = camp.get("unlocked_stages", ["1-1"])
        return stage_id == "1-1" or stage_id in unlocked

    def get_stage_stars(self, stage_id: str) -> int:
        camp = self._data.get("campaign", {})
        return int(camp.get("stars", {}).get(stage_id, 0))

    def total_campaign_stars(self) -> int:
        camp = self._data.get("campaign", {})
        return sum(int(v) for v in camp.get("stars", {}).values())

    def is_story_cleared(self) -> bool:
        camp = self._data.get("campaign", {})
        return bool(camp.get("story_cleared", False))

    def defeated_bosses(self) -> list[str]:
        camp = self._data.get("campaign", {})
        return list(camp.get("bosses_defeated", []))

    def get_stage_star_coins(self, stage_id: str) -> list[bool]:
        raw = self._data.get("campaign", {}).get("star_coins", {}).get(stage_id, [False, False, False])
        out = [bool(x) for x in list(raw)[:3]]
        while len(out) < 3:
            out.append(False)
        return out

    def record_story_stage_clear(
        self,
        stage_id: str,
        stars: int,
        coins_earned: int,
        gems_earned: int,
        boss_id: str | None = None,
        is_mini_boss: bool = False,
        unlock_skin_id: str | None = None,
        obstacles_dodged: int = 0,
        skills_used: int = 0,
        near_misses: int = 0,
        fevers: int = 0,
        map_id: str | None = None,
        star_coins: list[bool] | None = None,
    ) -> tuple[bool, list[dict[str, Any]], bool]:
        """
        Lưu kết quả qua màn Cốt Truyện (60 màn), mở khóa màn kế tiếp, cộng Xu/Kim Cương, mở Cosmic Rex (6-10).
        Trả về: (is_first_clear, newly_unlocked_achievements, skin_just_unlocked).
        """
        from config.campaign import CAMPAIGN_SCHEMA_VERSION, FINAL_STAGE_ID, get_next_stage_id

        camp = self._data.setdefault(
            "campaign",
            {
                "version": CAMPAIGN_SCHEMA_VERSION,
                "unlocked_stages": ["1-1"],
                "stars": {},
                "bosses_defeated": [],
                "mini_bosses_defeated": 0,
                "story_cleared": False,
            },
        )
        camp["version"] = CAMPAIGN_SCHEMA_VERSION
        stars_map = camp.setdefault("stars", {})
        prev_stars = int(stars_map.get(stage_id, 0))
        is_first_clear = prev_stars == 0
        stars_map[stage_id] = max(prev_stars, max(1, min(3, int(stars))))

        if star_coins is not None:
            sc_map = camp.setdefault("star_coins", {})
            prev_sc = self.get_stage_star_coins(stage_id)
            merged_sc = [
                bool(prev_sc[i] or (i < len(star_coins) and star_coins[i]))
                for i in range(3)
            ]
            sc_map[stage_id] = merged_sc

        unlocked = camp.setdefault("unlocked_stages", ["1-1"])
        if stage_id not in unlocked:
            unlocked.append(stage_id)
        nxt = get_next_stage_id(stage_id)
        if nxt is not None and nxt not in unlocked:
            unlocked.append(nxt)

        if boss_id:
            if is_mini_boss:
                camp["mini_bosses_defeated"] = int(camp.get("mini_bosses_defeated", 0)) + 1
            else:
                bosses = camp.setdefault("bosses_defeated", [])
                if boss_id not in bosses:
                    bosses.append(boss_id)

        if stage_id == FINAL_STAGE_ID:
            camp["story_cleared"] = True

        skin_just_unlocked = False
        if unlock_skin_id:
            skin_just_unlocked = self.grant_skin(unlock_skin_id, save=False)

        self._data["coins"] = self.coins + max(0, int(coins_earned))
        self._data["gems"] = self.gems + max(0, int(gems_earned))
        self._data["total_games"] = int(self._data.get("total_games", 0)) + 1
        self._data["total_obstacles"] = int(self._data.get("total_obstacles", 0)) + max(0, int(obstacles_dodged))
        self._data["total_skills_used"] = int(self._data.get("total_skills_used", 0)) + max(0, int(skills_used))
        self._data["total_near_misses"] = int(self._data.get("total_near_misses", 0)) + max(0, int(near_misses))
        self._data["total_fevers"] = int(self._data.get("total_fevers", 0)) + max(0, int(fevers))
        if map_id:
            played = set(self._data.get("maps_played", []))
            played.add(map_id)
            self._data["maps_played"] = sorted(played)

        self.save()

        from src.gameplay.daily_quests import update_daily_quest_progress
        update_daily_quest_progress(
            coins=coins_earned,
            obstacles=obstacles_dodged,
            skills=skills_used,
            near_miss=near_misses,
            fever=fevers,
            story_clear=1,
        )

        newly = self._evaluate_achievements(score=self.get_best_human_score())
        return is_first_clear, newly, skin_just_unlocked

    # ==================== MONETIZATION / PURCHASES ====================

    def has_removed_ads(self) -> bool:
        return bool(self._data.get("purchases", {}).get("remove_ads", False))

    def is_pack_purchased(self, pack_id: str) -> bool:
        return pack_id in self._data.get("purchases", {}).get("packs_bought", [])

    def record_pack_purchase(
        self,
        pack_id: str,
        reward_coins: int = 0,
        reward_gems: int = 0,
        unlock_skin_id: str | None = None,
        removes_ads: bool = False,
    ) -> None:
        purch = self._data.setdefault("purchases", {"remove_ads": False, "packs_bought": []})
        bought = purch.setdefault("packs_bought", [])
        if pack_id not in bought:
            bought.append(pack_id)
        if removes_ads:
            purch["remove_ads"] = True
        if reward_coins > 0:
            self._data["coins"] = self.coins + int(reward_coins)
        if reward_gems > 0:
            self._data["gems"] = self.gems + int(reward_gems)
        if unlock_skin_id:
            self.grant_skin(unlock_skin_id, save=False)
        self.save()

    def _evaluate_achievements(self, score: int) -> list[dict[str, Any]]:
        from src.gameplay.achievements import check_achievements

        camp = self._data.get("campaign", {})
        return check_achievements(
            score=max(score, self.get_best_human_score()),
            obstacles=int(self._data.get("total_obstacles", 0)),
            games=int(self._data.get("total_games", 0)),
            data=int(self._data.get("training_samples", 0)),
            time_attack=int(self._data.get("best_time_attack_obstacles", 0)),
            streak=int(self._data.get("best_win_streak", 0)),
            maps_count=len(self._data.get("maps_played", [])),
            chests=int(self._data.get("chests_opened", 0)),
            skins=len(self.unlocked_skins()),
            cyber_score=int(self._data.get("cyber_best", 0)),
            double_jumps=int(self._data.get("total_double_jumps", 0)),
            campaign_stages=len(camp.get("stars", {})),
            campaign_stars=self.total_campaign_stars(),
            bosses_defeated=len(camp.get("bosses_defeated", [])),
            mini_bosses_defeated=int(camp.get("mini_bosses_defeated", 0)),
            story_cleared=1 if camp.get("story_cleared", False) else 0,
            skills_used=int(self._data.get("total_skills_used", 0)),
            near_misses=int(self._data.get("total_near_misses", 0)),
            fevers=int(self._data.get("total_fevers", 0)),
        )

    def record_game_result(
        self,
        mode: str,
        score: int,
        obstacles_dodged: int = 0,
        coins_earned: int = 0,
        won_pve: bool | None = None,
        training_samples_added: int = 0,
        maps_visited: list[str] | None = None,
        chests_opened: int = 0,
        double_jumps_used: int = 0,
        cyber_score: int = 0,
        skills_used: int = 0,
        near_misses: int = 0,
        fevers: int = 0,
    ) -> tuple[bool, list[dict[str, Any]]]:
        is_new_hs = self.update_highscore(mode, score)
        self._data["total_games"] = int(self._data.get("total_games", 0)) + 1
        self._data["total_obstacles"] = int(self._data.get("total_obstacles", 0)) + max(0, int(obstacles_dodged))
        if coins_earned > 0:
            self._data["coins"] = self.coins + int(coins_earned)
        if maps_visited:
            played = set(self._data.get("maps_played", []))
            played.update(maps_visited)
            self._data["maps_played"] = sorted(played)
        if chests_opened > 0:
            self._data["chests_opened"] = int(self._data.get("chests_opened", 0)) + int(chests_opened)
        if double_jumps_used > 0:
            self._data["total_double_jumps"] = int(self._data.get("total_double_jumps", 0)) + int(double_jumps_used)
        if cyber_score > int(self._data.get("cyber_best", 0)):
            self._data["cyber_best"] = int(cyber_score)
        if skills_used > 0:
            self._data["total_skills_used"] = int(self._data.get("total_skills_used", 0)) + int(skills_used)
        if near_misses > 0:
            self._data["total_near_misses"] = int(self._data.get("total_near_misses", 0)) + int(near_misses)
        if fevers > 0:
            self._data["total_fevers"] = int(self._data.get("total_fevers", 0)) + int(fevers)
        if mode == "time_attack":
            prev_ta = int(self._data.get("best_time_attack_obstacles", 0))
            if obstacles_dodged > prev_ta:
                self._data["best_time_attack_obstacles"] = int(obstacles_dodged)
        if won_pve is True:
            cur = int(self._data.get("current_win_streak", 0)) + 1
            self._data["current_win_streak"] = cur
            if cur > int(self._data.get("best_win_streak", 0)):
                self._data["best_win_streak"] = cur
        elif won_pve is False:
            self._data["current_win_streak"] = 0
        if training_samples_added > 0:
            self._data["training_samples"] = int(self._data.get("training_samples", 0)) + int(training_samples_added)
        self.save()

        from src.gameplay.daily_quests import update_daily_quest_progress
        update_daily_quest_progress(
            coins=coins_earned,
            obstacles=obstacles_dodged,
            skills=skills_used,
            near_miss=near_misses,
            fever=fevers,
        )

        newly = self._evaluate_achievements(score=score)
        return is_new_hs, newly

    # ==================== BỘ SƯU TẬP HÓA THẠCH CỔ ĐẠI (18 MẪU / 6 BIOME) ====================

    def get_collected_fossils(self) -> list[str]:
        raw = self._data.get("fossils_collected", [])
        return list(raw) if isinstance(raw, list) else []

    def collect_fossil(self, fossil_id: str) -> bool:
        """Lưu 1 Hóa Thạch Cổ Đại mới (vd 'valley_1'..'void_core_3'). Trả về True nếu là mẫu MỚI!"""
        fid = str(fossil_id or "").strip()
        if not fid:
            return False
        cur = self.get_collected_fossils()
        if fid in cur:
            return False
        cur.append(fid)
        cur.sort()
        self._data["fossils_collected"] = cur
        self.save()
        return True

    def get_fossil_bonuses(self) -> dict[str, float]:
        """Tính các thưởng vĩnh viễn khi hoàn thành đủ bộ 3 Hóa Thạch của từng Biome!"""
        got = set(self.get_collected_fossils())
        bonuses = {
            "score_mult": 1.0,
            "coin_mult": 1.0,
            "boss_dmg_mult": 1.0,
            "fever_dur_bonus": 0.0,
            "skill_charge_mult": 1.0,
            "start_swords": 0.0,
        }
        if {"valley_1", "valley_2", "valley_3"}.issubset(got):
            bonuses["score_mult"] += 0.05
        if {"desert_1", "desert_2", "desert_3"}.issubset(got):
            bonuses["coin_mult"] += 0.05
        if {"volcano_1", "volcano_2", "volcano_3"}.issubset(got):
            bonuses["boss_dmg_mult"] += 0.08
        if {"glacier_1", "glacier_2", "glacier_3"}.issubset(got):
            bonuses["fever_dur_bonus"] += 0.5
        if {"cyber_1", "cyber_2", "cyber_3"}.issubset(got):
            bonuses["skill_charge_mult"] += 0.06
        if {"void_core_1", "void_core_2", "void_core_3"}.issubset(got):
            bonuses["start_swords"] += 1.0
        return bonuses


_settings_store: GameSettingsStore | None = None
_profile_store: PlayerProfileStore | None = None


def get_settings() -> GameSettingsStore:
    global _settings_store
    if _settings_store is None:
        _settings_store = GameSettingsStore()
    return _settings_store


def get_profile() -> PlayerProfileStore:
    global _profile_store
    if _profile_store is None:
        _profile_store = PlayerProfileStore()
    return _profile_store


def reset_stores() -> None:
    global _settings_store, _profile_store
    _settings_store = None
    _profile_store = None
