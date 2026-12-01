"""
Compress Audio Tool - Chuyển đổi nhạc nền WAV nặng (34.4 MB) sang OGG Vorbis (~3 MB)
để đóng gói nhẹ cho PC (.exe), Web (Pygbag) và Google Play Store.
Hỗ trợ tự động dùng `ffmpeg` hoặc thư viện Python `soundfile`.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

MUSIC_DIR = Path(__file__).resolve().parent.parent / "assets" / "audio" / "music"
MUSIC_TRACKS = ["music_menu", "music_gameplay"]


def convert_wav_to_ogg(wav_path: Path, ogg_path: Path, quality: str = "4") -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(wav_path),
            "-c:a",
            "libvorbis",
            "-q:a",
            quality,
            str(ogg_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and ogg_path.exists():
            return True

    try:
        import soundfile as sf
        data, sr = sf.read(str(wav_path))
        sf.write(str(ogg_path), data, sr, format="OGG", subtype="VORBIS")
        return ogg_path.exists()
    except ImportError:
        pass

    return False


def main() -> None:
    converted = 0
    for name in MUSIC_TRACKS:
        wav = MUSIC_DIR / f"{name}.wav"
        ogg = MUSIC_DIR / f"{name}.ogg"
        if not wav.exists():
            continue
        if convert_wav_to_ogg(wav, ogg):
            old_mb = wav.stat().st_size / (1024 * 1024)
            new_mb = ogg.stat().st_size / (1024 * 1024)
            print(f"[OK] {name}: {old_mb:.2f} MB (WAV) -> {new_mb:.2f} MB (OGG)")
            converted += 1
        else:
            print(f"[INFO] Install `ffmpeg` or `pip install soundfile` to convert {wav.name} -> {ogg.name}")
    if converted:
        print("Done! src/core/resources.py automatically prioritizes .ogg over .wav.")


if __name__ == "__main__":
    main()
