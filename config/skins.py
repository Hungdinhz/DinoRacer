"""
Skins Registry - Danh mục 8 Skin nhân vật với độ hiếm, màu vệt chạy (trail) và chỉ số thụ động nhẹ.
Mọi sprite của nhân vật nằm đồng nhất tại: assets/images/characters/<skin_id>/{idle,move,jump,bow,slash_sword}.png
"""
from __future__ import annotations

RARITY_COLORS: dict[str, tuple[int, int, int]] = {
    "common": (160, 180, 210),
    "rare": (85, 195, 255),
    "epic": (195, 110, 255),
    "legendary": (255, 205, 60),
}

SKIN_CATALOG: list[dict] = [
    {
        "id": "dino",
        "name_key": "skin_dino",
        "perk_key": "perk_dino",
        "rarity": "common",
        "cost": 0,
        "accent": (90, 210, 120),
        "trail_colors": [(220, 195, 125), (175, 220, 130)],
        "passive": {},
    },
    {
        "id": "dino2",
        "name_key": "skin_dino2",
        "perk_key": "perk_dino2",
        "rarity": "rare",
        "cost": 50,
        "accent": (255, 110, 60),
        "trail_colors": [(255, 120, 45), (255, 205, 70)],
        "passive": {"speed_bonus_sec": 2.0},
    },
    {
        "id": "dino3",
        "name_key": "skin_dino3",
        "perk_key": "perk_dino3",
        "rarity": "rare",
        "cost": 100,
        "accent": (80, 200, 255),
        "trail_colors": [(120, 225, 255), (210, 245, 255)],
        "passive": {"shield_bonus_sec": 3.0},
    },
    {
        "id": "ninja_cat",
        "name_key": "skin_ninja_cat",
        "perk_key": "perk_ninja_cat",
        "rarity": "rare",
        "cost": 120,
        "accent": (235, 70, 95),
        "trail_colors": [(255, 145, 185), (235, 65, 85), (225, 225, 235)],
        "passive": {"fast_fall_mult": 1.15, "coyote_bonus_sec": 0.02},
    },
    {
        "id": "cyber_bot",
        "name_key": "skin_cyber_bot",
        "perk_key": "perk_cyber_bot",
        "rarity": "epic",
        "cost": 150,
        "accent": (65, 240, 255),
        "trail_colors": [(65, 240, 255), (120, 160, 255)],
        "passive": {"magnet_radius_bonus": 55.0, "slowmo_bonus_sec": 1.5},
    },
    {
        "id": "astro_capy",
        "name_key": "skin_astro_capy",
        "perk_key": "perk_astro_capy",
        "rarity": "epic",
        "cost": 200,
        "accent": (255, 195, 95),
        "trail_colors": [(255, 225, 120), (195, 145, 255), (255, 255, 255)],
        "passive": {"jump_float_mult": 0.94, "x2_bonus_sec": 2.0},
    },
    {
        "id": "ghost_knight",
        "name_key": "skin_ghost_knight",
        "perk_key": "perk_ghost_knight",
        "rarity": "epic",
        "cost": 250,
        "accent": (180, 115, 255),
        "trail_colors": [(175, 110, 255), (110, 235, 225)],
        "passive": {"invuln_bonus_sec": 0.4, "start_swords": 1},
    },
    {
        "id": "slime_king",
        "name_key": "skin_slime_king",
        "perk_key": "perk_slime_king",
        "rarity": "legendary",
        "cost": 350,
        "accent": (75, 245, 175),
        "trail_colors": [(75, 245, 175), (255, 220, 75), (115, 215, 255)],
        "passive": {"bonus_coin_chance": 0.20, "double_jump_bonus_sec": 2.5},
    },
]


def get_skin_meta(skin_id: str) -> dict:
    """Lấy metadata (chỉ số thụ động & màu trail) của skin theo ID."""
    for entry in SKIN_CATALOG:
        if entry["id"] == skin_id:
            return entry
    return SKIN_CATALOG[0]


def get_valid_skin_ids() -> tuple[str, ...]:
    """Danh sách toàn bộ skin ID hợp lệ trong catalog."""
    return tuple(entry["id"] for entry in SKIN_CATALOG)
