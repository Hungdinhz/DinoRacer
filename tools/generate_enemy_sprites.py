"""
Pixel-Art Sprite Generator for DinoRacer Ultimate v3.0:
Generates crisp 2x nearest-neighbor pixel-art spritesheets (1px dark outline, multi-tone shading) for:
- 6 Biomes x 8 Enemy Archetypes (walker, shell, shell_idle, spiky, shooter, charger, hopper, shield_guard)
- 4 New Biome Hazards (lava_geyser, saw_blade, crusher_pillar, wind_tunnel)
- 12 Workshop Upgrade Icons (32x32 pixel art)
- 1 Ancient Fossil Relic item (fossil.png)
Run: python tools/generate_enemy_sprites.py
"""
from __future__ import annotations

import math
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "assets" / "images"

INK = (20, 14, 28, 255)
WHITE = (255, 255, 255, 255)
GOLD = (255, 215, 65, 255)
GOLD_HI = (255, 246, 175, 255)
GOLD_DK = (182, 118, 24, 255)

BIOME_PALETTES: dict[str, dict[str, tuple[int, int, int, int]]] = {
    "valley": {
        "body": (176, 98, 56, 255),
        "body_hi": (218, 138, 86, 255),
        "body_dk": (118, 58, 32, 255),
        "accent": (72, 198, 92, 255),
        "accent_hi": (146, 240, 138, 255),
        "accent_dk": (38, 126, 56, 255),
        "eye": (255, 242, 130, 255),
        "metal": (165, 178, 195, 255),
        "crest": (92, 214, 108, 255),
    },
    "desert": {
        "body": (214, 150, 62, 255),
        "body_hi": (248, 198, 108, 255),
        "body_dk": (146, 92, 34, 255),
        "accent": (224, 92, 52, 255),
        "accent_hi": (255, 162, 92, 255),
        "accent_dk": (148, 48, 28, 255),
        "eye": (98, 245, 225, 255),
        "metal": (235, 196, 86, 255),
        "crest": (255, 214, 78, 255),
    },
    "volcano": {
        "body": (122, 46, 54, 255),
        "body_hi": (178, 72, 68, 255),
        "body_dk": (68, 24, 34, 255),
        "accent": (255, 106, 36, 255),
        "accent_hi": (255, 206, 84, 255),
        "accent_dk": (178, 44, 22, 255),
        "eye": (255, 232, 72, 255),
        "metal": (112, 96, 110, 255),
        "crest": (255, 148, 42, 255),
    },
    "glacier": {
        "body": (88, 168, 220, 255),
        "body_hi": (164, 226, 252, 255),
        "body_dk": (48, 104, 158, 255),
        "accent": (196, 244, 255, 255),
        "accent_hi": (242, 252, 255, 255),
        "accent_dk": (98, 178, 218, 255),
        "eye": (255, 118, 146, 255),
        "metal": (184, 228, 248, 255),
        "crest": (132, 234, 255, 255),
    },
    "cyber": {
        "body": (74, 58, 142, 255),
        "body_hi": (126, 98, 208, 255),
        "body_dk": (38, 28, 86, 255),
        "accent": (64, 238, 255, 255),
        "accent_hi": (185, 252, 255, 255),
        "accent_dk": (34, 142, 186, 255),
        "eye": (255, 72, 185, 255),
        "metal": (138, 162, 214, 255),
        "crest": (255, 78, 205, 255),
    },
    "void_core": {
        "body": (92, 46, 138, 255),
        "body_hi": (154, 86, 218, 255),
        "body_dk": (48, 20, 82, 255),
        "accent": (255, 198, 62, 255),
        "accent_hi": (255, 238, 148, 255),
        "accent_dk": (176, 116, 24, 255),
        "eye": (255, 224, 72, 255),
        "metal": (186, 148, 228, 255),
        "crest": (255, 192, 68, 255),
    },
}


def px_rect(s: pygame.Surface, col, x: int, y: int, w: int, h: int) -> None:
    if w > 0 and h > 0:
        pygame.draw.rect(s, col, (x, y, w, h))


def add_pixel_outline(surf: pygame.Surface, outline_col=INK) -> pygame.Surface:
    w, h = surf.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        for x in range(w):
            if surf.get_at((x, y)).a > 120:
                continue
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and surf.get_at((nx, ny)).a > 120:
                    out.set_at((x, y), outline_col)
                    break
    out.blit(surf, (0, 0))
    return out


def save_strip(frames: list[pygame.Surface], out_path: Path, scale: int = 2) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fw, fh = frames[0].get_size()
    strip = pygame.Surface((fw * scale * len(frames), fh * scale), pygame.SRCALPHA)
    for i, fr in enumerate(frames):
        outlined = add_pixel_outline(fr)
        up = pygame.transform.scale(outlined, (fw * scale, fh * scale))
        strip.blit(up, (i * fw * scale, 0))
    pygame.image.save(strip, str(out_path))


def _draw_walker(pal: dict, frame: int) -> pygame.Surface:
    s = pygame.Surface((22, 20), pygame.SRCALPHA)
    bob = -1 if frame == 1 else 0
    # Legs (facing left by default!)
    l1 = 1 if frame == 0 else -1
    px_rect(s, pal["body_dk"], 5 + l1, 16, 4, 3)
    px_rect(s, pal["body_dk"], 13 - l1, 16, 4, 3)
    # Main domed creature body
    px_rect(s, pal["body"], 4, 6 + bob, 14, 10)
    px_rect(s, pal["body"], 6, 4 + bob, 10, 12)
    px_rect(s, pal["body_hi"], 6, 5 + bob, 10, 3)
    px_rect(s, pal["body_dk"], 5, 14 + bob, 12, 2)
    # Biome crest / spots on cap
    px_rect(s, pal["accent"], 7, 3 + bob, 8, 3)
    px_rect(s, pal["accent_hi"], 9, 2 + bob, 4, 2)
    px_rect(s, pal["crest"], 14, 7 + bob, 3, 2)
    # Angry eyes facing left
    px_rect(s, WHITE, 5, 9 + bob, 3, 4)
    px_rect(s, WHITE, 10, 9 + bob, 3, 4)
    px_rect(s, INK, 5, 10 + bob, 2, 2)
    px_rect(s, INK, 10, 10 + bob, 2, 2)
    # Brow
    px_rect(s, INK, 4, 8 + bob, 4, 1)
    px_rect(s, INK, 10, 8 + bob, 4, 1)
    # Tiny fangs
    px_rect(s, WHITE, 6, 14 + bob, 1, 1)
    px_rect(s, WHITE, 10, 14 + bob, 1, 1)
    return s


def _draw_shell(pal: dict, frame: int) -> pygame.Surface:
    s = pygame.Surface((22, 23), pygame.SRCALPHA)
    bob = -1 if frame == 1 else 0
    step = 1 if frame == 0 else -1
    # Feet
    px_rect(s, GOLD_DK, 5 + step, 19, 4, 3)
    px_rect(s, GOLD_DK, 13 - step, 19, 4, 3)
    # Armored shell on back (right side, facing left)
    px_rect(s, pal["accent_dk"], 8, 9 + bob, 12, 10)
    px_rect(s, pal["accent"], 9, 7 + bob, 10, 10)
    px_rect(s, pal["accent_hi"], 11, 8 + bob, 6, 3)
    # Hex shell ridge
    px_rect(s, WHITE, 9, 16 + bob, 10, 2)
    px_rect(s, pal["accent_dk"], 13, 10 + bob, 2, 5)
    # Head on left
    px_rect(s, GOLD, 2, 5 + bob, 7, 9)
    px_rect(s, GOLD_HI, 3, 5 + bob, 5, 2)
    px_rect(s, GOLD_DK, 4, 13 + bob, 5, 4)
    # Eye & beak
    px_rect(s, WHITE, 3, 7 + bob, 3, 3)
    px_rect(s, INK, 3, 8 + bob, 2, 2)
    px_rect(s, pal["crest"], 6, 3 + bob, 3, 2)
    return s


def _draw_shell_idle(pal: dict, frame: int) -> pygame.Surface:
    s = pygame.Surface((22, 17), pygame.SRCALPHA)
    px_rect(s, pal["accent_dk"], 3, 5, 16, 10)
    px_rect(s, pal["accent"], 5, 3, 12, 11)
    px_rect(s, pal["accent_hi"], 7, 4, 8, 3)
    px_rect(s, WHITE, 4, 13, 14, 2)
    # Spin stripe shifts between frame 0 and 1
    sx = 7 if frame == 0 else 12
    px_rect(s, pal["accent_dk"], sx, 5, 3, 7)
    px_rect(s, GOLD_HI, 10 if frame == 0 else 6, 7, 2, 3)
    return s


def _draw_spiky(pal: dict, frame: int) -> pygame.Surface:
    s = pygame.Surface((22, 20), pygame.SRCALPHA)
    step = 1 if frame == 0 else -1
    # Legs
    px_rect(s, pal["body_dk"], 4 + step, 16, 4, 3)
    px_rect(s, pal["body_dk"], 14 - step, 16, 4, 3)
    # Sharp bright warning spikes on top!
    for sx in (5, 10, 15):
        px_rect(s, WHITE, sx, 2, 2, 5)
        px_rect(s, (255, 68, 86, 255), sx, 3, 2, 3)
        px_rect(s, WHITE, sx - 1, 6, 4, 2)
    # Heavy armored shell body
    px_rect(s, (168, 36, 62, 255), 3, 8, 16, 8)
    px_rect(s, pal["accent"], 5, 9, 12, 3)
    px_rect(s, pal["body_dk"], 4, 14, 14, 2)
    # Glowing fierce eye left
    px_rect(s, pal["eye"], 4, 11, 3, 3)
    px_rect(s, INK, 4, 12, 2, 1)
    return s


def _draw_shooter(pal: dict, frame: int) -> pygame.Surface:
    s = pygame.Surface((22, 24), pygame.SRCALPHA)
    recoil = 1 if frame == 1 else 0
    # Totem pedestal
    px_rect(s, pal["body_dk"], 4, 18, 14, 5)
    px_rect(s, pal["body"], 6, 12, 10, 7)
    px_rect(s, pal["accent"], 8, 14, 6, 3)
    # Turret head
    px_rect(s, pal["metal"], 6 + recoil, 4, 12, 9)
    px_rect(s, pal["body_hi"], 8 + recoil, 5, 8, 3)
    # Cannon barrel pointing LEFT
    px_rect(s, pal["body_dk"], 1 + recoil, 6, 6, 5)
    px_rect(s, pal["eye"] if frame == 1 else pal["accent_hi"], 1 + recoil, 7, 2, 3)
    # Sensor eye
    px_rect(s, pal["eye"], 10 + recoil, 7, 3, 3)
    px_rect(s, INK, 10 + recoil, 8, 2, 1)
    return s


def _draw_charger(pal: dict, frame: int) -> pygame.Surface:
    """Horned Triceratops-style ram beast facing left."""
    s = pygame.Surface((26, 20), pygame.SRCALPHA)
    bob = -1 if frame == 1 else 0
    step = 2 if frame == 0 else -1
    # Heavy hooves
    px_rect(s, pal["body_dk"], 6 + step, 16, 4, 3)
    px_rect(s, pal["body_dk"], 16 - step, 16, 4, 3)
    # Muscular body
    px_rect(s, pal["body"], 7, 7 + bob, 16, 9)
    px_rect(s, pal["body_hi"], 9, 6 + bob, 12, 4)
    px_rect(s, pal["accent"], 13, 8 + bob, 6, 4)
    # Armored frill
    px_rect(s, pal["crest"], 8, 3 + bob, 4, 9)
    px_rect(s, pal["accent_hi"], 9, 4 + bob, 2, 6)
    # Head & forward charging horns!
    px_rect(s, pal["body"], 3, 8 + bob, 6, 7)
    px_rect(s, WHITE, 1, 6 + bob, 4, 2)
    px_rect(s, GOLD, 1, 10 + bob, 3, 2)
    # Fierce eye
    px_rect(s, pal["eye"], 5, 9 + bob, 3, 2)
    px_rect(s, INK, 5, 9 + bob, 1, 2)
    return s


def _draw_hopper(pal: dict, frame: int) -> pygame.Surface:
    """Spring Slime-Frog: frame 0 crouched coil, frame 1 stretched leap."""
    s = pygame.Surface((22, 22), pygame.SRCALPHA)
    if frame == 0:
        # Coiled crouch
        px_rect(s, pal["accent_dk"], 3, 15, 16, 5)
        px_rect(s, pal["accent"], 4, 10, 14, 8)
        px_rect(s, pal["accent_hi"], 6, 11, 10, 3)
        px_rect(s, WHITE, 5, 11, 4, 4)
        px_rect(s, WHITE, 11, 11, 4, 4)
        px_rect(s, INK, 6, 12, 2, 2)
        px_rect(s, INK, 12, 12, 2, 2)
        px_rect(s, pal["crest"], 8, 8, 6, 2)
    else:
        # Stretched jump
        px_rect(s, pal["accent_dk"], 5, 16, 4, 5)
        px_rect(s, pal["accent_dk"], 13, 16, 4, 5)
        px_rect(s, pal["accent"], 5, 5, 12, 12)
        px_rect(s, pal["accent_hi"], 7, 6, 8, 4)
        px_rect(s, WHITE, 6, 7, 3, 4)
        px_rect(s, WHITE, 11, 7, 3, 4)
        px_rect(s, INK, 6, 8, 2, 2)
        px_rect(s, INK, 11, 8, 2, 2)
        px_rect(s, pal["crest"], 8, 3, 6, 2)
    return s


def _draw_shield_guard(pal: dict, frame: int) -> pygame.Surface:
    """Front-Shielded Dino Knight facing left (blocks frontal slashes!)."""
    s = pygame.Surface((24, 24), pygame.SRCALPHA)
    bob = -1 if frame == 1 else 0
    step = 1 if frame == 0 else -1
    # Boots
    px_rect(s, pal["body_dk"], 9 + step, 20, 4, 3)
    px_rect(s, pal["body_dk"], 15 - step, 20, 4, 3)
    # Armored torso & helm
    px_rect(s, pal["body"], 9, 8 + bob, 11, 12)
    px_rect(s, pal["body_hi"], 10, 6 + bob, 9, 5)
    px_rect(s, pal["crest"], 12, 2 + bob, 6, 4)
    # Visor eye
    px_rect(s, pal["eye"], 10, 9 + bob, 4, 2)
    # Prominent front kite shield on LEFT side!
    px_rect(s, pal["metal"], 2, 6 + bob, 7, 14)
    px_rect(s, WHITE, 3, 7 + bob, 2, 11)
    px_rect(s, pal["accent"], 4, 9 + bob, 4, 8)
    px_rect(s, GOLD, 5, 11 + bob, 2, 4)
    return s


def generate_enemies() -> int:
    count = 0
    builders = {
        "walker": _draw_walker,
        "shell": _draw_shell,
        "shell_idle": _draw_shell_idle,
        "spiky": _draw_spiky,
        "shooter": _draw_shooter,
        "charger": _draw_charger,
        "hopper": _draw_hopper,
        "shield_guard": _draw_shield_guard,
    }
    for biome, pal in BIOME_PALETTES.items():
        for kind, fn in builders.items():
            frames = [fn(pal, 0), fn(pal, 1)]
            out_path = IMG_DIR / "enemies" / biome / f"{kind}.png"
            save_strip(frames, out_path, scale=2)
            count += 1
    return count


def generate_hazards() -> int:
    # 1. Lava Geyser nozzle (24x24 -> 48x48)
    s = pygame.Surface((24, 24), pygame.SRCALPHA)
    px_rect(s, (72, 46, 56, 255), 3, 14, 18, 9)
    px_rect(s, (108, 68, 76, 255), 5, 11, 14, 5)
    px_rect(s, (255, 112, 38, 255), 7, 10, 10, 3)
    px_rect(s, (255, 224, 85, 255), 9, 9, 6, 2)
    save_strip([s], IMG_DIR / "hazards" / "lava_geyser.png", scale=2)

    # 2. Saw Blade (2 rotation frames, 24x24 -> 48x48 each)
    saw_frames = []
    for rot in (0, 1):
        sf = pygame.Surface((24, 24), pygame.SRCALPHA)
        cx, cy = 12, 12
        pygame.draw.circle(sf, (186, 198, 218, 255), (cx, cy), 8)
        pygame.draw.circle(sf, (118, 128, 148, 255), (cx, cy), 5)
        for k in range(8):
            ang = k * (math.pi / 4.0) + (math.pi / 8.0 if rot else 0.0)
            tx = int(round(cx + math.cos(ang) * 10))
            ty = int(round(cy + math.sin(ang) * 10))
            px_rect(sf, (238, 244, 255, 255), tx - 1, ty - 1, 3, 3)
        pygame.draw.circle(sf, (255, 68, 86, 255), (cx, cy), 3)
        pygame.draw.circle(sf, (255, 228, 110, 255), (cx, cy), 1)
        saw_frames.append(sf)
    save_strip(saw_frames, IMG_DIR / "hazards" / "saw_blade.png", scale=2)

    # 3. Crusher Pillar (24x32 -> 48x64)
    cr = pygame.Surface((24, 32), pygame.SRCALPHA)
    px_rect(cr, (96, 84, 108, 255), 2, 2, 20, 25)
    px_rect(cr, (142, 128, 158, 255), 4, 4, 16, 4)
    px_rect(cr, (62, 52, 74, 255), 4, 22, 16, 5)
    # Glowing carved totem eyes
    px_rect(cr, (255, 78, 82, 255), 6, 12, 4, 3)
    px_rect(cr, (255, 78, 82, 255), 14, 12, 4, 3)
    px_rect(cr, (255, 230, 120, 255), 7, 13, 2, 1)
    px_rect(cr, (255, 230, 120, 255), 15, 13, 2, 1)
    # Jagged teeth at bottom
    for tx in (3, 9, 15):
        px_rect(cr, (226, 232, 245, 255), tx, 27, 4, 3)
    save_strip([cr], IMG_DIR / "hazards" / "crusher_pillar.png", scale=2)

    # 4. Wind Tunnel vent (28x16 -> 56x32)
    wt = pygame.Surface((28, 16), pygame.SRCALPHA)
    px_rect(wt, (72, 92, 128, 255), 2, 6, 24, 9)
    px_rect(wt, (124, 228, 255, 255), 5, 4, 18, 4)
    px_rect(wt, (215, 250, 255, 255), 8, 2, 12, 3)
    for gx in (6, 12, 18):
        px_rect(wt, (32, 42, 68, 255), gx, 8, 3, 5)
    save_strip([wt], IMG_DIR / "hazards" / "wind_tunnel.png", scale=2)

    # 5. Ancient Fossil Relic item (20x20 -> 40x40)
    fos = pygame.Surface((20, 20), pygame.SRCALPHA)
    pygame.draw.circle(fos, (238, 152, 36, 255), (10, 10), 8)
    pygame.draw.circle(fos, (255, 212, 86, 255), (10, 10), 6)
    # Spiral ammonite / dino bone fossil pattern
    px_rect(fos, (126, 68, 18, 255), 7, 6, 6, 2)
    px_rect(fos, (126, 68, 18, 255), 11, 8, 2, 5)
    px_rect(fos, (126, 68, 18, 255), 7, 12, 5, 2)
    px_rect(fos, (126, 68, 18, 255), 7, 9, 2, 3)
    px_rect(fos, (255, 248, 210, 255), 6, 5, 2, 2)
    save_strip([fos], IMG_DIR / "items" / "fossil.png", scale=2)
    return 5


def generate_upgrade_icons() -> int:
    """Generate 12 crisp 32x32 pixel-art upgrade icons (drawn on 16x16 then scaled 2x)."""
    specs = {
        "boss_damage": ("skull", (255, 86, 98, 255), (255, 220, 95, 255)),
        "sword_mastery": ("sword", (255, 162, 65, 255), (235, 245, 255, 255)),
        "stomp_shockwave": ("boot", (255, 198, 68, 255), (255, 112, 62, 255)),
        "skill_charge": ("bolt", (85, 232, 255, 255), (255, 245, 130, 255)),
        "max_hp": ("heart", (248, 62, 92, 255), (255, 182, 195, 255)),
        "armor_iframes": ("shield", (92, 198, 255, 255), (220, 245, 255, 255)),
        "dash_agility": ("wing", (92, 245, 182, 255), (225, 255, 242, 255)),
        "buff_duration": ("hourglass", (188, 118, 255, 255), (255, 224, 96, 255)),
        "coin_magnet": ("magnet", (245, 76, 88, 255), (145, 225, 255, 255)),
        "coin_bonus": ("coins", (255, 210, 52, 255), (255, 248, 178, 255)),
        "fever_mastery": ("flame", (255, 92, 198, 255), (255, 225, 78, 255)),
        "relic_fortune": ("amber", (248, 168, 42, 255), (255, 242, 162, 255)),
    }
    for uid, (shape, c1, c2) in specs.items():
        s = pygame.Surface((16, 16), pygame.SRCALPHA)
        if shape == "skull":
            px_rect(s, c1, 4, 3, 8, 7)
            px_rect(s, c2, 5, 10, 6, 3)
            px_rect(s, INK, 5, 5, 2, 2)
            px_rect(s, INK, 9, 5, 2, 2)
            px_rect(s, c2, 2, 2, 2, 3)
            px_rect(s, c2, 12, 2, 2, 3)
        elif shape == "sword":
            for i in range(8):
                px_rect(s, c2, 4 + i, 10 - i, 2, 2)
            px_rect(s, c1, 3, 9, 5, 2)
            px_rect(s, c1, 2, 11, 3, 3)
        elif shape == "boot":
            px_rect(s, c1, 5, 3, 5, 7)
            px_rect(s, c1, 5, 8, 8, 4)
            px_rect(s, c2, 2, 12, 12, 2)
            px_rect(s, WHITE, 3, 11, 2, 1)
            px_rect(s, WHITE, 11, 11, 2, 1)
        elif shape == "bolt":
            px_rect(s, c1, 7, 2, 4, 4)
            px_rect(s, c2, 5, 6, 6, 3)
            px_rect(s, c1, 6, 9, 4, 5)
        elif shape == "heart":
            px_rect(s, c1, 3, 4, 4, 4)
            px_rect(s, c1, 9, 4, 4, 4)
            px_rect(s, c1, 4, 7, 8, 4)
            px_rect(s, c1, 6, 11, 4, 2)
            px_rect(s, c2, 4, 5, 2, 2)
        elif shape == "shield":
            px_rect(s, c1, 3, 3, 10, 7)
            px_rect(s, c1, 5, 10, 6, 3)
            px_rect(s, c2, 5, 5, 6, 4)
            px_rect(s, WHITE, 7, 4, 2, 7)
        elif shape == "wing":
            px_rect(s, c1, 2, 6, 11, 3)
            px_rect(s, c2, 4, 4, 9, 2)
            px_rect(s, c1, 5, 9, 7, 3)
            px_rect(s, WHITE, 2, 10, 3, 2)
        elif shape == "hourglass":
            px_rect(s, c2, 4, 2, 8, 2)
            px_rect(s, c2, 4, 12, 8, 2)
            px_rect(s, c1, 5, 4, 6, 3)
            px_rect(s, c2, 7, 7, 2, 2)
            px_rect(s, c1, 5, 9, 6, 3)
        elif shape == "magnet":
            px_rect(s, c1, 3, 3, 3, 8)
            px_rect(s, c1, 10, 3, 3, 8)
            px_rect(s, c1, 3, 10, 10, 3)
            px_rect(s, c2, 3, 3, 3, 3)
            px_rect(s, c2, 10, 3, 3, 3)
        elif shape == "coins":
            px_rect(s, c1, 3, 5, 7, 7)
            px_rect(s, c2, 4, 6, 5, 5)
            px_rect(s, c1, 7, 3, 6, 6)
            px_rect(s, c2, 8, 4, 4, 4)
        elif shape == "flame":
            px_rect(s, c1, 5, 5, 6, 8)
            px_rect(s, c1, 7, 2, 3, 4)
            px_rect(s, c2, 6, 7, 4, 5)
            px_rect(s, WHITE, 7, 9, 2, 3)
        elif shape == "amber":
            px_rect(s, c1, 4, 3, 8, 10)
            px_rect(s, c2, 6, 5, 4, 6)
            px_rect(s, WHITE, 5, 4, 2, 2)
        save_strip([s], IMG_DIR / "ui" / "upgrades" / f"{uid}.png", scale=2)
    return len(specs)


def main() -> None:
    pygame.init()
    e_cnt = generate_enemies()
    h_cnt = generate_hazards()
    u_cnt = generate_upgrade_icons()
    print(f"Generated pixel-art assets: {e_cnt} enemy sheets, {h_cnt} hazard/relic sprites, {u_cnt} upgrade icons.")


if __name__ == "__main__":
    main()
