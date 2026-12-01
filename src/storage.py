"""
Storage - Hệ thống lưu trữ Offline-First an toàn (Atomic JSON + Checksum).
Lưu cài đặt, hồ sơ người chơi, điểm cao, xu, skin và thành tựu trong thư mục User Data của HĐH.
Không phụ thuộc PostgreSQL hay ghi vào thư mục cài đặt game.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any

from src.paths import get_user_file

_INTEGRITY_KEY = b"DinoRacerUltimate-v1.0-LocalSave-Salt"

DEFAULT_SETTINGS: dict[str, Any] = {
    "music_enabled": True,
    "sound_enabled": True,
    "music_volume": 0.4,
    "sfx_volume": 0.8,
    "difficulty": "normal",
    "ai_difficulty": "medium",
    "skin_dino": "dino",
    "selected_map": "valley",  # 'valley' | 'desert' | 'volcano' | 'glacier' | 'cyber' | 'cycle'
    "language": "vi",
    "fullscreen": False,
    "touch_controls": "auto",  # 'auto' | 'on' | 'off'
    "lane_sync": "same",       # 'same' (công bằng) | 'different' (ngẫu nhiên)
    "tutorial_seen": False,
}

DEFAULT_PROFILE: dict[str, Any] = {
    "highscores": {
        "classic": 0,
        "endless": 0,
        "time_attack": 0,
        "pve": 0,
        "ai": 0,
    },
    "coins": 0,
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
            # Tampered or corrupted checksum -> fall back safely
            return json.loads(json.dumps(default))
        if isinstance(raw, dict):
            return _deep_merge(default, raw)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        pass
    return json.loads(json.dumps(default))


def _deep_merge(defaults: dict[str, Any], loaded: dict[str, Any]) -> dict[str, Any]:
    merged = json.loads(json.dumps(defaults))
    for k, v in loaded.items():
        if k in merged and isinstance(merged[k], dict) and isinstance(v, dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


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
        from src.i18n import set_language
        set_language(self._data.get("language", "vi"))

    def save(self) -> None:
        try:
            _atomic_write_json(self.path, self._data, signed=False)
        except OSError:
            pass

    # Properties giữ tương thích với code cũ + mở rộng mới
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
        from config.settings import get_valid_skin_ids
        val = self._data.get("skin_dino", "dino")
        return val if val in get_valid_skin_ids() else "dino"

    @skin_dino.setter
    def skin_dino(self, val: str) -> None:
        from config.settings import get_valid_skin_ids
        if val in get_valid_skin_ids():
            self._data["skin_dino"] = val

    @property
    def selected_map(self) -> str:
        from src.maps import VALID_MAP_SELECTIONS
        val = self._data.get("selected_map", "valley")
        return val if val in VALID_MAP_SELECTIONS else "valley"

    @selected_map.setter
    def selected_map(self, val: str) -> None:
        from src.maps import VALID_MAP_SELECTIONS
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
            from src.i18n import set_language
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
    def lane_sync(self) -> str:
        val = self._data.get("lane_sync", "same")
        return val if val in ("same", "different") else "same"

    @lane_sync.setter
    def lane_sync(self, val: str) -> None:
        if val in ("same", "different"):
            self._data["lane_sync"] = val

    @property
    def tutorial_seen(self) -> bool:
        return bool(self._data.get("tutorial_seen", False))

    @tutorial_seen.setter
    def tutorial_seen(self, val: bool) -> None:
        self._data["tutorial_seen"] = bool(val)

    # Alias tương thích với code cũ
    def load_settings(self) -> None:
        self.load()

    def save_settings(self) -> None:
        self.save()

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

    def unlocked_skins(self) -> list[str]:
        skins = self._data.get("unlocked_skins", ["dino"])
        if "dino" not in skins:
            skins.insert(0, "dino")
        return list(skins)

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
    ) -> tuple[bool, list[dict[str, Any]]]:
        """
        Ghi nhận kết quả một ván chơi, cập nhật kỷ lục, xu, thống kê và mở khóa thành tựu.
        Trả về: (is_new_highscore, newly_unlocked_achievements)
        """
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

        from src.achievements import check_achievements
        newly = check_achievements(
            score=max(score, self.get_best_human_score()),
            obstacles=self._data["total_obstacles"],
            games=self._data["total_games"],
            data=self._data["training_samples"],
            time_attack=self._data["best_time_attack_obstacles"],
            streak=self._data["best_win_streak"],
            maps_count=len(self._data.get("maps_played", [])),
            chests=int(self._data.get("chests_opened", 0)),
            skins=len(self.unlocked_skins()),
            cyber_score=int(self._data.get("cyber_best", 0)),
            double_jumps=int(self._data.get("total_double_jumps", 0)),
        )
        return is_new_hs, newly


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
    """Reset singleton cache (dùng cho unit test khi đổi DINORACER_DATA_DIR)."""
    global _settings_store, _profile_store
    _settings_store = None
    _profile_store = None
