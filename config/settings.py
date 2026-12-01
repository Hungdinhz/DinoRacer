"""
Settings - Cấu hình toàn bộ game DinoRacer Ultimate
Mọi hằng số vật lý và bộ đếm đều được chuẩn hóa theo giây (Delta-Time độc lập FPS)
nhưng vẫn giữ các hằng số tham chiếu tương thích cho tốc độ 60 FPS chuẩn.
"""

# ==================== MÀN HÌNH ẢO (VIRTUAL RESOLUTION) ====================
VIRTUAL_WIDTH = 1280
VIRTUAL_HEIGHT = 720
SCREEN_WIDTH = VIRTUAL_WIDTH
SCREEN_HEIGHT = VIRTUAL_HEIGHT
FPS = 60            # Tốc độ khung hình chuẩn (Web/Mobile/Desktop mượt nhờ Delta-Time)
REF_FPS = 60.0      # Hệ quy chiếu chuẩn hóa tốc độ (dt_scale = dt * REF_FPS)
MAX_DT = 0.05       # Kẹp delta-time tối đa 50ms để chống xuyên vật cản khi lag

# ==================== MÀU SẮC ====================
BG_COLOR = (247, 247, 247)
GROUND_COLOR = (83, 83, 83)
TEXT_COLOR = (83, 83, 83)
DINO_COLOR = (83, 83, 83)
CACTUS_COLOR = (0, 128, 0)
BIRD_COLOR = (100, 100, 200)

# ==================== MẶT ĐẤT & LANE ====================
GROUND_Y = 600
LANE_DIVIDER_HEIGHT = 4
LANE_HEIGHT = (SCREEN_HEIGHT - LANE_DIVIDER_HEIGHT) // 2  # 358px -> 358*2 + 4 = 720px khớp 100%
GROUND_Y_LANE = LANE_HEIGHT - 53                          # 305px

# ==================== DINO & VẬT LÝ (CHUẨN HÓA 60 FPS + DT) ====================
DINO_X = 100
DINO_WIDTH = 80
DINO_HEIGHT = 80

GRAVITY = 0.92             # Trọng lực cơ bản (mỗi tick 1/60s)
JUMP_VELOCITY = -17.2      # Vận tốc nhảy ban đầu
JUMP_HOLD_GRAVITY = 0.48   # Trọng lực khi giữ nút nhảy (nhảy cao hơn)
FAST_FALL_GRAVITY = 2.4    # Trọng lực khi ấn cúi giữa không trung (rơi nhanh)
JUMP_MIN_VELOCITY = -7.0   # Vận tốc tối đa giữ lại khi nhả phím nhảy sớm
JUMP_CURVE = 0.15
LANDING_BOUNCE = 0

# Coyote time & Jump buffer (tính bằng giây)
COYOTE_TIME_SEC = 0.12     # 120ms sau khi rời mặt đất
JUMP_BUFFER_SEC = 0.14     # 140ms trước khi chạm đất
COYOTE_TIME = 7            # Alias tương thích (frames @ 60fps)
JUMP_BUFFER = 8            # Alias tương thích (frames @ 60fps)

DUCK_HEIGHT_RATIO = 0.55   # Khi cúi xuống còn 55% chiều cao

# Chém kiếm
SWORD_SLASH_FRAMES = 7
SWORD_SLASH_FRAME_SPEED = 0.045  # giây / frame
SWORD_SLASH_WIDTH = 180
SWORD_SLASH_HEIGHT = 120
SWORD_SLASH_OFFSET_X = -5
SWORD_SLASH_OFFSET_Y = -10
SWORD_HIT_RANGE = 175

# ==================== CHƯỚNG NGẠI VẬT ====================
CACTUS_WIDTH = 45
CACTUS_HEIGHT_SMALL = 55
CACTUS_HEIGHT_LARGE = 90

BIRD_WIDTH = 70
BIRD_HEIGHT = 45

# ==================== VẬT PHẨM (ITEMS) ====================
COIN_WIDTH = 40
COIN_HEIGHT = 40

ITEM_WIDTH = 64
ITEM_HEIGHT = 64

ITSPEED_WIDTH = 72
ITSPEED_HEIGHT = 60

X2COIN_WIDTH = 72
X2COIN_HEIGHT = 60

SWORD_ITEM_WIDTH = 72
SWORD_ITEM_HEIGHT = 64

MAGNET_ITEM_WIDTH = 64
MAGNET_ITEM_HEIGHT = 64

SLOWMO_ITEM_WIDTH = 64
SLOWMO_ITEM_HEIGHT = 64

DOUBLE_JUMP_ITEM_WIDTH = 64
DOUBLE_JUMP_ITEM_HEIGHT = 64

CHEST_ITEM_WIDTH = 56
CHEST_ITEM_HEIGHT = 56

# Thời gian buff tính bằng GIÂY (chuẩn Delta-Time)
SPEED_BUFF_DURATION = 5.0
SPEED_BUFF_MULTIPLIER = 1.22  # Tăng tốc 22% mượt mà, dễ kiểm soát (trước là 1.45 quá gắt)
X2_BUFF_DURATION = 10.0
SHIELD_BUFF_DURATION = 15.0
SHIELD_INVULN_DURATION = 1.0  # Bất tử 1 giây sau khi vỡ khiên

MAGNET_BUFF_DURATION = 8.0
MAGNET_RADIUS = 280.0
MAGNET_PULL_SPEED = 780.0

SLOWMO_BUFF_DURATION = 5.0
SLOWMO_SPEED_MULTIPLIER = 0.75

DOUBLE_JUMP_BUFF_DURATION = 12.0
DOUBLE_JUMP_VELOCITY = -15.4

# Bảng xác suất sinh Power-up có trọng số (tổng = 100)
POWERUP_WEIGHTS: dict[str, int] = {
    "shield": 18,
    "speed": 14,
    "x2": 16,
    "sword": 16,
    "magnet": 14,
    "double_jump": 10,
    "slowmo": 7,
    "chest": 5,
}

# Chuuyển map tự động theo điểm trong chế độ Endless Auto-Cycle
ENDLESS_BIOME_CYCLE_STEP = 300

# Chuỗi xu & tần suất sinh vật phẩm cân bằng
COIN_CHAIN_MIN = 3
COIN_CHAIN_MAX = 5
COIN_CHAIN_SPACING = 54
COIN_SPAWN_MIN_DIST = 950.0
COIN_SPAWN_MAX_DIST = 1550.0
POWERUP_SPAWN_MIN_DIST = 2500.0
POWERUP_SPAWN_MAX_DIST = 3900.0
POWERUP_MIN_COOLDOWN_SEC = 7.0

# Alias tính theo frames @ 60fps cho tương thích
MAX_SPEED_TIME = int(SPEED_BUFF_DURATION * REF_FPS)
MAX_X2_TIME = int(X2_BUFF_DURATION * REF_FPS)
MAX_SHIELD_TIME = int(SHIELD_BUFF_DURATION * REF_FPS)
PLUS_COUNT_SWORD = 1

# ==================== TỐC ĐỘ & ĐIỂM SỐ ====================
OBSTACLE_SPEED_MIN = 7.5    # Tốc độ khởi đầu (px per 1/60s -> 450 px/s)
OBSTACLE_SPEED_MAX = 19.0   # Tốc độ tối đa (px per 1/60s -> 1140 px/s)
MIN_OBSTACLE_SPAWN_DISTANCE = 360

INITIAL_SCORE = 0
CLASSIC_WIN_SCORE = 1500
SPEED_INCREASE_INTERVAL = 15
SPEED_INCREASE_AMOUNT = 0.25

# ==================== FILE LƯU TRỮ (Legacy constants) ====================
HIGHSCORE_FILE = "highscore.json"
BEST_GENOME_FILE = "best_genome.pkl"

# ==================== GAME CONSTANTS ====================
COMBO_MAX_MULTIPLIER = 4
COMBO_OBSTACLES_PER_LEVEL = 10

MILESTONE_STEP = 50
MILESTONE_BANNER_DURATION = 1.5       # giây
MILESTANE_BANNER_DURATION = 90        # Alias giữ tương thích

TIME_ATTACK_LIMITS = {
    "easy": 120.0,
    "normal": 90.0,
    "hard": 60.0,
}

DIFFICULTY_MULTIPLIERS = {
    "easy": 0.82,
    "normal": 1.0,
    "hard": 1.22,
}

AI_DIFFICULTY_MULTIPLIERS = {
    "easy": 0.72,
    "medium": 0.90,
    "hard": 1.0,
}

COLLISION_MARGIN = 2
ACHIEVEMENT_POPUP_DURATION = 3.0      # giây
GAME_OVER_FLASH_DURATION = 0.45       # giây
GAME_OVER_FLASH_FRAMES = 27
COUNTDOWN_DURATION = 2.4              # giây (3-2-1-GO)

# ==================== DANH MỤC SKIN NHÂN VẬT (8 SKIN + CHỈ SỐ THỤ ĐỘNG NHẸ) ====================
RARITY_COLORS = {
    "common": (160, 180, 210),
    "rare": (85, 195, 255),
    "epic": (195, 110, 255),
    "legendary": (255, 205, 60),
}

SKIN_CATALOG = [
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
    """Lấy metadata (bao gồm chỉ số thụ động & màu trail) của skin theo ID."""
    for entry in SKIN_CATALOG:
        if entry["id"] == skin_id:
            return entry
    return SKIN_CATALOG[0]


def get_valid_skin_ids() -> tuple[str, ...]:
    """Danh sách toàn bộ skin ID hợp lệ trong catalog."""
    return tuple(entry["id"] for entry in SKIN_CATALOG)
