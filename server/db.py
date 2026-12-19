"""
SQLite Transactional Profile Store (Server-Authoritative).
- Atomic `BEGIN IMMEDIATE` rename + gem deduction transaction.
- Case-insensitive unique name enforcement (`name_lower UNIQUE`).
- Tracks `name_change_count` so 1st change is free and subsequent cost NAME_CHANGE_GEM_COST (50).
- Sliding-window rate limiter: max 5 rename attempts per 60 seconds per key.
"""
from __future__ import annotations

from collections import deque
from pathlib import Path
import sqlite3
import threading
import time
from typing import Callable, Optional

import config.settings as gs
from config.skins import get_valid_skin_ids
from src.core.name_validator import format_name_error_vi, normalize_and_validate_name

RATE_LIMIT_MAX_ATTEMPTS = 5
RATE_LIMIT_WINDOW_SEC = 60.0


class ProfileDB:
    """Thread-safe SQLite store for player profiles, gems, avatar, and atomic rename."""

    def __init__(
        self,
        db_path: str | Path = "server_profiles.sqlite3",
        clock: Optional[Callable[[], float]] = None,
        rename_gem_cost: int = gs.NAME_CHANGE_GEM_COST,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._clock: Callable[[], float] = clock or time.time
        self.rename_gem_cost = int(rename_gem_cost)
        self._lock = threading.RLock()
        self._rate_hits: dict[str, deque[float]] = {}
        self._conn = sqlite3.connect(str(self.db_path), isolation_level=None, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS players (
                    player_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    name_lower TEXT UNIQUE NOT NULL,
                    avatar_id TEXT NOT NULL DEFAULT 'slime_king',
                    gems INTEGER NOT NULL DEFAULT 15,
                    name_change_count INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL
                )
                """
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _check_and_record_rate(self, key: str) -> bool:
        now = float(self._clock())
        q = self._rate_hits.setdefault(key, deque())
        while q and (now - q[0]) >= RATE_LIMIT_WINDOW_SEC:
            q.popleft()
        if len(q) >= RATE_LIMIT_MAX_ATTEMPTS:
            return False
        q.append(now)
        return True

    def _row_to_dict(self, row: sqlite3.Row) -> dict:
        cnt = int(row["name_change_count"])
        return {
            "player_id": str(row["player_id"]),
            "name": str(row["name"]),
            "avatar_id": str(row["avatar_id"]),
            "gems": int(row["gems"]),
            "name_change_count": cnt,
            "next_rename_cost": 0 if cnt == 0 else self.rename_gem_cost,
            "updated_at": float(row["updated_at"]),
        }

    def get_player(self, player_id: str) -> Optional[dict]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM players WHERE player_id = ?", (player_id,)).fetchone()
            return self._row_to_dict(row) if row is not None else None

    def ensure_player(
        self,
        player_id: str,
        default_name: Optional[str] = None,
        initial_gems: int = 15,
        avatar_id: str = "slime_king",
    ) -> dict:
        with self._lock:
            row = self._conn.execute("SELECT * FROM players WHERE player_id = ?", (player_id,)).fetchone()
            if row is not None:
                return self._row_to_dict(row)
            base_name = (default_name or f"Slime_{player_id[:5]}").strip() or "SlimePlayer"
            ok, norm, _ = normalize_and_validate_name(base_name)
            if not ok:
                norm = f"Slime_{player_id[:5]}"
            candidate = norm
            suffix = 1
            while (
                self._conn.execute("SELECT 1 FROM players WHERE name_lower = ?", (candidate.lower(),)).fetchone()
                is not None
            ):
                tail = str(suffix)
                candidate = norm[: max(3, 16 - len(tail))] + tail
                suffix += 1
            valid_skins = get_valid_skin_ids()
            safe_av = avatar_id if avatar_id in valid_skins else "slime_king"
            now = float(self._clock())
            self._conn.execute(
                """
                INSERT INTO players (player_id, name, name_lower, avatar_id, gems, name_change_count, updated_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (player_id, candidate, candidate.lower(), safe_av, max(0, int(initial_gems)), now),
            )
            row = self._conn.execute("SELECT * FROM players WHERE player_id = ?", (player_id,)).fetchone()
            return self._row_to_dict(row)

    def set_gems(self, player_id: str, gems: int) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE players SET gems = ?, updated_at = ? WHERE player_id = ?",
                (max(0, int(gems)), float(self._clock()), player_id),
            )

    def set_avatar(self, player_id: str, avatar_id: str) -> dict:
        valid_skins = get_valid_skin_ids()
        safe_av = avatar_id if avatar_id in valid_skins else "slime_king"
        with self._lock:
            self.ensure_player(player_id)
            self._conn.execute(
                "UPDATE players SET avatar_id = ?, updated_at = ? WHERE player_id = ?",
                (safe_av, float(self._clock()), player_id),
            )
            row = self._conn.execute("SELECT * FROM players WHERE player_id = ?", (player_id,)).fetchone()
            return {"ok": True, **self._row_to_dict(row)}

    def rename_player_atomic(
        self,
        player_id: str,
        raw_name: str,
        rate_key: Optional[str] = None,
    ) -> dict:
        """Execute rename + gem deduction inside ONE atomic SQLite BEGIN IMMEDIATE transaction."""
        rkey = rate_key or player_id
        with self._lock:
            if not self._check_and_record_rate(rkey):
                return {
                    "ok": False,
                    "error": "rate_limited",
                    "message": format_name_error_vi("rate_limited"),
                }

            valid, normalized, err_code = normalize_and_validate_name(raw_name)
            if not valid:
                return {
                    "ok": False,
                    "error": err_code,
                    "message": format_name_error_vi(err_code),
                }

            self._conn.execute("BEGIN IMMEDIATE")
            try:
                row = self._conn.execute(
                    "SELECT * FROM players WHERE player_id = ?",
                    (player_id,),
                ).fetchone()
                if row is None:
                    self._conn.execute("ROLLBACK")
                    return {
                        "ok": False,
                        "error": "not_found",
                        "message": format_name_error_vi("not_found"),
                    }

                dup = self._conn.execute(
                    "SELECT player_id FROM players WHERE name_lower = ? AND player_id != ?",
                    (normalized.lower(), player_id),
                ).fetchone()
                if dup is not None:
                    self._conn.execute("ROLLBACK")
                    return {
                        "ok": False,
                        "error": "duplicate_name",
                        "message": format_name_error_vi("duplicate_name"),
                    }

                cur_count = int(row["name_change_count"])
                cur_gems = int(row["gems"])
                cost = 0 if cur_count == 0 else self.rename_gem_cost

                if cur_gems < cost:
                    self._conn.execute("ROLLBACK")
                    return {
                        "ok": False,
                        "error": "insufficient_gems",
                        "cost": cost,
                        "gems": cur_gems,
                        "name_change_count": cur_count,
                        "message": f"Cần {cost} GEM (hiện có {cur_gems} GEM).",
                    }

                now = float(self._clock())
                new_count = cur_count + 1
                new_gems = cur_gems - cost
                self._conn.execute(
                    """
                    UPDATE players
                    SET name = ?, name_lower = ?, gems = ?, name_change_count = ?, updated_at = ?
                    WHERE player_id = ?
                    """,
                    (normalized, normalized.lower(), new_gems, new_count, now, player_id),
                )
                self._conn.execute("COMMIT")
                return {
                    "ok": True,
                    "error": "",
                    "message": "Đổi tên thành công!",
                    "player_id": player_id,
                    "name": normalized,
                    "gems": new_gems,
                    "cost": cost,
                    "name_change_count": new_count,
                    "next_rename_cost": self.rename_gem_cost,
                }
            except sqlite3.IntegrityError:
                self._conn.execute("ROLLBACK")
                return {
                    "ok": False,
                    "error": "duplicate_name",
                    "message": format_name_error_vi("duplicate_name"),
                }
            except Exception as exc:
                self._conn.execute("ROLLBACK")
                return {
                    "ok": False,
                    "error": "db_error",
                    "message": str(exc),
                }
