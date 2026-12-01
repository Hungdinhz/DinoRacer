"""
Generate Sounds - Tạo toàn bộ hiệu ứng âm thanh (SFX) và nhạc nền chiptune nhẹ bản quyền sạch (royalty-free).
Đã sửa lỗi lặp vòng ghi 2 lần, chuẩn hóa pha sweep và kẹp biên độ [-1.0, 1.0].
"""
from __future__ import annotations

import math
import os
import random
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 22050


def write_wav(filename: Path, samples: list[float], sample_rate: int = SAMPLE_RATE) -> None:
    """Ghi danh sách mẫu float [-1.0, 1.0] sang file WAV 16-bit mono an toàn."""
    filename.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(filename), "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        packed = bytearray()
        for sample in samples:
            clamped = max(-1.0, min(1.0, float(sample)))
            packed.extend(struct.pack("<h", int(clamped * 32767)))
        wav_file.writeframes(bytes(packed))


def generate_sweep(duration: float, start_freq: float, end_freq: float, volume: float = 0.45, wave_type: str = "sine") -> list[float]:
    n = int(SAMPLE_RATE * duration)
    samples = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        progress = i / max(1, n - 1)
        freq = start_freq + (end_freq - start_freq) * progress
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = max(0.0, 1.0 - progress)
        if wave_type == "square":
            val = 1.0 if math.sin(phase) >= 0 else -1.0
        else:
            val = math.sin(phase)
        samples.append(val * volume * env)
    return samples


def generate_jump_sound() -> list[float]:
    return generate_sweep(0.15, 220, 640, volume=0.45, wave_type="sine")


def generate_duck_sound() -> list[float]:
    return generate_sweep(0.09, 260, 120, volume=0.35, wave_type="sine")


def generate_score_sound() -> list[float]:
    n = int(SAMPLE_RATE * 0.14)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 587.33 if t < 0.07 else 880.0
        env = max(0.0, 1.0 - i / n)
        out.append(math.sin(2.0 * math.pi * freq * t) * 0.4 * env)
    return out


def generate_hit_sound() -> list[float]:
    rng = random.Random(101)
    n = int(SAMPLE_RATE * 0.16)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = max(0.0, 1.0 - i / n)
        noise = rng.uniform(-1.0, 1.0) * 0.5
        bass = math.sin(2.0 * math.pi * 95 * t) * 0.5
        out.append((noise + bass) * 0.55 * env)
    return out


def generate_gameover_sound() -> list[float]:
    notes = [392.0, 349.23, 311.13, 261.63]
    out = []
    note_n = int(SAMPLE_RATE * 0.18)
    for freq in notes:
        for i in range(note_n):
            t = i / SAMPLE_RATE
            env = max(0.0, 1.0 - i / note_n)
            out.append(math.sin(2.0 * math.pi * freq * t) * 0.45 * env)
    return out


def generate_victory_sound() -> list[float]:
    notes = [523.25, 659.25, 783.99, 1046.5]
    out = []
    for idx, freq in enumerate(notes):
        dur = 0.12 if idx < 3 else 0.35
        note_n = int(SAMPLE_RATE * dur)
        for i in range(note_n):
            t = i / SAMPLE_RATE
            env = max(0.0, 1.0 - (i / note_n) * 0.85)
            val = 0.7 * math.sin(2.0 * math.pi * freq * t) + 0.3 * math.sin(4.0 * math.pi * freq * t)
            out.append(val * 0.45 * env)
    return out


def generate_bird_sound() -> list[float]:
    out = []
    for _ in range(2):
        out.extend(generate_sweep(0.08, 720, 1180, volume=0.25))
        out.extend([0.0] * int(SAMPLE_RATE * 0.03))
    return out


def generate_combo_sound() -> list[float]:
    return generate_sweep(0.16, 480, 980, volume=0.4)


def generate_achievement_sound() -> list[float]:
    notes = [523.25, 659.25, 783.99, 1046.5]
    out = []
    note_n = int(SAMPLE_RATE * 0.11)
    for freq in notes:
        for i in range(note_n):
            t = i / SAMPLE_RATE
            env = max(0.0, 1.0 - i / note_n)
            out.append(math.sin(2.0 * math.pi * freq * t) * 0.42 * env)
    return out


def generate_menu_hover_sound() -> list[float]:
    return generate_sweep(0.045, 520, 620, volume=0.22)


def generate_menu_click_sound() -> list[float]:
    return generate_sweep(0.065, 660, 880, volume=0.35)


def generate_pause_sound() -> list[float]:
    return generate_sweep(0.10, 460, 300, volume=0.32)


def generate_magnet_sound() -> list[float]:
    out = []
    out.extend(generate_sweep(0.10, 360, 740, volume=0.38, wave_type="sine"))
    out.extend(generate_sweep(0.12, 520, 960, volume=0.35, wave_type="sine"))
    return out


def generate_slowmo_sound() -> list[float]:
    return generate_sweep(0.28, 720, 180, volume=0.42, wave_type="sine")


def generate_double_jump_sound() -> list[float]:
    out = []
    out.extend(generate_sweep(0.08, 420, 880, volume=0.38, wave_type="sine"))
    out.extend(generate_sweep(0.09, 640, 1120, volume=0.34, wave_type="sine"))
    return out


def generate_chest_open_sound() -> list[float]:
    notes = [523.25, 659.25, 783.99, 1046.5, 1318.5]
    out = []
    note_n = int(SAMPLE_RATE * 0.08)
    for freq in notes:
        for i in range(note_n):
            t = i / SAMPLE_RATE
            env = max(0.0, 1.0 - (i / note_n) * 0.85)
            val = 0.7 * math.sin(2.0 * math.pi * freq * t) + 0.3 * math.sin(4.0 * math.pi * freq * t)
            out.append(val * 0.44 * env)
    return out


def main() -> None:
    sounds_dir = Path(__file__).resolve().parent.parent / "assets" / "audio" / "sfx"
    sounds_dir.mkdir(parents=True, exist_ok=True)

    sfx_map = {
        "jump.wav": generate_jump_sound,
        "duck.wav": generate_duck_sound,
        "score.wav": generate_score_sound,
        "hit.wav": generate_hit_sound,
        "gameover.wav": generate_gameover_sound,
        "victory.wav": generate_victory_sound,
        "bird.wav": generate_bird_sound,
        "combo.wav": generate_combo_sound,
        "achievement.wav": generate_achievement_sound,
        "menu_hover.wav": generate_menu_hover_sound,
        "menu_click.wav": generate_menu_click_sound,
        "pause.wav": generate_pause_sound,
        "magnet_pickup.wav": generate_magnet_sound,
        "slowmo_start.wav": generate_slowmo_sound,
        "double_jump.wav": generate_double_jump_sound,
        "chest_open.wav": generate_chest_open_sound,
    }
    for fname, fn in sfx_map.items():
        path = sounds_dir / fname
        write_wav(path, fn())
        print(f"[OK] Generated {fname} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
