"""
Shared Name Validator (Client & Server).
Rules:
- Trim leading/trailing whitespace & collapse repeated internal spaces.
- Length: 3..16 characters.
- Allowed characters: Unicode letters (full Vietnamese diacritics), digits, space, underscore (_).
- Blocks basic extensible profanity list (checked both accented & ASCII-folded).
"""
from __future__ import annotations

import re
import unicodedata

NAME_MIN_LEN = 3
NAME_MAX_LEN = 16

# Extensible basic profanity filter (Vietnamese + English)
BANNED_WORDS: frozenset[str] = frozenset({
    "admin",
    "fuck",
    "shit",
    "bitch",
    "asshole",
    "nigger",
    "dick",
    "cunt",
    "whore",
    "địt",
    "dit",
    "đụ",
    "địt mẹ",
    "đm",
    "dm",
    "vcl",
    "vl",
    "cc",
    "lồn",
    "lon",
    "cặc",
    "cac",
    "buồi",
    "buoi",
    "chó đẻ",
    "cho de",
    "ngu ngốc",
})

_MULTI_SPACE_RE = re.compile(r"\s+")


def _fold_ascii(text: str) -> str:
    """Fold Vietnamese diacritics into ASCII lowercase for profanity matching."""
    replaced = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", replaced)
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return stripped.lower()


def _contains_banned_word(name: str) -> bool:
    low = name.lower()
    folded = _fold_ascii(name)
    tokens_low = set(re.split(r"[\s_]+", low))
    tokens_fold = set(re.split(r"[\s_]+", folded))
    for bad in BANNED_WORDS:
        bad_fold = _fold_ascii(bad)
        if " " in bad:
            if bad in low or bad_fold in folded:
                return True
        else:
            if bad in tokens_low or bad_fold in tokens_fold:
                return True
    return False


def normalize_name(raw: str) -> str:
    if not isinstance(raw, str):
        return ""
    return _MULTI_SPACE_RE.sub(" ", raw.strip())


def normalize_and_validate_name(raw: str) -> tuple[bool, str, str]:
    """Return (is_valid, normalized_name, error_code).

    error_code values: "" | "empty" | "too_short" | "too_long" | "invalid_chars" | "banned_word"
    """
    cleaned = normalize_name(raw)
    if not cleaned:
        return False, "", "empty"
    if len(cleaned) < NAME_MIN_LEN:
        return False, cleaned, "too_short"
    if len(cleaned) > NAME_MAX_LEN:
        return False, cleaned, "too_long"

    for ch in cleaned:
        if ch in (" ", "_"):
            continue
        if ch.isalpha() or ch.isdigit():
            continue
        return False, cleaned, "invalid_chars"

    if _contains_banned_word(cleaned):
        return False, cleaned, "banned_word"

    return True, cleaned, ""


def format_name_error_vi(error_code: str) -> str:
    mapping = {
        "empty": "Tên không được để trống.",
        "too_short": f"Tên phải có ít nhất {NAME_MIN_LEN} ký tự.",
        "too_long": f"Tên tối đa {NAME_MAX_LEN} ký tự.",
        "invalid_chars": "Chỉ cho phép chữ (có dấu), số, khoảng trắng và dấu '_'.",
        "banned_word": "Tên chứa từ ngữ không phù hợp.",
        "duplicate_name": "Tên này đã có người sử dụng!",
        "insufficient_gems": "Không đủ GEM để đổi tên!",
        "rate_limited": "Bạn thao tác quá nhanh. Vui lòng thử lại sau 1 phút.",
        "not_found": "Không tìm thấy hồ sơ người chơi.",
    }
    return mapping.get(error_code, f"Lỗi đổi tên ({error_code}).")
