"""
Internationalization (i18n) - Hỗ trợ song ngữ Tiếng Việt (vi) & Tiếng Anh (en) nhất quán.
Không dùng ký tự emoji Unicode gây lỗi ô vuông trên SDL_ttf.
"""
from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    "vi": {
        # App & Main Menu
        "app_title": "DINO RACER ULTIMATE",
        "play_solo": "CHƠI ĐƠN",
        "pve_ai": "ĐẤU VỚI AI (PVE)",
        "pvp_local": "2 NGƯỜI CHƠI (PVP)",
        "skins_shop": "CỬA HÀNG SKIN",
        "achievements": "THÀNH TỰU",
        "stats": "THỐNG KÊ",
        "ai_lab": "AI LAB (PC)",
        "settings": "CÀI ĐẶT",
        "quit": "THOÁT GAME",
        "back": "QUAY LẠI",
        "menu_hint": "↑/↓ Chọn  |  Enter Xác nhận  |  F11 Toàn màn hình",
        "coins_label": "XU",

        # Solo submenu
        "solo_title": "CHỌN CHẾ ĐỘ CHƠI ĐƠN",
        "mode_classic": "CỔ ĐIỂN (CLASSIC)",
        "mode_classic_desc": "Thu thập vật phẩm, vượt 1500 điểm để chiến thắng!",
        "mode_time_attack": "ĐUA THỜI GIAN (TIME ATTACK)",
        "mode_time_attack_desc": "Ghi điểm tối đa trước khi hết giờ!",
        "mode_endless": "VÔ TẬN (ENDLESS)",
        "mode_endless_desc": "Chạy không giới hạn, tốc độ tăng dần, phá kỷ lục!",

        # AI select & AI Lab & PVP Setup
        "select_ai_title": "THIẾT LẬP ĐẤU VỚI AI (PVE)",
        "pvp_setup_title": "THIẾT LẬP 2 NGƯỜI CHƠI (PVP)",
        "ai_opponent_label": "Đối thủ AI",
        "ai_neat": "NEAT AI",
        "ai_supervised": "SUPERVISED AI",
        "ai_hybrid": "HYBRID AI",
        "lane_sync_label": "Chướng ngại vật 2 làn",
        "lane_same": "GIỐNG NHAU (CÔNG BẰNG)",
        "lane_diff": "KHÁC NHAU (NGẪU NHIÊN)",
        "start_match": "BẮT ĐẦU TRẬN ĐẤU",
        "quick_settings": "CÀI ĐẶT NHANH",
        "ai_lab_title": "AI LAB - HUẤN LUYỆN",
        "neat_training": "Huấn luyện NEAT (Trực quan)",
        "supervised_training": "Huấn luyện Supervised",
        "ai_lab_pc_only": "Tính năng huấn luyện chỉ hỗ trợ trên bản PC.",

        # Settings
        "settings_title": "CÀI ĐẶT HỆ THỐNG",
        "set_music": "Nhạc nền",
        "set_sfx": "Hiệu ứng âm thanh",
        "set_music_vol": "Âm lượng nhạc",
        "set_sfx_vol": "Âm lượng SFX",
        "set_difficulty": "Độ khó game",
        "set_ai_difficulty": "Độ khó AI",
        "set_language": "Ngôn ngữ",
        "set_fullscreen": "Toàn màn hình",
        "set_touch": "Nút cảm ứng",
        "on": "BẬT",
        "off": "TẮT",
        "auto": "TỰ ĐỘNG",
        "diff_easy": "DỄ",
        "diff_normal": "THƯỜNG",
        "diff_medium": "TRUNG BÌNH",
        "diff_hard": "KHÓ",
        "lang_vi": "Tiếng Việt",
        "lang_en": "English",
        "settings_hint": "←/→ Thay đổi  |  ESC Quay lại",

        # Info / Tutorial
        "info_title": "HƯỚNG DẪN & VẬT PHẨM",
        "info_controls": "ĐIỀU KHIỂN: Space / ↑ / W = Nhảy  |  ↓ / S = Cúi & Rơi nhanh  |  T = Chém kiếm  |  P / ESC = Tạm dừng",
        "info_pvp": "PVP 2 NGƯỜI: P1 (Space/↓/T)  —  P2 (W/S/F)",
        "item_coin_desc": "Xu Vàng: +2 điểm & +1 Xu để mở khóa Skin trong cửa hàng.",
        "item_shield_desc": "Khiên Bảo Vệ (15 giây): Chặn 1 lần va chạm + 1 giây bất tử.",
        "item_speed_desc": "Giày Tăng Tốc (5 giây): Tăng tốc độ chạy nhẹ nhàng (+22%).",
        "item_x2_desc": "Nhân Đôi Xu (10 giây): Gấp đôi điểm & xu nhận được.",
        "item_sword_desc": "Kiếm Năng Lượng: Nhấn T (hoặc nút KIẾM) để chém vỡ vật cản trước mặt!",
        "tutorial_title": "CHÀO MỪNG ĐẾN VỚI DINO RACER!",
        "tutorial_btn": "BẮT ĐẦU CHƠI",

        # Shop / Skins
        "shop_title": "CỬA HÀNG SKIN KHỦNG LONG",
        "skin_dino": "Khủng Long Cổ Điển",
        "skin_dino2": "Khủng Long Hỏa Long",
        "skin_dino3": "Khủng Long Băng Giá",
        "equipped": "ĐANG DÙNG",
        "select_skin": "CHỌN",
        "buy_skin": "MUA",
        "not_enough_coins": "KHÔNG ĐỦ XU!",
        "free": "MIỄN PHÍ",

        # Achievements & Stats
        "ach_title": "BẢNG THÀNH TỰU",
        "ach_unlocked": "ĐÃ MỞ KHÓA",
        "ach_locked": "CHƯA MỞ",
        "ach_banner": "MỞ KHÓA THÀNH TỰU!",
        "stats_title": "THỐNG KÊ NGƯỜI CHƠI",
        "stat_classic_best": "Kỷ lục Cổ Điển",
        "stat_endless_best": "Kỷ lục Vô Tận",
        "stat_time_best": "Kỷ lục Đua Thời Gian",
        "stat_ai_best": "Kỷ lục AI",
        "stat_total_games": "Tổng số trận đã chơi",
        "stat_total_obs": "Tổng chướng ngại vật đã vượt",
        "stat_coins": "Tổng Xu hiện có",
        "stat_win_streak": "Chuỗi thắng PVE cao nhất",

        # In-game HUD & Overlays
        "score": "ĐIỂM",
        "best": "KỶ LỤC",
        "time": "THỜI GIAN",
        "speed": "TỐC ĐỘ",
        "combo": "COMBO",
        "sword_ready": "KIẾM (T)",
        "paused": "TẠM DỪNG",
        "resume": "TIẾP TỤC",
        "restart": "CHƠI LẠI",
        "main_menu": "MENU CHÍNH",
        "game_over": "THUA RỒI!",
        "times_up": "HẾT GIỜ!",
        "victory": "CHIẾN THẮNG HUYỀN THOẠI!",
        "new_record": "KỶ LỤC MỚI!",
        "you_win": "BẠN CHIẾN THẮNG!",
        "ai_wins": "AI CHIẾN THẮNG!",
        "p1_wins": "NGƯỜI CHƠI 1 THẮNG!",
        "p2_wins": "NGƯỜI CHƠI 2 THẮNG!",
        "draw": "HÒA NHAU!",
        "player": "NGƯỜI CHƠI",
        "player_1": "NGƯỜI CHƠI 1",
        "player_2": "NGƯỜI CHƠI 2",
        "ai_label": "AI",
        "coins_earned": "Xu nhận được",
        "obstacles_dodged": "Vật cản vượt qua",
        "max_combo": "Combo tối đa",
        "go": "CHẠY!",
        "milestone": "CỘT MỐC",
        "touch_jump": "NHẢY",
        "touch_duck": "CÚI",
        "touch_sword": "KIẾM",
    },
    "en": {
        # App & Main Menu
        "app_title": "DINO RACER ULTIMATE",
        "play_solo": "PLAY SOLO",
        "pve_ai": "VS AI (PVE)",
        "pvp_local": "2 PLAYERS (PVP)",
        "skins_shop": "SKIN SHOP",
        "achievements": "ACHIEVEMENTS",
        "stats": "STATISTICS",
        "ai_lab": "AI LAB (PC)",
        "settings": "SETTINGS",
        "quit": "QUIT",
        "back": "BACK",
        "menu_hint": "↑/↓ Navigate  |  Enter Select  |  F11 Fullscreen",
        "coins_label": "COINS",

        # Solo submenu
        "solo_title": "SELECT SOLO MODE",
        "mode_classic": "CLASSIC",
        "mode_classic_desc": "Collect power-ups and reach 1500 points to win!",
        "mode_time_attack": "TIME ATTACK",
        "mode_time_attack_desc": "Score as high as possible before the timer runs out!",
        "mode_endless": "ENDLESS",
        "mode_endless_desc": "Run forever with rising speed and chase records!",

        # AI select & AI Lab & PVP Setup
        "select_ai_title": "PVE MATCH SETUP (VS AI)",
        "pvp_setup_title": "LOCAL PVP MATCH SETUP",
        "ai_opponent_label": "AI Opponent",
        "ai_neat": "NEAT AI",
        "ai_supervised": "SUPERVISED AI",
        "ai_hybrid": "HYBRID AI",
        "lane_sync_label": "2-Lane Obstacles",
        "lane_same": "IDENTICAL (FAIR)",
        "lane_diff": "RANDOM (DIFFERENT)",
        "start_match": "START MATCH",
        "quick_settings": "QUICK SETTINGS",
        "ai_lab_title": "AI LAB - TRAINING",
        "neat_training": "NEAT Visual Training",
        "supervised_training": "Supervised Training",
        "ai_lab_pc_only": "Training tools are available on the PC edition only.",

        # Settings
        "settings_title": "SETTINGS",
        "set_music": "Music",
        "set_sfx": "Sound Effects",
        "set_music_vol": "Music Volume",
        "set_sfx_vol": "SFX Volume",
        "set_difficulty": "Game Difficulty",
        "set_ai_difficulty": "AI Difficulty",
        "set_language": "Language",
        "set_fullscreen": "Fullscreen",
        "set_touch": "Touch Controls",
        "on": "ON",
        "off": "OFF",
        "auto": "AUTO",
        "diff_easy": "EASY",
        "diff_normal": "NORMAL",
        "diff_medium": "MEDIUM",
        "diff_hard": "HARD",
        "lang_vi": "Tiếng Việt",
        "lang_en": "English",
        "settings_hint": "←/→ Adjust  |  ESC Back",

        # Info / Tutorial
        "info_title": "HOW TO PLAY & ITEMS",
        "info_controls": "CONTROLS: Space / ↑ / W = Jump  |  ↓ / S = Duck & Fast-Fall  |  T = Sword  |  P / ESC = Pause",
        "info_pvp": "LOCAL PVP: P1 (Space/↓/T)  —  P2 (W/S/F)",
        "item_coin_desc": "Gold Coin: +2 Score & +1 Coin to unlock Dino Skins.",
        "item_shield_desc": "Shield (15s): Absorbs 1 hit + 1s invulnerability.",
        "item_speed_desc": "Speed Boots (5s): Smoothly boosts running speed (+22%).",
        "item_x2_desc": "Double Coins (10s): Doubles coin points & coins earned.",
        "item_sword_desc": "Energy Sword: Press T (or SWORD button) to slice obstacles ahead!",
        "tutorial_title": "WELCOME TO DINO RACER!",
        "tutorial_btn": "LET'S RUN!",

        # Shop / Skins
        "shop_title": "DINO SKIN SHOP",
        "skin_dino": "Classic Dino",
        "skin_dino2": "Inferno Dino",
        "skin_dino3": "Frost Dino",
        "equipped": "EQUIPPED",
        "select_skin": "EQUIP",
        "buy_skin": "BUY",
        "not_enough_coins": "NOT ENOUGH COINS!",
        "free": "FREE",

        # Achievements & Stats
        "ach_title": "ACHIEVEMENTS",
        "ach_unlocked": "UNLOCKED",
        "ach_locked": "LOCKED",
        "ach_banner": "ACHIEVEMENT UNLOCKED!",
        "stats_title": "PLAYER STATISTICS",
        "stat_classic_best": "Classic Best Score",
        "stat_endless_best": "Endless Best Score",
        "stat_time_best": "Time Attack Best",
        "stat_ai_best": "Best AI Score",
        "stat_total_games": "Total Games Played",
        "stat_total_obs": "Total Obstacles Dodged",
        "stat_coins": "Available Coins",
        "stat_win_streak": "Best PVE Win Streak",

        # In-game HUD & Overlays
        "score": "SCORE",
        "best": "BEST",
        "time": "TIME",
        "speed": "SPEED",
        "combo": "COMBO",
        "sword_ready": "SWORD (T)",
        "paused": "PAUSED",
        "resume": "RESUME",
        "restart": "PLAY AGAIN",
        "main_menu": "MAIN MENU",
        "game_over": "GAME OVER",
        "times_up": "TIME'S UP!",
        "victory": "LEGENDARY VICTORY!",
        "new_record": "NEW HIGH SCORE!",
        "you_win": "YOU WIN!",
        "ai_wins": "AI WINS!",
        "p1_wins": "PLAYER 1 WINS!",
        "p2_wins": "PLAYER 2 WINS!",
        "draw": "DRAW!",
        "player": "PLAYER",
        "player_1": "PLAYER 1",
        "player_2": "PLAYER 2",
        "ai_label": "AI",
        "coins_earned": "Coins Earned",
        "obstacles_dodged": "Obstacles Dodged",
        "max_combo": "Max Combo",
        "go": "GO!",
        "milestone": "MILESTONE",
        "touch_jump": "JUMP",
        "touch_duck": "DUCK",
        "touch_sword": "SWORD",
    },
}

_current_lang = "vi"


def set_language(lang: str) -> None:
    global _current_lang
    _current_lang = lang if lang in TRANSLATIONS else "vi"


def get_language() -> str:
    return _current_lang


def t(key: str, default: str | None = None) -> str:
    table = TRANSLATIONS.get(_current_lang, TRANSLATIONS["vi"])
    if key in table:
        return table[key]
    if default is not None:
        return default
    return TRANSLATIONS["en"].get(key, key)
