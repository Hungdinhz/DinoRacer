"""
Paths - Quản lý đường dẫn tài nguyên read-only và dữ liệu người dùng writable.
Hỗ trợ chạy source, đóng gói PyInstaller (sys._MEIPASS) và Web (Pygbag/Emscripten).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "DinoRacer"


def is_web() -> bool:
    """True khi đang chạy trong trình duyệt WebAssembly (Pygbag / Emscripten)."""
    return sys.platform in ("emscripten", "wasi")


def is_frozen() -> bool:
    """True khi đang chạy từ file đóng gói PyInstaller / Nuitka."""
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def get_project_root() -> Path:
    """Thư mục gốc dự án (hoặc thư mục giải nén tạm của PyInstaller)."""
    if hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    # src/core/paths.py -> parent^3 là thư mục gốc DinoRacer/
    return Path(__file__).resolve().parent.parent.parent


def get_resource_path(*parts: str) -> Path:
    """Lấy đường dẫn tuyệt đối tới file tài nguyên read-only (assets/, config/, ...)."""
    return get_project_root().joinpath(*parts)


def get_user_data_dir() -> Path:
    """
    Thư mục ghi dữ liệu người dùng chuẩn theo từng HĐH.
    Cho phép override bằng DINORACER_DATA_DIR (dùng cho test).
    """
    override = os.environ.get("DINORACER_DATA_DIR")
    if override:
        data_dir = Path(override)
    elif is_web():
        data_dir = Path("/tmp") / "dinoracer_data"
    elif sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
        data_dir = Path(base) / APP_NAME if base else Path.home() / f".{APP_NAME.lower()}"
    elif sys.platform == "darwin":
        data_dir = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        data_dir = Path(xdg) / APP_NAME if xdg else Path.home() / ".local" / "share" / APP_NAME

    try:
        data_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        fallback = Path.cwd() / ".dinoracer_data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback
    return data_dir


def get_user_file(*parts: str) -> Path:
    """Lấy đường dẫn tới một file trong thư mục dữ liệu người dùng."""
    path = get_user_data_dir().joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
