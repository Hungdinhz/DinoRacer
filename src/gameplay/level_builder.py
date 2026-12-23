"""
Level Builder - Trình xây dựng 60 Màn Cốt Truyện Mario Platformer, 3 Phòng Bí Mật qua Ống Warp Pipe,
6 Đấu Trường Boss 2D Đa Tầng và Trình Sinh Vô Tận (Endless Platformer Stream).

Kiến trúc:
- Kho ~18 phân đoạn thủ công (ASCII Blueprint Chunks, cao 17 ô = 816px, mặt đất chuẩn ở hàng 14).
- Mọi khoảng hố & bậc nhảy đều được thiết kế khớp toán học với vật lý Dino (nhảy cao ~4.1 ô, nhảy xa ~5.8 ô).
- Sinh xác định (Deterministic) theo `StageConfig.seed`, đảm bảo 60 màn đều có bản sắc riêng theo Chương & Archetype,
  đầy đủ Checkpoint giữa màn, 3 Đồng Xu Ngôi Sao (Star Coins), Phòng Bí Mật qua Ống, và Cột Cờ Đích Mario!
"""
from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Optional

import config.settings as gs
from config.campaign import StageConfig
from src.entities.enemies import (
    ChargerEnemy,
    FlyerEnemy,
    HopperEnemy,
    PlatformerEnemy,
    ShellEnemy,
    ShieldGuardEnemy,
    ShooterEnemy,
    SpikyEnemy,
    WalkerEnemy,
)
from src.entities.hazards import (
    BiomeHazard,
    BouncePad,
    CrusherPillar,
    FallingHazard,
    IceBoostPad,
    LavaGeyser,
    LowGravityZone,
    QuicksandZone,
    SawBlade,
    TimedLaserGrid,
    VoidPortal,
    WindTunnelZone,
)
from src.entities.items import Coin, FossilRelicItem, Item, MysteryChestItem, create_powerup_by_kind
from src.entities.level_tiles import (
    CheckpointFlag,
    CrumblingPlatform,
    GoalFlagpole,
    MovingPlatform,
    StarCoin,
    TileMap,
    TileType,
    WarpPipe,
)

LEVEL_ROWS = 17
GROUND_ROW = 14
TS = gs.TILE_SIZE  # 48px


@dataclass
class PlatformerRoom:
    """Một không gian chơi hoàn chỉnh (Màn chính, Phòng Bí Mật qua Ống, hoặc Đấu Trường Boss)."""
    name: str
    map_id: str
    tilemap: TileMap
    spawn_pos: tuple[float, float]
    is_underground: bool = False
    is_boss_arena: bool = False
    enemies: list[PlatformerEnemy] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)
    hazards: list[BiomeHazard] = field(default_factory=list)
    moving_platforms: list[MovingPlatform] = field(default_factory=list)
    crumbling_platforms: list[CrumblingPlatform] = field(default_factory=list)
    warp_pipes: list[WarpPipe] = field(default_factory=list)
    checkpoints: list[CheckpointFlag] = field(default_factory=list)
    star_coins: list[StarCoin] = field(default_factory=list)
    goal_flagpole: Optional[GoalFlagpole] = None


@dataclass
class BuiltLevel:
    """Kết quả xây dựng đầy đủ 1 màn Platformer (gồm Phòng chính + Phòng Bí Mật nếu có)."""
    main_room: PlatformerRoom
    bonus_room: Optional[PlatformerRoom] = None
    auto_scroll_speed: float = 0.0


# ==================== KHO PHÂN ĐOẠN THỦ CÔNG (17 HÀNG × W CỘT) ====================
# Hàng 0..13: Không trung & tầng trên | Hàng 14..16: Mặt đất rắn chuẩn
# Ký hiệu:
#   . = trống    # = đất rắn   = = bệ 1 chiều   I = băng trơn   > = băng chuyền phải
#   H = thang    B = gạch vỡ   ? = gạch ? xu    ! = gạch ? powerup   $ = gạch ? 5 xu
#   ^ = gai      ~ = dung nham o = xu vàng      S = mốc StarCoin
#   w = Walker   k = Shell     f = Flyer        x = Spiky       t = Shooter
#   m = Bounce   q = Quicksand g = LowG         l = TimedLaser  v = VoidPortal
#   i = IceBoost c = Icicle/Meteor trần         C = Cầu sập     M = Bệ di chuyển ngang
#   V = Bệ di chuyển dọc       P = Ống Warp Pipe bí mật

def _pad_chunk(lines: list[str]) -> list[str]:
    """Đảm bảo mọi chunk đều đúng 17 hàng và cùng chiều rộng."""
    w = max(len(ln) for ln in lines)
    out = [ln.ljust(w, ".") for ln in lines]
    while len(out) < LEVEL_ROWS:
        out.insert(0, "." * w)
    return out[:LEVEL_ROWS]


CHUNK_LIBRARY: dict[str, list[str]] = {
    "start_safe": _pad_chunk([
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "..........o.o...",
        ".........B!B....",
        "................",
        ".....o.o........",
        "...........?....",
        "................",
        "................",
        "################",
        "################",
        "################",
    ]),
    "mario_1_1_classic": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "............S.........",
        "..........==!=........",
        "......................",
        "........o.o.o.o.......",
        "......B?B!B$B.........",
        "......................",
        ".................===..",
        ".....?......w.........",
        "......................",
        ".......w........k.....",
        "######################",
        "######################",
        "######################",
    ]),
    "shell_bowling_alley": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "...........o.o.o......",
        ".........===!===......",
        "......................",
        "....o.o...............",
        "....B?B..........B....",
        ".................B....",
        "....k....w..w..w.B....",
        "######################",
        "######################",
        "######################",
    ]),
    "crouch_coin_tunnel": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "..........S...........",
        ".......o.o.o.o........",
        "......===!====........",
        "......................",
        "......................",
        ".......BBBBBBBB.......",
        ".......########..===..",
        "..===..########.......",
        "....o..oooooooo..o.w..",
        "######################",
        "######################",
        "######################",
    ]),
    "ladder_ruin_tower": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "...........S..........",
        "........o.!o.o........",
        ".......========.......",
        ".......H......H.......",
        ".......H..o.o.H.......",
        ".....===..B?B.===.....",
        ".....H..........H.....",
        ".....H....w.....H..o..",
        ".....H..======..H..B..",
        ".....H..........H.....",
        "..w..H.....k....H..t..",
        "######################",
        "######################",
        "######################",
    ]),
    "wall_jump_canyon": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "..........S...........",
        ".........o.o..........",
        ".....====!=#..........",
        "...........#....o.o...",
        "........o..#...====...",
        ".......#...#..........",
        ".......#..o#..........",
        ".......#...#....B?B...",
        ".......#o..#..........",
        "...........#..........",
        "...w.......#....k.....",
        "######################",
        "######################",
        "######################",
    ]),
    "moving_bridge_chasm": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "..........S...........",
        "........o.o.o.........",
        "...........f..........",
        "......................",
        "......o.......o.......",
        "......?.......!.......",
        "......................",
        ".......M..............",
        "...w..............k...",
        "#####............#####",
        "#####............#####",
        "#####............#####",
    ]),
    "sky_cloud_bounce": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "............S.........",
        ".........o.o.o.o......",
        "........========......",
        "......................",
        ".....o.o.......o.o....",
        "....====...f...====...",
        "......................",
        "..........B!B.........",
        "......................",
        "......................",
        "....m......w......k...",
        "######################",
        "######################",
        "######################",
    ]),
    "pipe_secret_plaza": _pad_chunk([
        "....................",
        "....................",
        "....................",
        "....................",
        "....................",
        "....................",
        "....................",
        ".......o.o.o........",
        "......B$B!B.........",
        "....................",
        "....................",
        "....................",
        ".........P..........",
        "...w...........k....",
        "####################",
        "####################",
        "####################",
    ]),
    "crumbling_lava_run": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "...........S..........",
        ".........o.o.o........",
        "........=======.......",
        "......................",
        "......o....o....o.....",
        "......!....f....?.....",
        "......................",
        ".....C....C....C......",
        "..w................k..",
        "####~~~~~~~~~~~~~~####",
        "####~~~~~~~~~~~~~~####",
        "######################",
    ]),
    "desert_quicksand_oasis": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "...........S..........",
        ".........o.o.o........",
        "........===!===.......",
        "......................",
        ".....o.o.......o.o....",
        "....B?B........B?B....",
        ".........###..........",
        "........#####.........",
        "..w..q..#####..q..k...",
        "######################",
        "######################",
        "######################",
    ]),
    "glacier_ice_slide": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "........c.....c.......",
        "...........S..........",
        ".........o.o.o........",
        "........=======.......",
        "......................",
        ".....o.o.......o.o....",
        "....B!B........B?B....",
        "......................",
        "......................",
        "..i....w......k....w..",
        "##IIIIIIIIIIIIIIIIII##",
        "##IIIIIIIIIIIIIIIIII##",
        "######################",
    ]),
    "cyber_lowg_lasers": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "...........S..........",
        "........o.o.o.o.......",
        ".......====!====......",
        "......................",
        ".............f........",
        ".....o.o..............",
        "....====.......====...",
        "......................",
        "......................",
        "......................",
        "..g.....l....w..l..k..",
        "###>>>>###>>>>########",
        "######################",
        "######################",
    ]),
    "void_portal_islands": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "..............S.......",
        "...........o.o.o......",
        "..........===!===.....",
        "......................",
        ".......o.o............",
        "......====.......t....",
        "................====..",
        "......................",
        "......................",
        "......................",
        "...v.......l......w...",
        "######....####...#####",
        "######....####...#####",
        "######....####...#####",
    ]),
    "stomp_chain_valley": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "...........S..........",
        "........o.o.o.o.......",
        "......................",
        "......f....f....f.....",
        "......................",
        "....====........====..",
        "......................",
        "......................",
        "..w................k..",
        "#####^^^^^^^^^^^^#####",
        "######################",
        "######################",
    ]),
    "vertical_elevator_shaft": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "............S.........",
        ".........o.!o.o.......",
        "........========......",
        "................H.....",
        ".......o.o......H.....",
        "......====..f...H.....",
        "................H.....",
        "................H.B?B.",
        "....V...........H.....",
        "................H.....",
        "..w.......k.....H..w..",
        "######################",
        "######################",
        "######################",
    ]),
    "fortress_gauntlet": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "...........S..........",
        ".........o.o.o........",
        "........===!===.......",
        "......................",
        ".....B?B.......B$B....",
        "..........===.........",
        "....B.............B...",
        "....B.....t.......B...",
        "..w.B..x.....x..k.B...",
        "######################",
        "######################",
        "######################",
    ]),
    "checkpoint_rest": _pad_chunk([
        "..............",
        "..............",
        "..............",
        "..............",
        "..............",
        "..............",
        "..............",
        ".....o.!o.....",
        "..............",
        "..............",
        ".....B!B......",
        "..............",
        "..............",
        "..............",
        "##############",
        "##############",
        "##############",
    ]),
    "flagpole_finale": _pad_chunk([
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        "......................",
        ".........o............",
        "........#o............",
        ".......##o............",
        "......###.............",
        ".....####.............",
        "######################",
        "######################",
        "######################",
    ]),
    # ==================== 18 PHÂN ĐOẠN ĐỘC QUYỀN THEO 6 BIOME (v3.0) ====================
    # --- VALLEY (Thung Lũng Nguyên Thủy: Nấm bật, Luồng gió thác, Quái Nhảy & Húc Sừng) ---
    "valley_canopy_springs": _pad_chunk([
        "........................",
        "........................",
        "...........S............",
        "........o.o.o.o.........",
        ".......===!=====........",
        "........................",
        "....o.o..........o.o....",
        "...====....f....====....",
        "........................",
        ".........B?B$B..........",
        "........................",
        "........................",
        "........................",
        "..m....h......r.....m...",
        "########################",
        "########################",
        "########################",
    ]),
    "valley_waterfall_updraft": _pad_chunk([
        "........................",
        "........................",
        "........................",
        ".............S..........",
        "..........o.o!o.o.......",
        ".........=========......",
        "........................",
        "....o.o.............o...",
        "...====....B?B.....===..",
        "........................",
        "........................",
        "........................",
        ".........u..............",
        "..w...........h....d....",
        "#######.....############",
        "#######.....############",
        "#######.....############",
    ]),
    "valley_ancient_grove": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "...........S............",
        "........o.o.o.o.........",
        ".......===!====.........",
        "........................",
        "....o.o........o.o......",
        "...B?B...====..B$B......",
        "........................",
        "............====........",
        "....====................",
        "..h.....r........d...k..",
        "########################",
        "########################",
        "########################",
    ]),
    # --- DESERT (Sa Mạc Kim Tự Tháp: Cột Đá Ép, Cát Lún, Lưỡi Cưa Cát & Bọ Hung) ---
    "desert_pyramid_crushers": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "...........S............",
        "........o.o!o.o.........",
        ".......=========........",
        "........................",
        ".......K.......K........",
        "....o......o......o.....",
        "....?......B......!.....",
        "........................",
        "........................",
        "..w....r.......d....k...",
        "########################",
        "########################",
        "########################",
    ]),
    "desert_dune_gauntlet": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "..............S.........",
        "...........o.o.o........",
        "..........===!===.......",
        "........................",
        "....o.o..........o.o....",
        "...====....f....====....",
        "........................",
        "......B?B......B$B......",
        "........................",
        "..q....z....q.....r.....",
        "########################",
        "########################",
        "########################",
    ]),
    "desert_pharaoh_crypt": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "...........S............",
        ".......o.o.!o.o.........",
        "......==========........",
        "......H........H........",
        "......H..B$B...H........",
        "......H........H..K.....",
        "......H...o.o..H........",
        "......H..=====.H........",
        "......H........H........",
        "..r...H...d....H....t...",
        "########################",
        "########################",
        "########################",
    ]),
    # --- VOLCANO (Núi Lửa Magma: Cột Phun Dung Nham, Cầu Sập, Đĩa Cưa & Cột Ép Obsidian) ---
    "volcano_geyser_bridge": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "...........S............",
        "........o.o!o.o.........",
        ".......=========........",
        "........................",
        "....o......f......o.....",
        "....B?B.........B$B.....",
        "........................",
        "......C....C....C.......",
        "........................",
        "..w....G.......G....d...",
        "#####~~~~~~~~~~~~~~#####",
        "#####~~~~~~~~~~~~~~#####",
        "########################",
    ]),
    "volcano_obsidian_forge": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "............S...........",
        ".........o.o.o..........",
        "........===!===.........",
        "........................",
        "......K........K........",
        "...o......B?B......o....",
        "........................",
        "....====........====....",
        "........................",
        "..r.....G....z.....d....",
        "########################",
        "########################",
        "########################",
    ]),
    "volcano_magma_ascent": _pad_chunk([
        "........................",
        "........................",
        "..............S.........",
        "...........o.o!o........",
        "..........=======.......",
        "..................c.....",
        "......o.o...............",
        ".....====....f...====...",
        "........................",
        "..........B?B...........",
        "........................",
        "...M....................",
        "........................",
        "..h................t....",
        "#####~~~~~~~~~~~~~~#####",
        "#####~~~~~~~~~~~~~~#####",
        "########################",
    ]),
    # --- GLACIER (Vùng Cực Băng Giá: Sàn Băng Trơn, Nhũ Băng Rơi, Luồng Gió Lạnh & Hang Pha Lê) ---
    "glacier_icicle_cavern": _pad_chunk([
        "........................",
        "........................",
        "......c.....c.....c.....",
        "........................",
        "............S...........",
        ".........o.o!o.o........",
        "........=========.......",
        "........................",
        "....o.o..........o.o....",
        "...B?B....====...B$B....",
        "........................",
        "........................",
        "........................",
        "..i....h......r.....i...",
        "##IIIIIIIIIIIIIIIIIIII##",
        "##IIIIIIIIIIIIIIIIIIII##",
        "########################",
    ]),
    "glacier_frost_updraft": _pad_chunk([
        "........................",
        "........................",
        ".............S..........",
        "..........o.o.o.o.......",
        ".........====!====......",
        "........................",
        "....o.o.............o...",
        "...====....f.......===..",
        "........................",
        "..........B?B...........",
        "........................",
        ".......C.......C........",
        "...........u............",
        "..i................d....",
        "####III..........III####",
        "####III..........III####",
        "########################",
    ]),
    "glacier_crystal_slalom": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "...........S............",
        "........o.o!o.o.........",
        ".......=========........",
        "........................",
        ".......K.......K........",
        "....o.o........o.o......",
        "....B?B........B?B......",
        "........................",
        "........................",
        "..i....z......h.....k...",
        "##IIIIIIIIIIIIIIIIIIII##",
        "##IIIIIIIIIIIIIIIIIIII##",
        "########################",
    ]),
    # --- CYBER (Thành Phố Neon: Băng Chuyền Ngược/Xuôi, Laser Định Thời, Lưỡi Cưa & Trọng Lực Thấp) ---
    "cyber_conveyor_factory": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "...........S............",
        "........o.o!o.o.........",
        ".......=========........",
        "........................",
        "....o.o..........o.o....",
        "...====....B$B...====...",
        "........................",
        "........................",
        ".......z......z.........",
        "..g.....l....d...l..t...",
        "##>>>>##<<<<##>>>>######",
        "########################",
        "########################",
    ]),
    "cyber_neon_shaft": _pad_chunk([
        "........................",
        "........................",
        "............S...........",
        ".........o.o!o.o........",
        "........=========.......",
        "..................H.....",
        ".....o.o..........H.....",
        "....====....f.....H.....",
        "..................H.....",
        "..........B?B.....H.....",
        "....V.............H.....",
        "..................H.....",
        "..........u.......H.....",
        "..l............d..H..r..",
        "########################",
        "########################",
        "########################",
    ]),
    "cyber_laser_corridor": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        ".............S..........",
        "..........o.o.o.........",
        ".........===!===........",
        "........................",
        ".....o.o.........o.o....",
        "....B?B...====...B$B....",
        "........................",
        "........................",
        "........................",
        "..l...z....l....h...l...",
        "####>>>>>>####>>>>>>####",
        "########################",
        "########################",
    ]),
    # --- VOID CORE (Lõi Hư Không: Cổng Dịch Chuyển, Cưa Xoáy, Thiên Thạch, Laser & Quần Đảo Trôi) ---
    "void_rift_archipelago": _pad_chunk([
        "........................",
        "........................",
        ".............S..........",
        "..........o.o!o.o.......",
        ".........=========......",
        "......c..........c......",
        "........................",
        "....o.o..........o.o....",
        "...====....f....====....",
        "........................",
        "...........B$B..........",
        "........................",
        ".......z................",
        "..v.......l....d....t...",
        "######...#####...#######",
        "######...#####...#######",
        "######...#####...#######",
    ]),
    "void_chrono_gauntlet": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "........................",
        "............S...........",
        ".........o.o!o.o........",
        "........=========.......",
        "........................",
        "......K........K........",
        "....o.o........o.o......",
        "....B?B........B$B......",
        "........................",
        "...........u............",
        "..g...r....l....z...d...",
        "########################",
        "########################",
        "########################",
    ]),
    "void_abyss_bridges": _pad_chunk([
        "........................",
        "........................",
        "........................",
        "............S...........",
        ".........o.o.o.o........",
        "........====!====.......",
        "........................",
        ".....o.o.........o.o....",
        "....====...f....====....",
        "........................",
        "..........B?B...........",
        ".....C....C....C........",
        "........................",
        "..v.................r...",
        "#####~~~~~~~~~~~~~~#####",
        "#####~~~~~~~~~~~~~~#####",
        "########################",
    ]),
}

# Phòng bí mật ngầm khi nhấn ↓ trên Ống Warp Pipe!
SECRET_BONUS_BLUEPRINTS: tuple[list[str], ...] = (
    _pad_chunk([
        "############################",
        "############################",
        "##........................##",
        "##........................##",
        "##.........o.o.o..........##",
        "##........=======.........##",
        "##........................##",
        "##.....o.o.o.S.o.o.o......##",
        "##....==B$B!B$B!B$B==.....##",
        "##........................##",
        "##........................##",
        "##......o.o.o.o.o.o.......##",
        "##......................P.##",
        "##....o.............o.....##",
        "############################",
        "############################",
        "############################",
    ]),
    _pad_chunk([
        "############################",
        "############################",
        "##........................##",
        "##...........S............##",
        "##........o.o.o.o.........##",
        "##.......=========........##",
        "##.......H.......H........##",
        "##.......H.o.o.o.H........##",
        "##....===H==B!B==H===.....##",
        "##....H.............H.....##",
        "##....H..o.o.o.o.o..H.....##",
        "##....H.............H.....##",
        "##....H.................P.##",
        "##....H..k..w..w..w.......##",
        "############################",
        "############################",
        "############################",
    ]),
)


def _stamp_blueprint(
    tilemap: TileMap,
    blueprint: list[str],
    col_offset: int,
    map_id: str,
    rng: random.Random,
    room: PlatformerRoom,
    powerup_pool: tuple[str, ...],
    enemy_density: float = 1.0,
    star_coin_candidates: list[tuple[float, float]] | None = None,
    pipe_positions: list[tuple[int, int]] | None = None,
    aerial_bias: float = 0.30,
) -> int:
    """Đóng dấu 1 phân đoạn ASCII vào TileMap + sinh thực thể (Quái, Xu, Bẫy, Bệ di chuyển)."""
    w = len(blueprint[0])
    ground_px = GROUND_ROW * TS

    for r, row_str in enumerate(blueprint):
        for c_local, ch in enumerate(row_str):
            c = col_offset + c_local
            wx = float(c * TS)
            wy = float(r * TS)

            if ch == "#":
                tilemap.set_tile(c, r, TileType.SOLID)
            elif ch == "=":
                tilemap.set_tile(c, r, TileType.ONE_WAY)
            elif ch == "I":
                tilemap.set_tile(c, r, TileType.ICE)
            elif ch == ">":
                tilemap.set_tile(c, r, TileType.CONVEYOR_R)
            elif ch == "<":
                tilemap.set_tile(c, r, TileType.CONVEYOR_L)
            elif ch == "H":
                tilemap.set_tile(c, r, TileType.LADDER)
            elif ch == "B":
                tilemap.set_tile(c, r, TileType.BRICK, reward=("coin_hidden" if rng.random() < 0.25 else "none"))
            elif ch == "?":
                tilemap.set_tile(c, r, TileType.QUESTION, reward="coin")
            elif ch == "!":
                pick = rng.choice(powerup_pool) if powerup_pool else "shield"
                tilemap.set_tile(c, r, TileType.QUESTION, reward=pick)
            elif ch == "$":
                tilemap.set_tile(c, r, TileType.QUESTION_MULTI, reward="coin", hits=5)
            elif ch == "^":
                tilemap.set_tile(c, r, TileType.SPIKES)
            elif ch == "~":
                tilemap.set_tile(c, r, TileType.LAVA)
            elif ch == "o":
                coin = Coin(wx + 4, 0.0, ground_y=int(wy + TS + 18), y_offset=0.0, world_static=True)
                coin.base_y = wy + 4
                coin.y = coin.base_y
                room.items.append(coin)
            elif ch == "S":
                if star_coin_candidates is not None:
                    star_coin_candidates.append((wx + TS * 0.5, wy + TS * 0.5))
            elif ch == "w":
                if enemy_density > 0.0 and rng.random() <= min(1.0, enemy_density):
                    if aerial_bias >= 0.7 and rng.random() < 0.45:
                        room.enemies.append(FlyerEnemy(wx, wy - 70, map_id=map_id))
                    else:
                        room.enemies.append(WalkerEnemy(wx, wy + 8, map_id=map_id))
            elif ch == "k":
                if enemy_density > 0.0 and rng.random() <= min(1.0, enemy_density):
                    room.enemies.append(ShellEnemy(wx, wy, map_id=map_id))
            elif ch == "f":
                if enemy_density > 0.0:
                    room.enemies.append(FlyerEnemy(wx, wy, map_id=map_id))
            elif ch == "x":
                if enemy_density > 0.0:
                    room.enemies.append(SpikyEnemy(wx, wy + 6, map_id=map_id))
            elif ch == "t":
                if enemy_density > 0.0:
                    room.enemies.append(ShooterEnemy(wx, wy, map_id=map_id))
            elif ch == "r":
                if enemy_density > 0.0 and rng.random() <= min(1.0, enemy_density):
                    room.enemies.append(ChargerEnemy(wx, wy + 6, map_id=map_id))
            elif ch == "h":
                if enemy_density > 0.0 and rng.random() <= min(1.0, enemy_density):
                    room.enemies.append(HopperEnemy(wx, wy + 4, map_id=map_id))
            elif ch == "d":
                if enemy_density > 0.0 and rng.random() <= min(1.0, enemy_density):
                    room.enemies.append(ShieldGuardEnemy(wx, wy, map_id=map_id))
            elif ch == "G":
                var = "ice" if map_id == "glacier" else "lava"
                room.hazards.append(LavaGeyser(wx, 0.0, ground_y=int(wy + TS), variant=var, world_static=True))
            elif ch == "z":
                room.hazards.append(SawBlade(wx, wy, ground_y=ground_px, travel_x=150.0, travel_y=0.0, world_static=True))
            elif ch == "K":
                room.hazards.append(CrusherPillar(wx, wy, ground_y=ground_px, world_static=True))
            elif ch == "u":
                room.hazards.append(WindTunnelZone(wx, 0.0, ground_y=int(wy + TS), width=72, height=250, world_static=True))
            elif ch == "m":
                room.hazards.append(BouncePad(wx, 0.0, ground_y=int(wy + TS), world_static=True))
            elif ch == "q":
                room.hazards.append(QuicksandZone(wx, 0.0, ground_y=int(wy + TS), world_static=True))
            elif ch == "g":
                room.hazards.append(LowGravityZone(wx, 0.0, ground_y=int(wy + TS), width=220, height=340, world_static=True))
            elif ch == "l":
                room.hazards.append(TimedLaserGrid(wx, 0.0, ground_y=int(wy + TS), height=112, world_static=True))
            elif ch == "v":
                room.hazards.append(
                    VoidPortal(
                        wx, 0.0, ground_y=int(wy + TS), world_static=True,
                        target_pos=(wx + 310.0, wy - 250.0),
                    )
                )
            elif ch == "i":
                room.hazards.append(IceBoostPad(wx, 0.0, ground_y=int(wy + TS), world_static=True))
            elif ch == "c":
                var = "icicle" if map_id == "glacier" else "meteor"
                room.hazards.append(
                    FallingHazard(wx, 0.0, ground_y=ground_px, variant=var, world_static=True, ceil_y=wy)
                )
            elif ch == "C":
                room.crumbling_platforms.append(CrumblingPlatform(wx, wy + 24, width=96, height=24, map_id=map_id))
            elif ch == "M":
                room.moving_platforms.append(
                    MovingPlatform(wx, wy + 18, wx + TS * 6.5, wy + 18, width=144, height=24, speed=118.0, map_id=map_id)
                )
            elif ch == "V":
                room.moving_platforms.append(
                    MovingPlatform(wx, wy + 18, wx, wy - TS * 5.2, width=128, height=24, speed=112.0, map_id=map_id)
                )
            elif ch == "P":
                if pipe_positions is not None:
                    pipe_positions.append((c, r))
    return w


def _choose_chunk_pool(map_id: str, archetype: str) -> list[str]:
    """Kho phân đoạn ưu tiên mạnh bản sắc riêng của từng Biome (3-4 chunk độc quyền / Biome)."""
    biome_chunks: dict[str, list[str]] = {
        "valley": [
            "valley_canopy_springs", "valley_waterfall_updraft", "valley_ancient_grove",
            "mario_1_1_classic", "sky_cloud_bounce", "shell_bowling_alley", "crouch_coin_tunnel",
        ],
        "desert": [
            "desert_pyramid_crushers", "desert_dune_gauntlet", "desert_pharaoh_crypt",
            "desert_quicksand_oasis", "crouch_coin_tunnel", "wall_jump_canyon", "ladder_ruin_tower",
        ],
        "volcano": [
            "volcano_geyser_bridge", "volcano_obsidian_forge", "volcano_magma_ascent",
            "crumbling_lava_run", "fortress_gauntlet", "wall_jump_canyon", "stomp_chain_valley",
        ],
        "glacier": [
            "glacier_icicle_cavern", "glacier_frost_updraft", "glacier_crystal_slalom",
            "glacier_ice_slide", "moving_bridge_chasm", "crouch_coin_tunnel", "sky_cloud_bounce",
        ],
        "cyber": [
            "cyber_conveyor_factory", "cyber_neon_shaft", "cyber_laser_corridor",
            "cyber_lowg_lasers", "vertical_elevator_shaft", "fortress_gauntlet", "wall_jump_canyon",
        ],
        "void_core": [
            "void_rift_archipelago", "void_chrono_gauntlet", "void_abyss_bridges",
            "void_portal_islands", "cyber_laser_corridor", "volcano_geyser_bridge", "fortress_gauntlet",
        ],
    }
    sig = list(biome_chunks.get(map_id, biome_chunks["valley"]))
    if archetype == "sky_raid":
        return sig[:3] + ["sky_cloud_bounce", "vertical_elevator_shaft", "stomp_chain_valley", "moving_bridge_chasm"]
    if archetype == "slash_arena":
        return sig[:3] + ["fortress_gauntlet", "shell_bowling_alley", "desert_pharaoh_crypt", "ladder_ruin_tower"]
    if archetype == "coin_rush":
        return sig[:3] + ["mario_1_1_classic", "crouch_coin_tunnel", "valley_canopy_springs", "ladder_ruin_tower"]
    if archetype == "fever_storm":
        return sig[:3] + ["shell_bowling_alley", "stomp_chain_valley", "fortress_gauntlet", "valley_ancient_grove"]
    if archetype == "hazard_gauntlet":
        return sig[:4] + ["volcano_obsidian_forge", "desert_pyramid_crushers", "cyber_laser_corridor", "glacier_crystal_slalom"]
    if archetype == "sudden_death":
        return sig[:4] + ["void_abyss_bridges", "volcano_geyser_bridge", "fortress_gauntlet", "wall_jump_canyon"]
    return sig


def build_boss_arena(stage: StageConfig) -> BuiltLevel:
    """Xây dựng Đấu Trường Boss 2D Đa Tầng rộng 32 ô (1536px) mang đặc trưng riêng cho từng Biome!"""
    cols = 32
    map_id = stage.map_id
    tm = TileMap(cols, LEVEL_ROWS, map_id=map_id)
    room = PlatformerRoom(
        name="boss_arena",
        map_id=map_id,
        tilemap=tm,
        spawn_pos=(160.0, float(GROUND_ROW * TS - gs.DINO_HEIGHT)),
        is_boss_arena=True,
    )

    # Sàn đấu trường phẳng chắc chắn + 2 tường biên
    floor_tile = TileType.ICE if map_id == "glacier" else TileType.SOLID
    for c in range(cols):
        for r in range(GROUND_ROW, LEVEL_ROWS):
            tm.set_tile(c, r, floor_tile if r == GROUND_ROW else TileType.SOLID)
    for r in range(LEVEL_ROWS):
        tm.set_tile(0, r, TileType.SOLID)
        tm.set_tile(cols - 1, r, TileType.SOLID)

    # Bệ tầng 2 trái / giữa / phải + Thang leo / Nấm lò xo để nhảy lên DẪM ĐẦU BOSS!
    for c in range(5, 10):
        tm.set_tile(c, 10, TileType.ONE_WAY)
    for c in range(13, 19):
        tm.set_tile(c, 8, TileType.ONE_WAY)
    for c in range(22, 27):
        tm.set_tile(c, 10, TileType.ONE_WAY)

    # 2 Thang lên bệ trái & phải
    for r in range(10, GROUND_ROW):
        tm.set_tile(6, r, TileType.LADDER)
        tm.set_tile(25, r, TileType.LADDER)

    # 2 Khối gạch ? tiếp tế Kiếm & Khiên/Tim giữa trận Boss!
    tm.set_tile(14, 11, TileType.QUESTION, reward="sword")
    tm.set_tile(17, 11, TileType.QUESTION, reward="shield")

    # Đặc trưng Biome ngay trong Đấu Trường Boss!
    if map_id == "valley":
        room.hazards.append(BouncePad(float(10 * TS), 0.0, ground_y=GROUND_ROW * TS, world_static=True))
        room.hazards.append(BouncePad(float(20 * TS), 0.0, ground_y=GROUND_ROW * TS, world_static=True))
    elif map_id == "desert":
        room.hazards.append(QuicksandZone(float(12 * TS), 0.0, ground_y=GROUND_ROW * TS, world_static=True))
    elif map_id == "volcano":
        room.crumbling_platforms.append(CrumblingPlatform(float(10 * TS), float(10 * TS), width=96, map_id=map_id))
        room.crumbling_platforms.append(CrumblingPlatform(float(20 * TS), float(10 * TS), width=96, map_id=map_id))
    elif map_id == "glacier":
        room.hazards.append(IceBoostPad(float(10 * TS), 0.0, ground_y=GROUND_ROW * TS, world_static=True))
        room.hazards.append(IceBoostPad(float(19 * TS), 0.0, ground_y=GROUND_ROW * TS, world_static=True))
    elif map_id == "cyber":
        room.hazards.append(LowGravityZone(float(13 * TS), 0.0, ground_y=GROUND_ROW * TS, width=280, height=340, world_static=True))
    elif map_id == "void_core":
        room.hazards.append(
            VoidPortal(float(3 * TS), 0.0, ground_y=GROUND_ROW * TS, world_static=True, target_pos=(float(27 * TS), float(8 * TS)))
        )
        room.hazards.append(
            VoidPortal(float(27 * TS), 0.0, ground_y=GROUND_ROW * TS, world_static=True, target_pos=(float(3 * TS), float(8 * TS)))
        )

    # 3 Star Coins thưởng kỹ năng leo tầng trong Đấu Trường Boss
    room.star_coins = [
        StarCoin(float(7 * TS + 24), float(8 * TS + 24), index=0),
        StarCoin(float(16 * TS), float(6 * TS + 16), index=1),
        StarCoin(float(24 * TS + 24), float(8 * TS + 24), index=2),
    ]
    return BuiltLevel(main_room=room, bonus_room=None, auto_scroll_speed=0.0)


def build_campaign_level(stage: StageConfig) -> BuiltLevel:
    """
    Xây dựng hoàn chỉnh 1 trong 60 Màn Cốt Truyện Mario Platformer (xác định 100% theo `stage.seed`).
    """
    if stage.boss_id is not None:
        return build_boss_arena(stage)

    rng = random.Random(stage.seed)
    mods = stage.modifiers
    map_id = stage.map_id
    pool = _choose_chunk_pool(map_id, stage.archetype)
    num_chunks = max(4, int(mods.course_chunks))

    # Chọn chuỗi phân đoạn đảm bảo nhịp mở đầu -> Checkpoint 1 -> Cao trào + Ống Bí Mật -> Checkpoint 2 -> Đích!
    chosen: list[str] = ["start_safe"]
    cp1_idx = max(2, num_chunks // 3)
    cp2_idx = max(cp1_idx + 2, (num_chunks * 2) // 3)
    pipe_inserted = False

    # Đảm bảo ít nhất 2 phân đoạn đặc trưng đầu tiên của Biome luôn xuất hiện trong màn!
    signature_queue = list(pool[:3])
    rng.shuffle(signature_queue)

    for i in range(num_chunks):
        if i == cp1_idx:
            chosen.append("checkpoint_rest")
            if mods.has_secret_pipe and not pipe_inserted:
                chosen.append("pipe_secret_plaza")
                pipe_inserted = True
                continue
        elif i == cp2_idx and num_chunks >= 8:
            chosen.append("checkpoint_rest")

        if signature_queue:
            pick = signature_queue.pop(0)
            if pick == chosen[-1] and len(pool) > 1:
                cands = [k for k in pool if k != chosen[-1]]
                pick = rng.choice(cands)
            chosen.append(pick)
        else:
            cands = [k for k in pool if k != chosen[-1]]
            chosen.append(rng.choice(cands or pool))

    chosen.append("flagpole_finale")

    total_cols = sum(len(CHUNK_LIBRARY[k][0]) for k in chosen)
    tm = TileMap(total_cols, LEVEL_ROWS, map_id=map_id)
    room = PlatformerRoom(
        name="main",
        map_id=map_id,
        tilemap=tm,
        spawn_pos=(float(2 * TS), float(GROUND_ROW * TS - gs.DINO_HEIGHT)),
    )

    powerup_pool = mods.powerup_bias or ("shield", "sword", "double_jump", "magnet", "speed", "x2", "energy_orb", "fever_star")
    star_candidates: list[tuple[float, float]] = []
    pipe_positions: list[tuple[int, int]] = []
    checkpoint_cols: list[int] = []

    col_cursor = 0
    for key in chosen:
        bp = CHUNK_LIBRARY[key]
        if key == "checkpoint_rest":
            checkpoint_cols.append(col_cursor + 7)
        w = _stamp_blueprint(
            tm,
            bp,
            col_cursor,
            map_id,
            rng,
            room,
            powerup_pool=powerup_pool,
            enemy_density=mods.enemy_density,
            star_coin_candidates=star_candidates,
            pipe_positions=pipe_positions,
            aerial_bias=mods.aerial_bias,
        )
        col_cursor += w

    # Thêm các Cờ Checkpoint dọc đường (2 mốc cho màn dài!)
    for cp_col in checkpoint_cols:
        room.checkpoints.append(CheckpointFlag(float(cp_col * TS + 24), float(GROUND_ROW * TS)))

    # Thêm Cột Cờ Đích Mario ở chunk cuối cùng!
    flag_col = total_cols - 9
    room.goal_flagpole = GoalFlagpole(float(flag_col * TS + 24), float(GROUND_ROW * TS), height=288)

    # Xây dựng Phòng Bí Mật qua Ống Warp Pipe nếu màn có ống!
    bonus_room: Optional[PlatformerRoom] = None
    bonus_star_pos: Optional[tuple[float, float]] = None
    if pipe_positions:
        pc, pr = pipe_positions[0]
        pipe_x = float(pc * TS)
        pipe_y = float(pr * TS)
        bonus_bp = SECRET_BONUS_BLUEPRINTS[stage.seed % len(SECRET_BONUS_BLUEPRINTS)]
        b_cols = len(bonus_bp[0])
        b_tm = TileMap(b_cols, LEVEL_ROWS, map_id=map_id)
        bonus_room = PlatformerRoom(
            name="bonus",
            map_id=map_id,
            tilemap=b_tm,
            spawn_pos=(float(3 * TS), float(GROUND_ROW * TS - gs.DINO_HEIGHT)),
            is_underground=True,
        )
        b_stars: list[tuple[float, float]] = []
        b_pipes: list[tuple[int, int]] = []
        _stamp_blueprint(
            b_tm,
            bonus_bp,
            0,
            map_id,
            rng,
            bonus_room,
            powerup_pool=("x2", "magnet", "heart", "fever_star", "sword"),
            enemy_density=0.9,
            star_coin_candidates=b_stars,
            pipe_positions=b_pipes,
        )
        # Thêm Rương Bí Ẩn + Hóa Thạch Cổ Đại hiếm ngay trong Phòng Bí Mật!
        chest = MysteryChestItem(float(13 * TS), 0.0, ground_y=GROUND_ROW * TS)
        chest.world_static = True
        chest.base_y = float(GROUND_ROW * TS - chest.height - 6)
        chest.y = chest.base_y
        bonus_room.items.append(chest)
        fossil_slot = ((stage.stage_num - 1) % 3) + 1
        fossil = FossilRelicItem(
            float(16 * TS), 0.0, ground_y=GROUND_ROW * TS,
            fossil_id=f"{map_id}_{fossil_slot}", world_static=True,
        )
        fossil.base_y = float(4 * TS)
        fossil.y = fossil.base_y
        bonus_room.items.append(fossil)
        if b_stars:
            bonus_star_pos = b_stars[0]

        # Liên kết Ống vào (Main -> Bonus) và Ống ra (Bonus -> Main)
        in_pipe = WarpPipe(
            pipe_x, pipe_y, width=96, height=96,
            pipe_id="main_to_bonus", target_room="bonus",
            exit_x=bonus_room.spawn_pos[0], exit_y=bonus_room.spawn_pos[1],
            interactive=True, map_id=map_id,
        )
        room.warp_pipes.append(in_pipe)

        epc, epr = b_pipes[0] if b_pipes else (b_cols - 5, GROUND_ROW - 2)
        out_pipe = WarpPipe(
            float(epc * TS), float(epr * TS), width=96, height=96,
            pipe_id="bonus_to_main", target_room="main",
            exit_x=pipe_x + 12.0, exit_y=pipe_y - gs.DINO_HEIGHT - 8.0,
            interactive=True, map_id=map_id,
        )
        bonus_room.warp_pipes.append(out_pipe)

    # Phân bổ chính xác 3 Đồng Xu Ngôi Sao (Star Coins) đều đầu/giữa/cuối màn!
    if bonus_room is not None and bonus_star_pos is not None:
        # 2 đồng trên màn chính + 1 đồng giấu trong Phòng Bí Mật!
        if len(star_candidates) >= 2:
            c0 = star_candidates[0]
            c2 = star_candidates[-1]
        else:
            c0 = (float(24 * TS), float(7 * TS))
            c2 = (float((total_cols - 26) * TS), float(7 * TS))
        room.star_coins = [
            StarCoin(c0[0], c0[1], index=0),
            StarCoin(c2[0], c2[1], index=2),
        ]
        bonus_room.star_coins = [StarCoin(bonus_star_pos[0], bonus_star_pos[1], index=1)]
    else:
        picks: list[tuple[float, float]] = []
        if len(star_candidates) >= 3:
            picks = [
                star_candidates[0],
                star_candidates[len(star_candidates) // 2],
                star_candidates[-1],
            ]
        else:
            for idx in range(3):
                sx = float((18 + idx * max(16, (total_cols - 36) // 3)) * TS)
                picks.append((sx, float(8 * TS)))
        room.star_coins = [StarCoin(px, py, index=i) for i, (px, py) in enumerate(picks)]

    # Đảm bảo thừa tài nguyên nhiệm vụ cho mọi Archetype (tránh thiếu xu/quái bay/quái trên tuyến chính!)
    if stage.archetype == "coin_rush":
        for cx_tile in range(10, total_cols - 14, 7):
            c_item = Coin(float(cx_tile * TS + 4), 0.0, ground_y=GROUND_ROW * TS, y_offset=54.0, world_static=True)
            room.items.append(c_item)
    elif stage.archetype == "sky_raid":
        aerial_cnt = sum(1 for e in room.enemies if e.is_aerial)
        need = max(0, int(stage.target_value * 1.5) - aerial_cnt)
        if need > 0:
            step_c = max(6, (total_cols - 32) // max(1, need))
            for k in range(need):
                fx = float((16 + k * step_c) * TS)
                fy = float((7 + (k % 3) * 2) * TS)
                room.enemies.append(FlyerEnemy(fx, fy, map_id=map_id))

    # Gài 1 Hóa Thạch Cổ Đại hiếm ở tuyến khám phá trên cao nếu không có Phòng Bí Mật
    if bonus_room is None and star_candidates:
        fx, fy = star_candidates[len(star_candidates) // 2]
        fossil_slot = ((stage.stage_num - 1) % 3) + 1
        fos = FossilRelicItem(fx + 48.0, 0.0, ground_y=int(fy + 64), fossil_id=f"{map_id}_{fossil_slot}", world_static=True)
        fos.base_y = fy - 12.0
        fos.y = fos.base_y
        room.items.append(fos)

    return BuiltLevel(
        main_room=room,
        bonus_room=bonus_room,
        auto_scroll_speed=float(mods.auto_scroll_speed),
    )


def build_solo_platformer_level(mode: str, map_id: str, seed: int | None = None) -> BuiltLevel:
    """Xây dựng màn Phiêu Lưu DinoRacer dài & đa dạng cho Chơi Đơn (Classic / Time Attack / Endless)."""
    rng = random.Random(seed if seed is not None else random.randint(1, 999999))
    pool = _choose_chunk_pool(map_id, "sprint")
    num_chunks = 11 if mode == "classic" else 8

    chosen: list[str] = ["start_safe"]
    cp1 = num_chunks // 3
    cp2 = (num_chunks * 2) // 3
    sig_q = list(pool[:3])
    rng.shuffle(sig_q)
    for i in range(num_chunks):
        if i == cp1:
            chosen.append("checkpoint_rest")
            if mode == "classic":
                chosen.append("pipe_secret_plaza")
                continue
        elif i == cp2 and mode == "classic":
            chosen.append("checkpoint_rest")
        if sig_q:
            pick = sig_q.pop(0)
            if pick == chosen[-1] and len(pool) > 1:
                pick = rng.choice([k for k in pool if k != chosen[-1]])
            chosen.append(pick)
        else:
            cands = [k for k in pool if k != chosen[-1]]
            chosen.append(rng.choice(cands or pool))
    if mode == "classic":
        chosen.append("flagpole_finale")

    total_cols = sum(len(CHUNK_LIBRARY[k][0]) for k in chosen)
    tm = TileMap(total_cols, LEVEL_ROWS, map_id=map_id)
    room = PlatformerRoom(
        name="main",
        map_id=map_id,
        tilemap=tm,
        spawn_pos=(float(2 * TS), float(GROUND_ROW * TS - gs.DINO_HEIGHT)),
    )
    powerups = ("shield", "sword", "double_jump", "magnet", "speed", "x2", "energy_orb", "fever_star")
    star_cands: list[tuple[float, float]] = []
    pipes: list[tuple[int, int]] = []
    cp_cols: list[int] = []

    col_cursor = 0
    for key in chosen:
        if key == "checkpoint_rest":
            cp_cols.append(col_cursor + 7)
        col_cursor += _stamp_blueprint(
            tm, CHUNK_LIBRARY[key], col_cursor, map_id, rng, room,
            powerup_pool=powerups, enemy_density=1.08,
            star_coin_candidates=star_cands, pipe_positions=pipes,
        )

    for cp_col in cp_cols:
        room.checkpoints.append(CheckpointFlag(float(cp_col * TS + 24), float(GROUND_ROW * TS)))
    if mode == "classic":
        room.goal_flagpole = GoalFlagpole(float((total_cols - 9) * TS + 24), float(GROUND_ROW * TS), height=288)
        if len(star_cands) >= 3:
            room.star_coins = [
                StarCoin(star_cands[0][0], star_cands[0][1], 0),
                StarCoin(star_cands[len(star_cands) // 2][0], star_cands[len(star_cands) // 2][1], 1),
                StarCoin(star_cands[-1][0], star_cands[-1][1], 2),
            ]

    bonus_room: Optional[PlatformerRoom] = None
    if pipes and mode == "classic":
        pc, pr = pipes[0]
        bp = SECRET_BONUS_BLUEPRINTS[0]
        b_tm = TileMap(len(bp[0]), LEVEL_ROWS, map_id=map_id)
        bonus_room = PlatformerRoom(
            name="bonus",
            map_id=map_id,
            tilemap=b_tm,
            spawn_pos=(float(3 * TS), float(GROUND_ROW * TS - gs.DINO_HEIGHT)),
            is_underground=True,
        )
        b_pipes: list[tuple[int, int]] = []
        _stamp_blueprint(b_tm, bp, 0, map_id, rng, bonus_room, powerup_pool=powerups, pipe_positions=b_pipes)
        room.warp_pipes.append(
            WarpPipe(float(pc * TS), float(pr * TS), 96, 96, "solo_in", "bonus", bonus_room.spawn_pos[0], bonus_room.spawn_pos[1], True, map_id)
        )
        epc, epr = b_pipes[0] if b_pipes else (len(bp[0]) - 5, GROUND_ROW - 2)
        bonus_room.warp_pipes.append(
            WarpPipe(float(epc * TS), float(epr * TS), 96, 96, "solo_out", "main", float(pc * TS + 12), float(pr * TS - gs.DINO_HEIGHT - 8), True, map_id)
        )

    return BuiltLevel(main_room=room, bonus_room=bonus_room)


def append_endless_chunk(room: PlatformerRoom, map_id: str, rng: random.Random) -> None:
    """Nối thêm 1 phân đoạn Mario mới vào mép phải cho chế độ Endless / Time Attack vô tận."""
    pool = _choose_chunk_pool(map_id, "sprint")
    key = rng.choice(pool)
    bp = CHUNK_LIBRARY[key]
    w = len(bp[0])
    start_col = room.tilemap.extend_columns(w)
    room.tilemap.map_id = map_id
    powerups = ("shield", "sword", "double_jump", "magnet", "speed", "x2", "energy_orb", "fever_star")
    _stamp_blueprint(
        room.tilemap,
        bp,
        start_col,
        map_id,
        rng,
        room,
        powerup_pool=powerups,
        enemy_density=1.1,
    )


def validate_level_reachability(built_level: BuiltLevel) -> tuple[bool, str]:
    """Kiểm tra tính khả thi (reachability) và khoảng hở của màn chơi cho CẢ dạng nhỏ lẫn dạng Khổng Lồ:
    1. Mọi khối `?` / `!` / `$` nằm trên nền rắn phải có ít nhất 2 ô (96px) khoảng trống bên dưới để cụng đầu.
    2. Mọi cột bắt buộc từ spawn -> goal (hoặc biên đấu trường Boss) đều có lối đi thông thoáng
       (hỗ trợ độ cao nhảy ~4 ô, khoảng vượt ~6 ô, bệ 1 chiều, cầu sập, bệ di chuyển, thang leo)
       cho chiều cao cúi tối thiểu của dạng LỚN NHẤT (72x68 -> cần >= 2 ô = 96px).
    """
    from src.sim.constants import compute_hitbox_size

    _, big_duck_h = compute_hitbox_size(True, True)  # 68px -> needs >= 2 tiles (96px)
    _, small_duck_h = compute_hitbox_size(False, True)  # 34px -> fits 1 tile (48px)

    rooms_to_check = [built_level.main_room]
    if built_level.bonus_room is not None:
        rooms_to_check.append(built_level.bonus_room)

    for room in rooms_to_check:
        tm = room.tilemap
        ts = tm.tile_size
        min_tiles_big = (big_duck_h + ts - 1) // ts      # 2 tiles
        min_tiles_small = (small_duck_h + ts - 1) // ts  # 1 tile

        # 1. Verify every ? block directly above a solid tile has >= 2 empty tiles beneath it
        for r in range(tm.rows):
            for c in range(tm.cols):
                tt = tm.get_tile(c, r)
                if tt in (TileType.QUESTION, TileType.QUESTION_MULTI):
                    # Scan down up to 3 tiles for a solid floor immediately beneath
                    for depth in range(1, 3):
                        if r + depth < tm.rows and tm.is_solid(c, r + depth):
                            return (
                                False,
                                f"[{room.name}] Question block at (col={c}, row={r}) has only {depth - 1} empty tile(s) below it (need >= 2).",
                            )

        # 2. Verify forward reachability across main room columns for BOTH small & big forms
        if room is not built_level.main_room:
            continue

        start_col = max(1, int(room.spawn_pos[0] // ts))
        end_col = (
            max(start_col, int(room.goal_flagpole.x // ts) - 1)
            if room.goal_flagpole is not None
            else (tm.cols - 3)
        )

        # Build set of columns bridged by moving or crumbling platforms
        bridged_cols: set[int] = set()
        for mp in room.moving_platforms:
            c0 = int(min(mp.start_x, mp.end_x) // ts)
            c1 = int((max(mp.start_x, mp.end_x) + mp.width) // ts)
            for bc in range(c0, c1 + 1):
                bridged_cols.add(bc)
        for cp in room.crumbling_platforms:
            c0 = int(cp.origin_x // ts)
            c1 = int((cp.origin_x + cp.width) // ts)
            for bc in range(c0, c1 + 1):
                bridged_cols.add(bc)

        def _col_has_clearance(col: int, min_tiles: int) -> bool:
            if col in bridged_cols:
                return True
            run = 0
            for rr in range(tm.rows - 1):
                if not tm.is_solid(col, rr):
                    run += 1
                    if run >= min_tiles:
                        # Either there is a solid/oneway surface below OR it's above a bridgeable chasm
                        if rr + 1 < tm.rows and (tm.is_solid(col, rr + 1) or tm.get_tile(col, rr + 1) == TileType.ONE_WAY):
                            return True
                else:
                    run = 0
            # Open sky above any floor or chasm
            return not all(tm.is_solid(col, rr) for rr in range(2, tm.rows - 3))

        for label, req_tiles in (("small", min_tiles_small), ("big", min_tiles_big)):
            blocked_span = 0
            for col in range(start_col, end_col + 1):
                if _col_has_clearance(col, req_tiles):
                    blocked_span = 0
                else:
                    blocked_span += 1
                    if blocked_span > 2:
                        return (
                            False,
                            f"[{room.name}] Column {col} lacks {req_tiles}-tile vertical clearance for {label} form.",
                        )

        # Also check unbridged solid-empty chasms are <= 6 tiles wide
        gap_span = 0
        for col in range(start_col, end_col + 1):
            has_floor = (col in bridged_cols) or any(
                tm.is_solid(col, rr) or tm.get_tile(col, rr) == TileType.ONE_WAY
                for rr in range(4, tm.rows)
            )
            if has_floor:
                gap_span = 0
            else:
                gap_span += 1
                if gap_span > 6:
                    return (
                        False,
                        f"[{room.name}] Unbridged chasm ending at col {col} is {gap_span} tiles wide (max 6).",
                    )

    return True, "ok"


def room_to_world_sim(
    room: PlatformerRoom,
    mode: str = "pve",
    seed: int = 42,
    boss_coop: bool = False,
):
    """Chuyển đổi PlatformerRoom sang lõi WorldSim deterministic thuần Python (dùng cho PvE/PvP/Online/AI)."""
    from src.sim.sim_types import (
        SimBoss,
        SimCrumblingPlatform,
        SimMovingPlatform,
        SimStarCoin,
    )
    from src.sim.world_sim import SimTileMap, WorldSim

    src_tm = room.tilemap
    sim_tm = SimTileMap(src_tm.cols, src_tm.rows, tile_size=src_tm.tile_size)
    for r in range(src_tm.rows):
        for c in range(src_tm.cols):
            tt = src_tm.get_tile(c, r)
            if tt == int(TileType.EMPTY):
                continue
            blk = src_tm.blocks.get((c, r))
            if blk is not None:
                sim_tm.set_tile(c, r, tt, reward=blk.reward, hits=blk.hits_left)
            else:
                sim_tm.set_tile(c, r, tt)

    goal_x = room.goal_flagpole.x if room.goal_flagpole is not None else None
    goal_gy = room.goal_flagpole.ground_y if room.goal_flagpole is not None else float(GROUND_ROW * TS)
    spawn_cx = room.spawn_pos[0] + gs.DINO_WIDTH * 0.5
    spawn_bot = room.spawn_pos[1] + gs.DINO_HEIGHT

    sim = WorldSim(
        sim_tm,
        seed=seed,
        mode=("boss_coop" if boss_coop else mode),
        map_id=room.map_id,
        spawn_pos=(spawn_cx, spawn_bot),
        goal_x=goal_x,
        goal_ground_y=goal_gy,
        max_time_sec=180.0,
    )

    for en in room.enemies:
        sim.add_enemy(en.kind, en.x, en.y, speed=en.speed, facing=en.facing)

    for it in room.items:
        kind = getattr(it, "item_type", None) or it.__class__.__name__.lower()
        if "coin" in kind and "x2" not in kind:
            sim.add_coin(it.x, it.y)
        else:
            mapped = kind.replace("item", "")
            if mapped in ("shield", "sword", "speed", "x2", "magnet", "slowmo", "double_jump", "heart", "energy_orb", "fever_star"):
                sim.add_item(mapped, it.x, it.y)

    for sc in room.star_coins:
        sim.star_coins.append(SimStarCoin(sc.index, sc.x, sc.y))

    for mp in room.moving_platforms:
        import math as _math
        dist = _math.hypot(mp.end_x - mp.start_x, mp.end_y - mp.start_y)
        omega = (mp.speed / max(16.0, dist)) * _math.pi
        sim.moving_platforms.append(
            SimMovingPlatform(
                sim.alloc_id(),
                mp.start_x,
                mp.start_y,
                mp.end_x,
                mp.end_y,
                width=mp.width,
                height=mp.height,
                speed=mp.speed,
                x=mp.x,
                y=mp.y,
                omega=omega,
            )
        )

    for cp in room.crumbling_platforms:
        sim.crumbling_platforms.append(
            SimCrumblingPlatform(sim.alloc_id(), cp.origin_x, cp.origin_y, x=cp.x, y=cp.y, width=cp.width, height=cp.height)
        )

    for chp in room.checkpoints:
        sim.checkpoints.append((chp.x, chp.ground_y, False))

    if boss_coop or room.is_boss_arena:
        sim.boss = SimBoss(
            boss_id="mega_golem",
            x=float((src_tm.cols - 9) * TS),
            y=float(GROUND_ROW * TS - 136),
            hp=260,
            max_hp=260,
            min_x=float(3 * TS),
            max_x=float((src_tm.cols - 2) * TS),
        )

    return sim
