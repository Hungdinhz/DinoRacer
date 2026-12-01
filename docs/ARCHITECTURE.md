# Kiến Trúc Dự Án — DinoRacer Ultimate

Tài liệu này mô tả chuẩn cấu trúc thư mục, phân tầng module và quy tắc mở rộng cho **DinoRacer Ultimate** (PC Desktop / PyInstaller `.exe`, Web Pygbag WASM, và Mobile Touch).

---

## 1. Cấu Trúc Thư Mục Chuẩn

```text
DinoRacer/
├── main.py                      # Entrypoint siêu mỏng (~15 dòng, tương thích Pygbag async)
├── pyproject.toml               # Chuẩn metadata dự án, dependencies, ruff/pytest config
├── requirements.txt             # Runtime nhẹ (chỉ cần pygame)
├── requirements-dev.txt         # Công cụ dev, AI Lab, build đóng gói
├── assets/                      # Toàn bộ tài nguyên tĩnh (100% snake_case & phân nhóm)
│   ├── audio/
│   │   ├── music/               # Nhạc nền (music_menu, music_gameplay)
│   │   └── sfx/                 # 20 hiệu ứng âm thanh ngắn
│   ├── fonts/                   # font_vn.ttf (Unicode tiếng Việt)
│   ├── images/
│   │   ├── characters/<skin>/   # 9 nhân vật (idle, move, jump, bow, slash_sword)
│   │   ├── items/               # 9 vật phẩm snake_case (coin, shield, speed, x2_coin, sword, magnet, slowmo, double_jump, chest)
│   │   ├── maps/<biome>/        # 5 bản đồ chủ đề (valley, desert, volcano, glacier, cyber)
│   │   └── ui/                  # app_icon.png, app_icon.ico, gear.png, info.png
│   └── models/                  # Trọng số AI JSON an toàn (neat_best.json, supervised_mlp.json)
├── config/                      # Tầng đăng ký cấu hình & dữ liệu tĩnh (không có pygame loop)
│   ├── settings.py              # Hằng số vật lý, cân bằng, độ khó, màu sắc
│   ├── skins.py                 # Catalog 8 skin, rarity, passive perk & trail colors
│   ├── maps.py                  # Catalog 5 biome map, tốc độ/trọng lực, thời tiết, vật cản đặc biệt
│   └── neat_config.txt          # Cấu hình mạng NEAT cho PC AI Lab
├── src/                         # Mã nguồn phân tầng 1 chiều rõ ràng
│   ├── app.py                   # AppController điều phối vòng đời Pygame <-> Menu <-> Game Modes
│   ├── core/                    # Tầng hạ tầng (không phụ thuộc gameplay/UI)
│   │   ├── paths.py             # Giải quyết đường dẫn tương thích Dev, PyInstaller & Pygbag
│   │   ├── display.py           # Virtual Resolution 1280x720, HiDPI, Resize & F11 Fullscreen
│   │   ├── resources.py         # Cache ảnh, sprite sheet, UI icon, SFX & nhạc nền (.ogg -> .wav)
│   │   ├── storage.py           # Lưu settings/profile Offline-First (Atomic JSON + HMAC-SHA256)
│   │   ├── i18n.py              # Đa ngôn ngữ VI/EN
│   │   └── utils.py             # Cache font, gradient, surface overlay
│   ├── entities/                # Tầng thực thể vật lý & đồ họa
│   │   ├── dino.py              # Nhân vật, physics (Coyote Time, Jump Buffer, Double Jump, Sword Slash)
│   │   ├── obstacle.py          # Ground/Aerial & Special Obstacles (Rolling, HoverWisp, Crystal, LaserGate)
│   │   ├── items.py             # 9 loại vật phẩm & bảng trọng số spawn
│   │   └── particles.py         # Particle, DustParticle, FloatingText
│   ├── ai/                      # Tầng AI (tách hẳn runtime inference khỏi training tools)
│   │   ├── inference.py         # 100% Python thuần: PureNeatNetwork, PureMLPClassifier, AIOpponent
│   │   ├── data_collector.py    # Thu thập mẫu JSONL cho PC AI Lab
│   │   ├── supervised_trainer.py# Huấn luyện MLP (sklearn hoặc NumPy thuần) xuất JSON
│   │   └── neat_trainer.py      # Huấn luyện NEAT headless & visual (lazy import neat)
│   ├── gameplay/                # Tầng luật chơi & điều phối trận đấu
│   │   ├── track.py             # SharedTrack xác định theo world_x cho 2 làn công bằng 100%
│   │   ├── lane.py              # LaneGame (1 làn độc lập 1280x358 cho PVE & PVP)
│   │   ├── solo_session.py      # SoloGameSession + run_classic / run_endless / run_time_attack
│   │   ├── versus_mode.py       # run_pve_mode & run_pvp_mode
│   │   └── achievements.py      # 22 thành tựu song ngữ & atomic persistence
│   └── ui/                      # Tầng hiển thị & điều hướng Menu
│       ├── __init__.py          # Facade UILayer hợp nhất World + HUD + Overlays
│       ├── world_renderer.py    # Parallax 2 lớp, sương tách nền, hạt thời tiết, mặt đường liền mạch
│       ├── hud.py               # Điểm, kỷ lục, combo, 6 thanh buff + kiếm, milestone & toast
│       ├── overlays.py          # Countdown, Tutorial, Pause (Quick Settings), Game Over / Victory
│       ├── touch.py             # Nút cảm ứng đa chạm Mobile/Web
│       ├── widgets.py           # Các component dùng chung cho Menu (button, pill row, top bar)
│       └── screens/             # 6 module màn hình tách biệt + MenuRouter
├── tests/                       # Kiểm thử tự động tách theo tầng
│   ├── _helpers.py              # Setup SDL dummy & thư mục user data cô lập
│   ├── test_core_storage.py
│   ├── test_entities_physics.py
│   ├── test_ai_inference.py
│   ├── test_gameplay_modes.py
│   └── test_ui_and_assets.py    # Kiểm tra 100% asset tồn tại & quy tắc import sạch
├── tools/                       # Công cụ developer (tạo sprite, SFX, nén OGG, export model)
├── build/                       # Script đóng gói Windows (.spec, .ps1, .iss) & Web (Pygbag)
└── docs/                        # Tài liệu kiến trúc, phát hành & chính sách quyền riêng tư
```

---

## 2. Quy Tắc Phụ Thuộc Giữa Các Tầng (Layering Rules)

```mermaid
flowchart TD
    APP["main.py / src/app.py"] --> UI["src/ui & src/ui/screens"]
    APP --> GP["src/gameplay"]
    GP --> UI
    GP --> AI["src/ai"]
    GP --> ENT["src/entities"]
    UI --> CORE["src/core"]
    AI --> ENT
    AI --> CORE
    ENT --> CORE
    CORE --> CFG["config/"]
```

- **`config/`**: Chỉ chứa hằng số và registry dữ liệu tĩnh. Không import từ `src/`.
- **`src/core/`**: Không phụ thuộc vào `entities/`, `ai/` hay `ui/` (chỉ lazy-import `src.gameplay.achievements` bên trong `PlayerProfileStore.record_game_result`).
- **Runtime nhẹ 100%**: `main.py`, `src/app.py`, `src/core/*`, `src/entities/*`, `src/gameplay/*`, `src/ui/*`, và `src/ai/inference.py` **không bao giờ import** `numpy`, `sklearn`, `neat`, `pickle`, hoặc `psycopg2` ở top-level. Các thư viện nặng chỉ được `lazy-import` trong các trainer của PC AI Lab.

---

## 3. Hướng Dẫn Mở Rộng Nhanh

- **Thêm Skin mới**:
  1. Đặt 5 sprite sheet (`idle.png`, `move.png`, `jump.png`, `bow.png`, `slash_sword.png`) vào `assets/images/characters/<skin_id>/`.
  2. Đăng ký 1 entry mới vào `SKIN_CATALOG` trong [`config/skins.py`](../config/skins.py) và thêm khóa dịch trong [`src/core/i18n.py`](../src/core/i18n.py).
- **Thêm Bản Đồ (Biome) mới**:
  1. Đặt tài nguyên vào `assets/images/maps/<map_id>/` (`bg_far.png`, `bg_mid.png`, `tile.png`, `ground_1..3.png`, `aerial_1..6.png`, `special.png`).
  2. Đăng ký 1 `MapConfig` mới vào `MAPS` và `MAP_ORDER` trong [`config/maps.py`](../config/maps.py).
- **Thêm Thành Tựu mới**:
  1. Thêm 1 entry vào `ACHIEVEMENTS` trong [`src/gameplay/achievements.py`](../src/gameplay/achievements.py).
