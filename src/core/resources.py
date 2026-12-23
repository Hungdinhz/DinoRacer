"""
Resources Loader - Quản lý tập trung toàn bộ hình ảnh, sprite sheet nhân vật, mask cache
và âm thanh (tách rõ assets/audio/sfx và assets/audio/music) đa nền tảng.
"""
from __future__ import annotations

import os
import pygame

from src.core.paths import get_resource_path

_sheet_cache: dict = {}
_img_cache: dict = {}
_item_sprites: dict = {}
_mask_cache: dict[int, pygame.mask.Mask] = {}
_sounds: dict[str, pygame.mixer.Sound | None] = {}
_mixer_initialized = False
_current_music_track: str | None = None

ITEM_FILES: dict[str, str] = {
    "coin": "coin.png",
    "shield": "shield.png",
    "speed": "speed.png",
    "x2": "x2_coin.png",
    "sword": "sword.png",
    "magnet": "magnet.png",
    "slowmo": "slowmo.png",
    "double_jump": "double_jump.png",
    "chest": "chest.png",
    "energy_orb": "energy_orb.png",
    "heart": "heart.png",
    "fever_star": "fever_star.png",
    "fossil": "fossil.png",
}


def get_assets_path() -> str:
    return str(get_resource_path("assets"))


def load_sprite_sheet_sized(rel_image_path: str, num_frames: int, target_w: int, target_h: int) -> list[pygame.Surface]:
    """Tải sprite sheet theo đường dẫn tương đối trong assets/images/ và scale từng frame."""
    image_path = str(get_resource_path("assets", "images", rel_image_path))
    try:
        sheet = pygame.image.load(image_path).convert_alpha()
    except (FileNotFoundError, pygame.error):
        return []

    sheet_w, sheet_h = sheet.get_width(), sheet.get_height()
    if num_frames <= 0 or sheet_w < num_frames:
        return []
    frame_w = sheet_w // num_frames

    frames = []
    for i in range(num_frames):
        frame = pygame.Surface((frame_w, sheet_h), pygame.SRCALPHA)
        frame.blit(sheet, (0, 0), (i * frame_w, 0, frame_w, sheet_h))
        frames.append(pygame.transform.scale(frame, (target_w, target_h)))
    return frames


def get_sheet(
    rel_image_path: str,
    num_frames: int,
    target_w: int,
    target_h: int,
    flip_x: bool = False,
) -> list[pygame.Surface]:
    """Lấy danh sách frames từ sprite sheet (có cache, hỗ trợ lật ngang flip_x không cấp phát lặp)."""
    key = (rel_image_path, num_frames, target_w, target_h, bool(flip_x))
    if key not in _sheet_cache:
        if flip_x:
            base = get_sheet(rel_image_path, num_frames, target_w, target_h, flip_x=False)
            _sheet_cache[key] = [pygame.transform.flip(f, True, False) for f in base]
        else:
            _sheet_cache[key] = load_sprite_sheet_sized(rel_image_path, num_frames, target_w, target_h)
    return _sheet_cache[key]


def get_character_sheet(
    skin_id: str,
    anim: str,
    num_frames: int,
    target_w: int,
    target_h: int,
    flip_x: bool = False,
) -> list[pygame.Surface]:
    """Tải sprite sheet của nhân vật trong assets/images/characters/<skin_id>/<anim>.png (fallback về dino)."""
    frames = get_sheet(f"characters/{skin_id}/{anim}.png", num_frames, target_w, target_h, flip_x=flip_x)
    if not frames and skin_id != "dino":
        frames = get_sheet(f"characters/dino/{anim}.png", num_frames, target_w, target_h, flip_x=flip_x)
    return frames


def load_image(rel_image_path: str, scale=None) -> pygame.Surface | None:
    """Tải ảnh đơn trong assets/images/ (cached)."""
    key = (rel_image_path, scale)
    if key in _img_cache:
        return _img_cache[key]
    full = str(get_resource_path("assets", "images", rel_image_path))
    img = None
    try:
        if os.path.exists(full):
            img = pygame.image.load(full).convert_alpha()
            if scale:
                # Nearest-neighbor scaling to preserve razor-sharp pixel art
                img = pygame.transform.scale(img, scale)
    except pygame.error:
        img = None
    _img_cache[key] = img
    return img


def load_ui_image(filename: str, scale=None) -> pygame.Surface | None:
    """Tải icon giao diện trong assets/images/ui/."""
    return load_image(f"ui/{filename}", scale=scale)


def get_boss_sheet(
    boss_id: str,
    enraged: bool,
    target_w: int,
    target_h: int,
    flip_x: bool = False,
) -> list[pygame.Surface]:
    """Tải sprite sheet 4 frame của Boss trong assets/images/bosses/<boss_id>/{idle,enraged}.png."""
    state = "enraged" if enraged else "idle"
    frames = get_sheet(f"bosses/{boss_id}/{state}.png", 4, target_w, target_h, flip_x=flip_x)
    if not frames and enraged:
        frames = get_sheet(f"bosses/{boss_id}/idle.png", 4, target_w, target_h, flip_x=flip_x)
    return frames


def get_hazard_sprite(name: str, scale=None) -> pygame.Surface | None:
    """Tải sprite bẫy/địa hình tương tác trong assets/images/hazards/<name>.png."""
    return load_image(f"hazards/{name}.png", scale=scale)


def get_enemy_sheet(
    map_id: str,
    kind: str,
    num_frames: int,
    target_w: int,
    target_h: int,
    flip_x: bool = False,
) -> list[pygame.Surface]:
    """Tải sprite sheet pixel-art quái theo Biome trong assets/images/enemies/<map_id>/<kind>.png."""
    frames = get_sheet(f"enemies/{map_id}/{kind}.png", num_frames, target_w, target_h, flip_x=flip_x)
    if not frames and map_id != "valley":
        frames = get_sheet(f"enemies/valley/{kind}.png", num_frames, target_w, target_h, flip_x=flip_x)
    return frames


def get_upgrade_icon(upgrade_id: str, scale: tuple[int, int] = (36, 36)) -> pygame.Surface | None:
    """Tải icon pixel-art cho Xưởng Nâng Cấp từ assets/images/ui/upgrades/<upgrade_id>.png."""
    return load_image(f"ui/upgrades/{upgrade_id}.png", scale=scale)


def get_surface_mask(surface: pygame.Surface | None) -> pygame.mask.Mask | None:
    """Cache pygame.mask.Mask theo id(surface) để không tính lại mỗi frame."""
    if surface is None:
        return None
    key = id(surface)
    mask = _mask_cache.get(key)
    if mask is None:
        if len(_mask_cache) > 512:
            _mask_cache.clear()
        mask = pygame.mask.from_surface(surface)
        _mask_cache[key] = mask
    return mask


def preload_item_sprites() -> None:
    """Load toàn bộ sprite item chuẩn snake_case trong assets/images/items/."""
    from config.settings import (
        CHEST_ITEM_HEIGHT,
        CHEST_ITEM_WIDTH,
        COIN_HEIGHT,
        COIN_WIDTH,
        DOUBLE_JUMP_ITEM_HEIGHT,
        DOUBLE_JUMP_ITEM_WIDTH,
        ENERGY_ORB_HEIGHT,
        ENERGY_ORB_WIDTH,
        FEVER_STAR_HEIGHT,
        FEVER_STAR_WIDTH,
        HEART_ITEM_HEIGHT,
        HEART_ITEM_WIDTH,
        ITEM_HEIGHT,
        ITEM_WIDTH,
        ITSPEED_HEIGHT,
        ITSPEED_WIDTH,
        MAGNET_ITEM_HEIGHT,
        MAGNET_ITEM_WIDTH,
        SLOWMO_ITEM_HEIGHT,
        SLOWMO_ITEM_WIDTH,
        SWORD_ITEM_HEIGHT,
        SWORD_ITEM_WIDTH,
        X2COIN_HEIGHT,
        X2COIN_WIDTH,
    )

    paths_sizes = [
        ("shield", "items/shield.png", (ITEM_WIDTH, ITEM_HEIGHT)),
        ("speed", "items/speed.png", (ITSPEED_WIDTH, ITSPEED_HEIGHT)),
        ("x2", "items/x2_coin.png", (X2COIN_WIDTH, X2COIN_HEIGHT)),
        ("sword", "items/sword.png", (SWORD_ITEM_WIDTH, SWORD_ITEM_HEIGHT)),
        ("magnet", "items/magnet.png", (MAGNET_ITEM_WIDTH, MAGNET_ITEM_HEIGHT)),
        ("slowmo", "items/slowmo.png", (SLOWMO_ITEM_WIDTH, SLOWMO_ITEM_HEIGHT)),
        ("double_jump", "items/double_jump.png", (DOUBLE_JUMP_ITEM_WIDTH, DOUBLE_JUMP_ITEM_HEIGHT)),
        ("energy_orb", "items/energy_orb.png", (ENERGY_ORB_WIDTH, ENERGY_ORB_HEIGHT)),
        ("heart", "items/heart.png", (HEART_ITEM_WIDTH, HEART_ITEM_HEIGHT)),
        ("fever_star", "items/fever_star.png", (FEVER_STAR_WIDTH, FEVER_STAR_HEIGHT)),
        ("fossil", "items/fossil.png", (44, 44)),
    ]
    for key, path, size in paths_sizes:
        _item_sprites[key] = load_image(path, size)

    coin_frames = get_sheet("items/coin.png", 4, COIN_WIDTH, COIN_HEIGHT)
    _item_sprites["coin"] = coin_frames[0] if coin_frames else load_image("items/coin.png", (COIN_WIDTH, COIN_HEIGHT))
    chest_frames = get_sheet("items/chest.png", 4, CHEST_ITEM_WIDTH, CHEST_ITEM_HEIGHT)
    _item_sprites["chest"] = chest_frames[0] if chest_frames else load_image("items/chest.png", (CHEST_ITEM_WIDTH, CHEST_ITEM_HEIGHT))


def get_item_sprite(item_type: str) -> pygame.Surface | None:
    if not _item_sprites:
        preload_item_sprites()
    return _item_sprites.get(item_type)


def get_avatar_head_surface(avatar_id: str, size: int = 34) -> pygame.Surface:
    """Cắt/tạo ảnh đại diện hình tròn pixel-art từ đầu nhân vật (mặc định: Slime King)."""
    key = ("_avatar_head_", avatar_id, int(size))
    if key in _img_cache:
        return _img_cache[key]

    out = pygame.Surface((size, size), pygame.SRCALPHA)
    frames = get_character_sheet(avatar_id or "slime_king", "idle", 3, 80, 80)
    if not frames:
        frames = get_character_sheet("slime_king", "idle", 3, 80, 80)
    if not frames:
        frames = get_character_sheet("dino", "idle", 3, 80, 80)

    if frames:
        src = frames[0]
        # Vùng đầu nằm phần nửa trên khung sprite; căn giữa crop vuông để không méo hình
        crop = pygame.Rect(14, 14, 52, 52)
        head = pygame.Surface((crop.w, crop.h), pygame.SRCALPHA)
        head.blit(src, (0, 0), crop)
        scaled = pygame.transform.scale(head, (size, size))
        # Mặt nạ tròn sắc nét
        mask_surf = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(mask_surf, (255, 255, 255, 255), (size // 2, size // 2), size // 2)
        scaled.blit(mask_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        out.blit(scaled, (0, 0))
    else:
        pygame.draw.circle(out, (72, 232, 185), (size // 2, size // 2), size // 2)
        pygame.draw.circle(out, (16, 20, 32), (size // 2 - 5, size // 2), 3)
        pygame.draw.circle(out, (16, 20, 32), (size // 2 + 5, size // 2), 3)

    _img_cache[key] = out
    return out


def clear_resource_cache() -> None:
    """Xóa toàn bộ cache đồ họa & nạp lại sprite item."""
    _sheet_cache.clear()
    _img_cache.clear()
    _item_sprites.clear()
    _mask_cache.clear()
    preload_item_sprites()


# ==================== ÂM THANH (SFX) & NHẠC NỀN (MUSIC) ====================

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


def get_audio_path(category: str, name: str) -> str | None:
    """Tìm file âm thanh trong assets/audio/<category>/ ưu tiên .ogg rồi tới .wav/.mp3."""
    base = get_resource_path("assets", "audio", category, name)
    for ext in (".ogg", ".wav", ".mp3"):
        candidate = str(base) + ext
        if os.path.exists(candidate):
            return candidate
    return None


_SFX_FALLBACKS: dict[str, str] = {
    "stomp": "bounce_pad",
    "block_bump": "menu_click",
    "brick_break": "boss_hit",
    "pipe_warp": "slowmo_start",
    "checkpoint": "achievement",
    "flagpole": "victory",
    "ground_pound": "hit",
    "wall_jump": "double_jump",
}


def get_sound(name: str) -> pygame.mixer.Sound | None:
    if name not in _sounds:
        if not init_mixer():
            return None
        sound_loaded = None
        full = get_audio_path("sfx", name) or get_audio_path("music", name)
        if not full and name in _SFX_FALLBACKS:
            fb = _SFX_FALLBACKS[name]
            full = get_audio_path("sfx", fb) or get_audio_path("music", fb)
        if full:
            try:
                sound_loaded = pygame.mixer.Sound(full)
            except pygame.error:
                sound_loaded = None
        _sounds[name] = sound_loaded
    return _sounds[name]


def play_sound(name: str, volume: float = 1.0) -> None:
    from src.core.storage import get_settings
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
    global _current_music_track
    from src.core.storage import get_settings
    settings = get_settings()
    if not settings.music_enabled or settings.music_volume <= 0.0:
        stop_music()
        return
    if not init_mixer():
        return
    if not force_restart and _current_music_track == track_name and pygame.mixer.music.get_busy():
        pygame.mixer.music.set_volume(settings.music_volume)
        return
    path = get_audio_path("music", track_name)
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
    from src.core.storage import get_settings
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
