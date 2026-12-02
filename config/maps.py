"""
Maps Registry - Kiến trúc Data-Driven định nghĩa 5 Bản đồ (Biomes) chuẩn hóa.
Mọi tài nguyên bản đồ đều nằm đồng nhất tại: assets/images/maps/<map_id>/
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MapConfig:
    id: str
    name_key: str
    desc_key: str
    env_trait_key: str
    accent_color: tuple[int, int, int]
    bg_far_path: str | None               # None -> dùng maps/valley/bg_{bg_index}.png
    bg_mid_path: str | None               # Lớp parallax trung cảnh (tùy chọn)
    tile_path: str                        # Đường dẫn tương đối trong assets/images/
    ground_line_color: tuple[int, int, int]
    fallback_ground_color: tuple[int, int, int]
    haze_color: tuple[int, int, int]
    haze_alpha_top: int
    haze_alpha_bottom: int
    obstacle_rim_color: tuple[int, int, int]
    aerial_rim_color: tuple[int, int, int]
    dust_color: tuple[int, int, int]
    weather_type: str                     # "none" | "sand" | "embers" | "snow" | "neon_rain"
    weather_color: tuple[int, int, int]
    ground_sprites: tuple[str, ...]
    aerial_frames: tuple[str, ...]
    special_kind: str                     # "none" | "tumbleweed" | "wisp" | "crystal" | "laser_gate" | "void_rift"
    special_sprite: str | None = None
    hazard_kinds: tuple[str, ...] = ()    # Cơ chế địa hình/bẫy tương tác độc quyền của từng Map
    speed_mult: float = 1.0
    gravity_mult: float = 1.0
    coyote_bonus_sec: float = 0.0
    fast_fall_mult: float = 1.0


MAP_CATALOG: dict[str, MapConfig] = {
    "valley": MapConfig(
        id="valley",
        name_key="map_valley",
        desc_key="map_valley_desc",
        env_trait_key="map_valley_trait",
        accent_color=(95, 210, 125),
        bg_far_path=None,
        bg_mid_path=None,
        tile_path="maps/valley/tile.png",
        ground_line_color=(150, 185, 115),
        fallback_ground_color=(95, 85, 75),
        haze_color=(225, 232, 245),
        haze_alpha_top=32,
        haze_alpha_bottom=110,
        obstacle_rim_color=(255, 228, 155),
        aerial_rim_color=(255, 215, 95),
        dust_color=(215, 200, 175),
        weather_type="none",
        weather_color=(255, 255, 255),
        ground_sprites=(
            "maps/valley/ground/willow_1.png",
            "maps/valley/ground/willow_2.png",
            "maps/valley/ground/willow_3.png",
            "maps/valley/ground/tree_1.png",
            "maps/valley/ground/tree_2.png",
            "maps/valley/ground/tree_3.png",
            "maps/valley/ground/stone_1.png",
            "maps/valley/ground/stone_2.png",
            "maps/valley/ground/stone_3.png",
            "maps/valley/ground/stone_4.png",
            "maps/valley/ground/stone_5.png",
        ),
        aerial_frames=tuple(f"maps/valley/aerial/{i}.png" for i in range(1, 8)),
        special_kind="none",
        special_sprite=None,
        hazard_kinds=("bounce_pad",),
        speed_mult=1.0,
        gravity_mult=1.0,
        coyote_bonus_sec=0.0,
        fast_fall_mult=1.0,
    ),
    "desert": MapConfig(
        id="desert",
        name_key="map_desert",
        desc_key="map_desert_desc",
        env_trait_key="map_desert_trait",
        accent_color=(245, 180, 70),
        bg_far_path="maps/desert/bg_far.png",
        bg_mid_path="maps/desert/bg_mid.png",
        tile_path="maps/desert/tile.png",
        ground_line_color=(255, 218, 130),
        fallback_ground_color=(194, 142, 74),
        haze_color=(255, 220, 165),
        haze_alpha_top=18,
        haze_alpha_bottom=82,
        obstacle_rim_color=(255, 244, 185),
        aerial_rim_color=(255, 230, 120),
        dust_color=(242, 204, 138),
        weather_type="sand",
        weather_color=(252, 218, 152),
        ground_sprites=(
            "maps/desert/ground_1.png",
            "maps/desert/ground_2.png",
            "maps/desert/ground_3.png",
        ),
        aerial_frames=tuple(f"maps/desert/aerial_{i}.png" for i in range(1, 7)),
        special_kind="tumbleweed",
        special_sprite="maps/desert/special.png",
        hazard_kinds=("quicksand", "wind_gust"),
        speed_mult=1.04,
        gravity_mult=1.0,
        coyote_bonus_sec=0.0,
        fast_fall_mult=1.0,
    ),
    "volcano": MapConfig(
        id="volcano",
        name_key="map_volcano",
        desc_key="map_volcano_desc",
        env_trait_key="map_volcano_trait",
        accent_color=(255, 95, 50),
        bg_far_path="maps/volcano/bg_far.png",
        bg_mid_path="maps/volcano/bg_mid.png",
        tile_path="maps/volcano/tile.png",
        ground_line_color=(255, 135, 55),
        fallback_ground_color=(56, 36, 40),
        haze_color=(255, 155, 95),
        haze_alpha_top=24,
        haze_alpha_bottom=94,
        obstacle_rim_color=(255, 195, 100),
        aerial_rim_color=(255, 225, 120),
        dust_color=(255, 155, 85),
        weather_type="embers",
        weather_color=(255, 175, 65),
        ground_sprites=(
            "maps/volcano/ground_1.png",
            "maps/volcano/ground_2.png",
            "maps/volcano/ground_3.png",
        ),
        aerial_frames=tuple(f"maps/volcano/aerial_{i}.png" for i in range(1, 7)),
        special_kind="wisp",
        special_sprite="maps/volcano/special.png",
        hazard_kinds=("falling_meteor", "lava_platform"),
        speed_mult=1.06,
        gravity_mult=0.96,
        coyote_bonus_sec=0.0,
        fast_fall_mult=1.0,
    ),
    "glacier": MapConfig(
        id="glacier",
        name_key="map_glacier",
        desc_key="map_glacier_desc",
        env_trait_key="map_glacier_trait",
        accent_color=(105, 220, 255),
        bg_far_path="maps/glacier/bg_far.png",
        bg_mid_path="maps/glacier/bg_mid.png",
        tile_path="maps/glacier/tile.png",
        ground_line_color=(185, 240, 255),
        fallback_ground_color=(125, 175, 210),
        haze_color=(195, 232, 255),
        haze_alpha_top=20,
        haze_alpha_bottom=88,
        obstacle_rim_color=(220, 250, 255),
        aerial_rim_color=(180, 245, 255),
        dust_color=(220, 245, 255),
        weather_type="snow",
        weather_color=(240, 248, 255),
        ground_sprites=(
            "maps/glacier/ground_1.png",
            "maps/glacier/ground_2.png",
            "maps/glacier/ground_3.png",
        ),
        aerial_frames=tuple(f"maps/glacier/aerial_{i}.png" for i in range(1, 7)),
        special_kind="crystal",
        special_sprite="maps/glacier/special.png",
        hazard_kinds=("falling_icicle", "ice_boost"),
        speed_mult=1.03,
        gravity_mult=1.0,
        coyote_bonus_sec=0.04,
        fast_fall_mult=1.0,
    ),
    "cyber": MapConfig(
        id="cyber",
        name_key="map_cyber",
        desc_key="map_cyber_desc",
        env_trait_key="map_cyber_trait",
        accent_color=(190, 95, 255),
        bg_far_path="maps/cyber/bg_far.png",
        bg_mid_path="maps/cyber/bg_mid.png",
        tile_path="maps/cyber/tile.png",
        ground_line_color=(90, 245, 255),
        fallback_ground_color=(28, 24, 58),
        haze_color=(150, 115, 255),
        haze_alpha_top=24,
        haze_alpha_bottom=92,
        obstacle_rim_color=(120, 255, 255),
        aerial_rim_color=(255, 120, 245),
        dust_color=(105, 235, 255),
        weather_type="neon_rain",
        weather_color=(95, 235, 255),
        ground_sprites=(
            "maps/cyber/ground_1.png",
            "maps/cyber/ground_2.png",
            "maps/cyber/ground_3.png",
        ),
        aerial_frames=tuple(f"maps/cyber/aerial_{i}.png" for i in range(1, 7)),
        special_kind="laser_gate",
        special_sprite="maps/cyber/special.png",
        hazard_kinds=("low_gravity_zone", "timed_laser", "cyber_rail"),
        speed_mult=1.03,
        gravity_mult=0.95,
        coyote_bonus_sec=0.02,
        fast_fall_mult=1.08,
    ),
    "void_core": MapConfig(
        id="void_core",
        name_key="map_void_core",
        desc_key="map_void_core_desc",
        env_trait_key="map_void_core_trait",
        accent_color=(255, 195, 75),
        bg_far_path="maps/void_core/bg_far.png",
        bg_mid_path="maps/void_core/bg_mid.png",
        tile_path="maps/void_core/tile.png",
        ground_line_color=(255, 195, 75),
        fallback_ground_color=(24, 14, 42),
        haze_color=(165, 95, 255),
        haze_alpha_top=22,
        haze_alpha_bottom=86,
        obstacle_rim_color=(255, 210, 90),
        aerial_rim_color=(220, 115, 255),
        dust_color=(215, 130, 255),
        weather_type="void_sparks",
        weather_color=(255, 215, 110),
        ground_sprites=(
            "maps/void_core/ground_1.png",
            "maps/void_core/ground_2.png",
            "maps/void_core/ground_3.png",
        ),
        aerial_frames=tuple(f"maps/void_core/aerial_{i}.png" for i in range(1, 7)),
        special_kind="void_rift",
        special_sprite="maps/void_core/special.png",
        hazard_kinds=("void_portal", "falling_meteor", "timed_laser"),
        speed_mult=1.07,
        gravity_mult=0.94,
        coyote_bonus_sec=0.03,
        fast_fall_mult=1.06,
    ),
}

MAP_ORDER: tuple[str, ...] = ("valley", "desert", "volcano", "glacier", "cyber", "void_core")
VALID_MAP_SELECTIONS: tuple[str, ...] = (*MAP_ORDER, "cycle")


def get_map_config(map_id: str | None) -> MapConfig:
    """Lấy cấu hình bản đồ theo ID, mặc định fallback về 'valley'."""
    if map_id and map_id in MAP_CATALOG:
        return MAP_CATALOG[map_id]
    return MAP_CATALOG["valley"]


def get_next_cycle_map(current_id: str) -> str:
    """Chuyển sang bản đồ kế tiếp trong chế độ Endless Auto-Cycle."""
    try:
        idx = MAP_ORDER.index(current_id)
    except ValueError:
        return MAP_ORDER[0]
    return MAP_ORDER[(idx + 1) % len(MAP_ORDER)]
