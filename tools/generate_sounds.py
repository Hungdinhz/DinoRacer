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


def generate_skill_activate_sound() -> list[float]:
    out = []
    out.extend(generate_sweep(0.12, 320, 960, volume=0.45, wave_type="square"))
    out.extend(generate_sweep(0.18, 640, 1280, volume=0.42, wave_type="sine"))
    return out


def generate_laser_beam_sound() -> list[float]:
    return generate_sweep(0.28, 1180, 260, volume=0.42, wave_type="square")


def generate_fever_start_sound() -> list[float]:
    notes = [523.25, 659.25, 783.99, 1046.5, 1318.5, 1567.98]
    out = []
    note_n = int(SAMPLE_RATE * 0.07)
    for freq in notes:
        for i in range(note_n):
            t = i / SAMPLE_RATE
            env = max(0.0, 1.0 - (i / note_n) * 0.75)
            out.append(math.sin(2.0 * math.pi * freq * t) * 0.46 * env)
    return out


def generate_near_miss_sound() -> list[float]:
    return generate_sweep(0.09, 820, 1360, volume=0.35, wave_type="sine")


def generate_boss_warning_sound() -> list[float]:
    out = []
    for _ in range(3):
        out.extend(generate_sweep(0.14, 440, 220, volume=0.46, wave_type="square"))
        out.extend([0.0] * int(SAMPLE_RATE * 0.06))
    return out


def generate_boss_hit_sound() -> list[float]:
    rng = random.Random(303)
    n = int(SAMPLE_RATE * 0.14)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = max(0.0, 1.0 - i / n)
        out.append((math.sin(2.0 * math.pi * 130 * t) * 0.65 + rng.uniform(-0.4, 0.4)) * 0.52 * env)
    return out


def generate_boss_defeat_sound() -> list[float]:
    out = []
    out.extend(generate_sweep(0.25, 420, 90, volume=0.48, wave_type="square"))
    out.extend(generate_victory_sound())
    return out


def generate_bounce_pad_sound() -> list[float]:
    return generate_sweep(0.20, 190, 880, volume=0.45, wave_type="sine")


def generate_stomp_sound() -> list[float]:
    out = []
    out.extend(generate_sweep(0.06, 260, 110, volume=0.50, wave_type="square"))
    out.extend(generate_sweep(0.08, 340, 760, volume=0.42, wave_type="sine"))
    return out


def generate_block_bump_sound() -> list[float]:
    return generate_sweep(0.085, 220, 130, volume=0.46, wave_type="square")


def generate_brick_break_sound() -> list[float]:
    rng = random.Random(707)
    n = int(SAMPLE_RATE * 0.16)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = max(0.0, 1.0 - i / n)
        crunch = rng.uniform(-1.0, 1.0) * 0.55
        thump = math.sin(2.0 * math.pi * (160 - 90 * (i / n)) * t) * 0.45
        out.append((crunch + thump) * 0.52 * env)
    return out


def generate_pipe_warp_sound() -> list[float]:
    out = []
    for _ in range(3):
        out.extend(generate_sweep(0.09, 520, 175, volume=0.42, wave_type="square"))
        out.extend([0.0] * int(SAMPLE_RATE * 0.03))
    return out


def generate_checkpoint_sound() -> list[float]:
    notes = [587.33, 739.99, 880.0, 1174.66]
    out = []
    note_n = int(SAMPLE_RATE * 0.09)
    for freq in notes:
        for i in range(note_n):
            t = i / SAMPLE_RATE
            env = max(0.0, 1.0 - (i / note_n) * 0.8)
            out.append(math.sin(2.0 * math.pi * freq * t) * 0.45 * env)
    return out


def generate_flagpole_sound() -> list[float]:
    out = []
    out.extend(generate_sweep(0.32, 340, 1080, volume=0.42, wave_type="sine"))
    out.extend(generate_victory_sound())
    return out


def generate_ground_pound_sound() -> list[float]:
    rng = random.Random(909)
    n = int(SAMPLE_RATE * 0.19)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = max(0.0, 1.0 - i / n)
        sub = math.sin(2.0 * math.pi * (120 - 65 * (i / n)) * t) * 0.7
        noise = rng.uniform(-0.5, 0.5) * 0.4
        out.append((sub + noise) * 0.58 * env)
    return out


def generate_wall_jump_sound() -> list[float]:
    return generate_sweep(0.11, 310, 820, volume=0.40, wave_type="sine")


def generate_boss_music() -> list[float]:
    """Nhạc nền Đánh Boss chiptune dồn dập (vòng lặp 4 giây mượt mà)."""
    bass_line = [110.0, 110.0, 130.81, 146.83, 110.0, 110.0, 164.81, 146.83] * 2
    lead_line = [440.0, 523.25, 587.33, 659.25, 587.33, 523.25, 493.88, 440.0] * 2
    out = []
    step_dur = 0.25
    step_n = int(SAMPLE_RATE * step_dur)
    for b_freq, l_freq in zip(bass_line, lead_line):
        for i in range(step_n):
            t = i / SAMPLE_RATE
            env = 0.85 - 0.35 * (i / step_n)
            bass = (1.0 if math.sin(2.0 * math.pi * b_freq * t) >= 0 else -1.0) * 0.18
            lead = math.sin(2.0 * math.pi * l_freq * t) * 0.16 * env
            pulse = (1.0 if (i < step_n // 5) else 0.0) * math.sin(2.0 * math.pi * 80.0 * t) * 0.20
            out.append(bass + lead + pulse)
    return out


def main() -> None:
    sounds_dir = Path(__file__).resolve().parent.parent / "assets" / "audio" / "sfx"
    music_dir = Path(__file__).resolve().parent.parent / "assets" / "audio" / "music"
    sounds_dir.mkdir(parents=True, exist_ok=True)
    music_dir.mkdir(parents=True, exist_ok=True)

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
        "skill_activate.wav": generate_skill_activate_sound,
        "laser_beam.wav": generate_laser_beam_sound,
        "fever_start.wav": generate_fever_start_sound,
        "near_miss.wav": generate_near_miss_sound,
        "boss_warning.wav": generate_boss_warning_sound,
        "boss_hit.wav": generate_boss_hit_sound,
        "boss_defeat.wav": generate_boss_defeat_sound,
        "bounce_pad.wav": generate_bounce_pad_sound,
        "stomp.wav": generate_stomp_sound,
        "block_bump.wav": generate_block_bump_sound,
        "brick_break.wav": generate_brick_break_sound,
        "pipe_warp.wav": generate_pipe_warp_sound,
        "checkpoint.wav": generate_checkpoint_sound,
        "flagpole.wav": generate_flagpole_sound,
        "ground_pound.wav": generate_ground_pound_sound,
        "wall_jump.wav": generate_wall_jump_sound,
    }
    for fname, fn in sfx_map.items():
        path = sounds_dir / fname
        write_wav(path, fn())
        print(f"[OK] Generated {fname} ({path.stat().st_size} bytes)")

    boss_music_path = music_dir / "music_boss.wav"
    write_wav(boss_music_path, generate_boss_music())
    print(f"[OK] Generated music_boss.wav ({boss_music_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
