"""
Assets Loader - Tải sprites, sprite sheets, masks và âm thanh an toàn đa nền tảng.
Hỗ trợ chạy source, PyInstaller (sys._MEIPASS) và Pygbag WebAssembly.
"""
from __future__ import annotations

import os
import pygame

from src.paths import get_resource_path

current_path = str(get_resource_path("assets", "images"))


def get_assets_path() -> str:
    """Đường dẫn thư mục assets (tương thích MEIPASS)."""
    return str(get_resource_path("assets"))


# ==================== CACHES ====================
_sheet_cache: dict = {}
_img_cache: dict = {}
_font_cache: dict = {}
_item_sprites: dict = {}
_sprites: dict = {}
_mask_cache: dict[int, pygame.mask.Mask] = {}
_sounds: dict[str, pygame.mixer.Sound | None] = {}
_mixer_initialized = False
_current_music_track: str | None = None


def load_sprite_sheet(filename: str, num_frames: int, scale: int = 4) -> list[pygame.Surface]:
    """Tải sprite sheet và cắt thành danh sách frames."""
    image_path = str(get_resource_path("assets", "images", filename))
    try:
        sheet = pygame.image.load(image_path).convert_alpha()
    except (FileNotFoundError, pygame.error):
        return []

    sheet_w = sheet.get_width()
    sheet_h = sheet.get_height()
    if num_frames <= 0 or sheet_w < num_frames:
        return []
    frame_w = sheet_w // num_frames
    frame_h = sheet_h

    frames = []
    for i in range(num_frames):
        frame = pygame.Surface((frame_w, frame_h), pygame.SRCALPHA)
        frame.blit(sheet, (0, 0), (i * frame_w, 0, frame_w, frame_h))
        frame = pygame.transform.scale(frame, (frame_w * scale, frame_h * scale))
        frames.append(frame)
    return frames


def load_sprite_sheet_sized(filename: str, num_frames: int, target_w: int, target_h: int) -> list[pygame.Surface]:
    """Tải sprite sheet và scale mỗi frame về kích thước cố định."""
    image_path = str(get_resource_path("assets", "images", filename))
    try:
        sheet = pygame.image.load(image_path).convert_alpha()
    except (FileNotFoundError, pygame.error):
        return []

    sheet_w = sheet.get_width()
    sheet_h = sheet.get_height()
    if num_frames <= 0 or sheet_w < num_frames:
        return []
    frame_w = sheet_w // num_frames
    frame_h = sheet_h

    frames = []
    for i in range(num_frames):
        frame = pygame.Surface((frame_w, frame_h), pygame.SRCALPHA)
        frame.blit(sheet, (0, 0), (i * frame_w, 0, frame_w, frame_h))
        frame = pygame.transform.scale(frame, (target_w, target_h))
        frames.append(frame)
    return frames


def clear_sheet_cache() -> None:
    """Xóa toàn bộ cache đồ họa khi cần reload."""
    global _sheet_cache, _img_cache, _item_sprites, _sprites, _font_cache, _mask_cache
    _sheet_cache = {}
    _img_cache = {}
    _item_sprites = {}
    _sprites = {}
    _font_cache = {}
    _mask_cache = {}
    preload_item_sprites()


def get_sheet(filename: str, num_frames: int, target_w: int, target_h: int) -> list[pygame.Surface]:
    """Lấy frames từ sprite sheet (cached)."""
    key = (filename, num_frames, target_w, target_h)
    if key not in _sheet_cache:
        _sheet_cache[key] = load_sprite_sheet_sized(filename, num_frames, target_w, target_h)
    return _sheet_cache[key]


def get_surface_mask(surface: pygame.Surface | None) -> pygame.mask.Mask | None:
    """Lấy pygame.mask.Mask được cache theo id(surface) để tránh tạo mới mỗi frame."""
    if surface is None:
        return None
    key = id(surface)
    mask = _mask_cache.get(key)
    if mask is None:
        if len(_mask_cache) > 256:
            _mask_cache.clear()
        mask = pygame.mask.from_surface(surface)
        _mask_cache[key] = mask
    return mask


def load_image(path: str, scale=None) -> pygame.Surface | None:
    """Tải ảnh đơn (cached), trả về Surface hoặc None nếu không tồn tại."""
    key = (path, scale)
    if key in _img_cache:
        return _img_cache[key]
    full = str(get_resource_path("assets", "images", path))
    img = None
    try:
        if os.path.exists(full):
            img = pygame.image.load(full).convert_alpha()
            if scale:
                img = pygame.transform.smoothscale(img, scale)
    except pygame.error:
        img = None
    _img_cache[key] = img
    return img


def get_cached_font_item(name: str, size: int, bold: bool = False) -> pygame.font.Font:
    """Font cache thống nhất qua src.utils.get_cached_font."""
    from src.utils import get_cached_font
    return get_cached_font(name, size, bold=bold)


def preload_item_sprites() -> None:
    """Load tất cả sprite item một lần (hoặc tự động khi cần)."""
    from config.settings import (
        ITEM_WIDTH, ITEM_HEIGHT,
        ITSPEED_WIDTH, ITSPEED_HEIGHT,
        X2COIN_WIDTH, X2COIN_HEIGHT,
        SWORD_ITEM_WIDTH, SWORD_ITEM_HEIGHT,
        MAGNET_ITEM_WIDTH, MAGNET_ITEM_HEIGHT,
        SLOWMO_ITEM_WIDTH, SLOWMO_ITEM_HEIGHT,
        DOUBLE_JUMP_ITEM_WIDTH, DOUBLE_JUMP_ITEM_HEIGHT,
        CHEST_ITEM_WIDTH, CHEST_ITEM_HEIGHT,
        COIN_WIDTH, COIN_HEIGHT,
    )
    paths_sizes = [
        ("shield", "items/Shield.png", (ITEM_WIDTH, ITEM_HEIGHT)),
        ("speed", "items/Speed.png", (ITSPEED_WIDTH, ITSPEED_HEIGHT)),
        ("x2", "items/x2coin.png", (X2COIN_WIDTH, X2COIN_HEIGHT)),
        ("sword", "items/Sword.png", (SWORD_ITEM_WIDTH, SWORD_ITEM_HEIGHT)),
        ("magnet", "items/Magnet.png", (MAGNET_ITEM_WIDTH, MAGNET_ITEM_HEIGHT)),
        ("slowmo", "items/SlowMo.png", (SLOWMO_ITEM_WIDTH, SLOWMO_ITEM_HEIGHT)),
        ("double_jump", "items/DoubleJump.png", (DOUBLE_JUMP_ITEM_WIDTH, DOUBLE_JUMP_ITEM_HEIGHT)),
        ("key", "items/Key.png", (36, 36)),
    ]
    for key, path, size in paths_sizes:
        _item_sprites[key] = load_image(path, size)

    # Coin.png & Chest.png là sprite sheet 4 frame -> cắt frame đầu cho icon đơn sắc nét
    coin_frames = get_sheet("items/Coin.png", 4, COIN_WIDTH, COIN_HEIGHT)
    _item_sprites["coin"] = coin_frames[0] if coin_frames else load_image("items/Coin.png", (COIN_WIDTH, COIN_HEIGHT))
    chest_frames = get_sheet("items/Chest.png", 4, CHEST_ITEM_WIDTH, CHEST_ITEM_HEIGHT)
    _item_sprites["chest"] = chest_frames[0] if chest_frames else load_image("items/Chest.png", (CHEST_ITEM_WIDTH, CHEST_ITEM_HEIGHT))


def get_item_sprite(item_type: str) -> pygame.Surface | None:
    """Lấy sprite đã cache cho item type (tự động preload nếu chưa gọi)."""
    if not _item_sprites:
        preload_item_sprites()
    return _item_sprites.get(item_type)


def get_sprite(name: str, scale=None) -> pygame.Surface | None:
    key = (name, scale)
    if key not in _sprites:
        _sprites[key] = load_image(name + ".png", scale)
    return _sprites[key]


def get_sprite_from_folder(folder: str, filename: str, scale=None) -> pygame.Surface | None:
    key = (folder, filename, scale)
    if key not in _sprites:
        _sprites[key] = load_image(os.path.join(folder, filename), scale)
    return _sprites[key]


# ==================== ÂM THANH & NHẠC NỀN ====================

def init_mixer() -> bool:
    global _mixer_initialized
    if _mixer_initialized and pygame.mixer.get_init():
        return True
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        _mixer_initialized = True
        return True
    except pygame.error:
        _mixer_initialized = False
        return False


def get_sound_path(name: str) -> str | None:
    """Tìm file âm thanh ưu tiên .ogg (nhẹ, đa nền tảng) rồi tới .wav và .mp3."""
    base = get_resource_path("assets", "sounds", name)
    for ext in (".ogg", ".wav", ".mp3"):
        candidate = str(base) + ext
        if os.path.exists(candidate):
            return candidate
    return None


def get_sound(name: str) -> pygame.mixer.Sound | None:
    if name not in _sounds:
        if not init_mixer():
            return None
        sound_loaded = None
        full = get_sound_path(name)
        if full:
            try:
                sound_loaded = pygame.mixer.Sound(full)
            except pygame.error:
                sound_loaded = None
        _sounds[name] = sound_loaded
    return _sounds[name]


def play_sound(name: str, volume: float = 1.0) -> None:
    """Phát hiệu ứng âm thanh theo cấu hình sound_enabled & sfx_volume (không làm biến đổi volume gốc)."""
    from src.storage import get_settings
    settings = get_settings()
    if not settings.sound_enabled or settings.sfx_volume <= 0.0:
        return
    s = get_sound(name)
    if s is None:
        return
    try:
        ch = s.play()
        if ch is not None:
            ch.set_volume(max(0.0, min(1.0, float(volume) * settings.sfx_volume)))
    except pygame.error:
        pass


def play_music(track_name: str, loop: bool = True, force_restart: bool = False) -> None:
    """Phát nhạc nền (ưu tiên .ogg, fallback .wav) theo music_enabled & music_volume."""
    global _current_music_track
    from src.storage import get_settings
    settings = get_settings()
    if not settings.music_enabled or settings.music_volume <= 0.0:
        stop_music()
        return
    if not init_mixer():
        return
    if not force_restart and _current_music_track == track_name and pygame.mixer.music.get_busy():
        pygame.mixer.music.set_volume(settings.music_volume)
        return
    path = get_sound_path(track_name)
    if not path:
        return
    try:
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(settings.music_volume)
        pygame.mixer.music.play(-1 if loop else 0)
        _current_music_track = track_name
    except pygame.error:
        pass


def update_music_volume() -> None:
    """Cập nhật tức thì âm lượng nhạc nền khi người chơi chỉnh trong Settings."""
    from src.storage import get_settings
    settings = get_settings()
    if not pygame.mixer.get_init():
        return
    try:
        if not settings.music_enabled or settings.music_volume <= 0.0:
            pygame.mixer.music.stop()
        else:
            pygame.mixer.music.set_volume(settings.music_volume)
            if not pygame.mixer.music.get_busy() and _current_music_track:
                play_music(_current_music_track, loop=True, force_restart=True)
    except pygame.error:
        pass


def stop_music() -> None:
    global _current_music_track
    _current_music_track = None
    if pygame.mixer.get_init():
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass


CLOUD_POSITIONS = [
    (150, 60), (400, 40), (700, 80), (950, 50), (200, 150), (600, 130),
]
