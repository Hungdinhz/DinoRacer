"""
UILayer - Lớp giao diện trong game (HUD, Parallax Background, Ground Tiles, Pause Menu,
Game Over / Victory Card có nút bấm, Countdown 3-2-1, Tutorial, Achievement Toast).
Tối ưu hiệu năng: không cấp phát Surface SRCALPHA hay Font mới trong vòng lặp vẽ.
"""
from __future__ import annotations

import random
import pygame
from typing import Any, Optional, Tuple

import config.settings as gs
from src.assets_loader import get_item_sprite, load_image
from src.i18n import t
from src.maps import get_map_config
from src.utils import (
    GO_DANGER,
    GO_GREEN,
    GO_RED,
    get_cached_font,
    get_gradient_bg,
    get_hud_bg_surface,
    get_overlay_surface,
)

_bg_cache: dict = {}
_tile_cache: dict = {}
_icon_cache: dict = {}


def clear_game_cache() -> None:
    _bg_cache.clear()
    _tile_cache.clear()
    _icon_cache.clear()
    _haze_cache.clear()


def _get_bg_image(index: int, w: int, h: int) -> Optional[pygame.Surface]:
    key = ("idx", index, w, h)
    if key not in _bg_cache:
        _bg_cache[key] = load_image(f"background/bg{index}.png", (w, h))
    return _bg_cache[key]


def _get_map_layer_image(rel_path: Optional[str], w: int, h: int) -> Optional[pygame.Surface]:
    if not rel_path:
        return None
    key = ("path", rel_path, w, h)
    if key not in _bg_cache:
        _bg_cache[key] = load_image(rel_path, (w, h))
    return _bg_cache[key]


def _get_ground_tiles(w: int, h: int, tile_rel_path: str = "tiles/Tile_02.png") -> list[pygame.Surface]:
    """Tải viên đường liền mạch cho từng bản đồ (cached theo đường dẫn & kích thước)."""
    key = (tile_rel_path, w, h)
    if key not in _tile_cache:
        from src.paths import get_resource_path
        import os
        path = str(get_resource_path("assets", "images", *tile_rel_path.split("/")))
        tiles = []
        if os.path.exists(path):
            try:
                raw = pygame.image.load(path).convert_alpha()
                scaled = pygame.transform.scale(raw, (w, h))
                tiles.append(scaled)
            except pygame.error:
                pass
        if not tiles and tile_rel_path != "tiles/Tile_02.png":
            return _get_ground_tiles(w, h, "tiles/Tile_02.png")
        _tile_cache[key] = tiles
    return _tile_cache[key]


_haze_cache: dict = {}


def _get_horizon_haze(
    w: int,
    h: int,
    ground_y: int,
    color: Tuple[int, int, int] = (225, 232, 245),
    alpha_top: int = 32,
    alpha_bottom: int = 110,
) -> pygame.Surface:
    """
    Lớp sương khí quyển nhẹ (atmospheric depth haze) theo bảng màu từng bản đồ,
    giúp nhân vật, chướng ngại vật và vật phẩm nổi bật sắc nét.
    """
    key = (w, h, ground_y, color, alpha_top, alpha_bottom)
    if key not in _haze_cache:
        if len(_haze_cache) > 24:
            _haze_cache.clear()
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        band_top = max(0, ground_y - 260)
        for y in range(h):
            if y < band_top:
                alpha = alpha_top
            elif y <= ground_y:
                t_val = (y - band_top) / max(1, ground_y - band_top)
                alpha = int(alpha_top + (alpha_bottom - alpha_top) * t_val)
            else:
                alpha = 0
            if alpha > 0:
                pygame.draw.line(surf, (*color, alpha), (0, y), (w, y))
        _haze_cache[key] = surf
    return _haze_cache[key]


def _get_small_icon(item_key: str, size: Tuple[int, int]) -> Optional[pygame.Surface]:
    key = (item_key, size)
    if key not in _icon_cache:
        sprite = get_item_sprite(item_key)
        _icon_cache[key] = pygame.transform.smoothscale(sprite, size) if sprite is not None else None
    return _icon_cache[key]


class UILayer:
    """Quản lý toàn bộ phần nền, HUD và các modal overlay trong màn chơi."""

    def __init__(self, width: int = gs.SCREEN_WIDTH, height: int = gs.SCREEN_HEIGHT, ground_y: int = gs.GROUND_Y) -> None:
        self.width = width
        self.height = height
        self.ground_y = ground_y

        self.font = get_cached_font("vn", 22, bold=True)
        self.font_large = get_cached_font("vn", 52, bold=True)
        self.font_medium = get_cached_font("vn", 30, bold=True)
        self.font_small = get_cached_font("vn", 20, bold=True)
        self.font_tiny = get_cached_font("vn", 16)

        self.ground_offset = 0.0
        self.bg_offset = 0.0
        self.mid_offset = 0.0
        self.pause_btn_rect = pygame.Rect(self.width - 66, 16, 48, 48)

        # Pool hạt thời tiết cố định (0 cấp phát bộ nhớ mỗi frame): [x, y, speed_scale, size]
        rng = random.Random(314)
        self._weather_pool: list[list[float]] = [
            [
                rng.uniform(0.0, float(width)),
                rng.uniform(0.0, float(ground_y)),
                rng.uniform(0.7, 1.35),
                rng.uniform(2.0, 4.0),
            ]
            for _ in range(28)
        ]
        self._weather_time: float = 0.0

        # Nút bấm trên Pause & Game Over overlays (tọa độ virtual 1280x720)
        cx = self.width // 2
        cy = self.height // 2
        # Pause modal mở rộng chứa phần Quick Settings (âm lượng Nhạc/SFX, Cảm ứng, Fullscreen) + 3 nút hành động
        self.pause_card = pygame.Rect(cx - 280, cy - 260, 560, 520)
        self.pause_setting_rects = {
            "music_toggle": pygame.Rect(cx + 15, cy - 146, 86, 32),
            "music_minus": pygame.Rect(cx + 112, cy - 146, 34, 32),
            "music_plus": pygame.Rect(cx + 216, cy - 146, 34, 32),
            "sfx_toggle": pygame.Rect(cx + 15, cy - 100, 86, 32),
            "sfx_minus": pygame.Rect(cx + 112, cy - 100, 34, 32),
            "sfx_plus": pygame.Rect(cx + 216, cy - 100, 34, 32),
            "touch_cycle": pygame.Rect(cx + 15, cy - 54, 235, 32),
            "fullscreen_toggle": pygame.Rect(cx + 15, cy - 8, 235, 32),
        }
        self.pause_buttons = {
            "resume": pygame.Rect(cx - 170, cy + 52, 340, 50),
            "restart": pygame.Rect(cx - 170, cy + 114, 340, 50),
            "menu": pygame.Rect(cx - 170, cy + 176, 340, 50),
        }
        self.gameover_buttons = {
            "restart": pygame.Rect(cx - 210, cy + 125, 195, 54),
            "menu": pygame.Rect(cx + 15, cy + 125, 195, 54),
        }
        self.tutorial_btn_rect = pygame.Rect(cx - 130, cy + 145, 260, 54)

        # Achievement toast queue
        self._toast_queue: list[dict[str, Any]] = []
        self._current_toast: Optional[dict[str, Any]] = None
        self._toast_timer: float = 0.0

        # Milestone & Biome transition banner
        self._milestone_text: Optional[str] = None
        self._milestone_timer: float = 0.0
        self._biome_banner_text: Optional[str] = None
        self._biome_banner_color: Tuple[int, int, int] = (255, 215, 70)
        self._biome_banner_timer: float = 0.0

    def reset_scroll(self) -> None:
        self.ground_offset = 0.0
        self.bg_offset = 0.0
        self.mid_offset = 0.0
        self._milestone_text = None
        self._milestone_timer = 0.0
        self._biome_banner_text = None
        self._biome_banner_timer = 0.0

    def update(self, game_speed: float, dt: float = 1.0 / 60.0) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))
        step = dt * gs.REF_FPS
        self.ground_offset = (self.ground_offset + game_speed * step) % 360.0
        self.bg_offset = (self.bg_offset + game_speed * 0.16 * step) % float(self.width)
        self.mid_offset = (self.mid_offset + game_speed * 0.38 * step) % float(self.width)
        self._weather_time += dt

        if self._milestone_timer > 0.0:
            self._milestone_timer = max(0.0, self._milestone_timer - dt)
            if self._milestone_timer <= 0.0:
                self._milestone_text = None

        if self._biome_banner_timer > 0.0:
            self._biome_banner_timer = max(0.0, self._biome_banner_timer - dt)
            if self._biome_banner_timer <= 0.0:
                self._biome_banner_text = None

        if self._current_toast is not None:
            self._toast_timer -= dt
            if self._toast_timer <= 0.0:
                self._current_toast = None

        if self._current_toast is None and self._toast_queue:
            self._current_toast = self._toast_queue.pop(0)
            self._toast_timer = gs.ACHIEVEMENT_POPUP_DURATION

    def queue_achievements(self, unlocked_list: list[dict[str, Any]]) -> None:
        if not unlocked_list:
            return
        self._toast_queue.extend(unlocked_list)
        from src.assets_loader import play_sound
        play_sound("achievement", volume=0.85)

    def trigger_milestone(self, score_value: int) -> None:
        self._milestone_text = f"{t('milestone')} {score_value}!"
        self._milestone_timer = gs.MILESTONE_BANNER_DURATION

    def trigger_biome_banner(self, map_name: str, accent_color: Tuple[int, int, int] = (255, 215, 70)) -> None:
        self._biome_banner_text = f"{t('entering_map')}: {map_name}"
        self._biome_banner_color = accent_color
        self._biome_banner_timer = 2.4

    def _draw_weather(self, screen: pygame.Surface, weather_type: str, color: Tuple[int, int, int]) -> None:
        """Vẽ hiệu ứng thời tiết nhẹ theo từng map từ pool cố định."""
        if weather_type == "none":
            return
        dt_step = 1.0 / 60.0
        w, gy = float(self.width), float(self.ground_y)
        for p in self._weather_pool:
            spd = p[2]
            sz = max(2, int(p[3]))
            if weather_type == "sand":
                p[0] -= 340.0 * spd * dt_step
                p[1] += 28.0 * spd * dt_step
                if p[0] < -12:
                    p[0] = w + 8
                    p[1] = (p[1] + 97.0) % max(1.0, gy)
                pygame.draw.line(screen, color, (int(p[0]), int(p[1])), (int(p[0] + 10 + sz * 2), int(p[1] - 1)), 2)
            elif weather_type == "embers":
                p[0] -= 95.0 * spd * dt_step
                p[1] -= 72.0 * spd * dt_step
                if p[1] < -8 or p[0] < -8:
                    p[0] = (p[0] + w + 137.0) % w
                    p[1] = gy - 4.0
                pygame.draw.circle(screen, color, (int(p[0]), int(p[1])), max(2, sz - 1))
            elif weather_type == "snow":
                p[0] -= 75.0 * spd * dt_step
                p[1] += 88.0 * spd * dt_step
                if p[1] > gy or p[0] < -8:
                    p[0] = (p[0] + w + 173.0) % w
                    p[1] = -4.0
                pygame.draw.circle(screen, color, (int(p[0]), int(p[1])), max(2, sz - 1))
            elif weather_type == "neon_rain":
                p[0] -= 65.0 * spd * dt_step
                p[1] += 420.0 * spd * dt_step
                if p[1] > gy or p[0] < -8:
                    p[0] = (p[0] + w + 191.0) % w
                    p[1] = -10.0
                pygame.draw.line(screen, color, (int(p[0]), int(p[1])), (int(p[0] + 3), int(p[1] - 14)), 2)

    def draw_environment(
        self,
        screen: pygame.Surface,
        bg_index: int = 1,
        shake_offset: Tuple[int, int] = (0, 0),
        map_id: str = "valley",
    ) -> None:
        """Vẽ background 2 lớp parallax + sương tách nền + thời tiết + mặt đường liền mạch theo MapConfig."""
        ox, oy = shake_offset
        cfg = get_map_config(map_id)

        if cfg.bg_far_path:
            far_img = _get_map_layer_image(cfg.bg_far_path, self.width, self.height)
            mid_img = _get_map_layer_image(cfg.bg_mid_path, self.width, self.height)
        else:
            far_img = _get_bg_image(bg_index, self.width, self.height)
            mid_img = None

        if far_img is not None:
            x1 = -int(self.bg_offset) + ox
            screen.blit(far_img, (x1, oy))
            screen.blit(far_img, (x1 + self.width, oy))
            if mid_img is not None:
                mx1 = -int(self.mid_offset) + ox
                screen.blit(mid_img, (mx1, oy))
                screen.blit(mid_img, (mx1 + self.width, oy))
            screen.blit(
                _get_horizon_haze(
                    self.width,
                    self.height,
                    self.ground_y,
                    color=cfg.haze_color,
                    alpha_top=cfg.haze_alpha_top,
                    alpha_bottom=cfg.haze_alpha_bottom,
                ),
                (0, 0),
            )
        else:
            screen.blit(get_gradient_bg(self.width, self.height, bg_index=bg_index), (ox, oy))

        self._draw_weather(screen, cfg.weather_type, cfg.weather_color)

        # Mặt đường liền mạch dùng tile riêng của từng Map
        tile_top = self.ground_y - 20
        tile_h = (self.height - tile_top) + 12
        tile_w = 128
        tiles = _get_ground_tiles(tile_w, tile_h, tile_rel_path=cfg.tile_path)
        if tiles:
            tile = tiles[0]
            start_x = -int(self.ground_offset % tile_w) + ox
            x = start_x
            while x < self.width + tile_w:
                screen.blit(tile, (x, tile_top + oy))
                x += tile_w
            pygame.draw.line(screen, cfg.ground_line_color, (0, tile_top + 2 + oy), (self.width, tile_top + 2 + oy), 2)
        else:
            pygame.draw.rect(screen, cfg.fallback_ground_color, (0, self.ground_y + oy, self.width, self.height - self.ground_y))
            pygame.draw.line(screen, cfg.ground_line_color, (0, self.ground_y + oy), (self.width, self.ground_y + oy), 3)

    def draw_score(
        self,
        screen: pygame.Surface,
        score: int,
        highscore: int,
        coins_run: int = 0,
        combo_mult: int = 1,
        extra_line: Optional[str] = None,
    ) -> None:
        """Vẽ cụm điểm số, kỷ lục, xu và combo góc trên trái."""
        panel = get_hud_bg_surface()
        screen.blit(panel, (16, 14))

        score_txt = self.font.render(f"{t('score')}: {int(score):05d}", True, (255, 255, 255))
        best_txt = self.font_tiny.render(f"{t('best')}: {int(max(highscore, score)):05d}   |   {t('coins_label')}: +{coins_run}", True, (255, 220, 110))
        screen.blit(score_txt, (28, 22))
        screen.blit(best_txt, (28, 52))

        y_cursor = 92
        if combo_mult > 1:
            combo_bg = get_overlay_surface(155, 32, (220, 115, 20, 210))
            screen.blit(combo_bg, (16, y_cursor))
            pygame.draw.rect(screen, (255, 230, 110), (16, y_cursor, 155, 32), 2, border_radius=8)
            ct = self.font_small.render(f"{t('combo')} x{combo_mult}", True, (255, 255, 255))
            screen.blit(ct, (26, y_cursor + 3))
            y_cursor += 38

        if extra_line:
            extra_bg = get_overlay_surface(230, 32, (20, 28, 52, 185))
            screen.blit(extra_bg, (16, y_cursor))
            et = self.font_small.render(extra_line, True, (255, 235, 160))
            screen.blit(et, (26, y_cursor + 4))

    def draw_pause_button(self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None) -> None:
        r = self.pause_btn_rect
        hovered = mouse_pos is not None and r.collidepoint(mouse_pos)
        bg = get_overlay_surface(r.width, r.height, (25, 35, 60, 205 if hovered else 155))
        screen.blit(bg, r.topleft)
        border_col = (255, 215, 70) if hovered else (220, 230, 255)
        pygame.draw.rect(screen, border_col, r, 2, border_radius=10)
        # Vẽ ký hiệu || rõ nét
        pygame.draw.rect(screen, (255, 255, 255), (r.x + 15, r.y + 13, 6, 22), border_radius=2)
        pygame.draw.rect(screen, (255, 255, 255), (r.x + 27, r.y + 13, 6, 22), border_radius=2)

    def is_pause_button_clicked(self, pos: Tuple[int, int]) -> bool:
        return self.pause_btn_rect.collidepoint(pos)

    def draw_buffs(
        self,
        screen: pygame.Surface,
        shield_timer: float = 0.0,
        speed_timer: float = 0.0,
        x2_timer: float = 0.0,
        sword_charges: int = 0,
        magnet_timer: float = 0.0,
        slowmo_timer: float = 0.0,
        double_jump_timer: float = 0.0,
        origin_x: int = 290,
        origin_y: int = 18,
    ) -> None:
        """Vẽ thanh tiến độ tất cả các buff đang kích hoạt (tự động xuống dòng gọn, không đè nút Pause)."""
        x = origin_x
        y = origin_y
        bar_w, bar_h = 104, 20
        slot_w = bar_w + 76
        max_x = self.width - 90

        buffs = [
            ("shield", shield_timer, gs.SHIELD_BUFF_DURATION, (60, 205, 255)),
            ("speed", speed_timer, gs.SPEED_BUFF_DURATION, (255, 120, 50)),
            ("x2", x2_timer, gs.X2_BUFF_DURATION, (185, 95, 255)),
            ("magnet", magnet_timer, gs.MAGNET_BUFF_DURATION, (255, 195, 55)),
            ("slowmo", slowmo_timer, gs.SLOWMO_BUFF_DURATION, (95, 220, 255)),
            ("double_jump", double_jump_timer, gs.DOUBLE_JUMP_BUFF_DURATION, (115, 245, 205)),
        ]
        for key, remaining, max_dur, color in buffs:
            if remaining <= 0.0:
                continue
            if x + slot_w > max_x:
                x = origin_x
                y += 30
            ratio = max(0.0, min(1.0, remaining / max(0.1, max_dur)))
            icon = _get_small_icon(key, (22, 22))
            if icon is not None:
                screen.blit(icon, (x, y - 1))
            bx = x + 26
            pygame.draw.rect(screen, (25, 28, 42), (bx, y + 2, bar_w, bar_h - 4), border_radius=6)
            fill_w = max(4, int(bar_w * ratio))
            pygame.draw.rect(screen, color, (bx, y + 2, fill_w, bar_h - 4), border_radius=6)
            pygame.draw.rect(screen, (240, 240, 255), (bx, y + 2, bar_w, bar_h - 4), 1, border_radius=6)
            sec_txt = self.font_tiny.render(f"{remaining:.1f}s", True, (255, 255, 255))
            screen.blit(sec_txt, (bx + bar_w + 5, y))
            x += slot_w

        if sword_charges > 0:
            if x + 150 > max_x:
                x = origin_x
                y += 30
            icon = _get_small_icon("sword", (24, 24))
            badge_bg = get_overlay_surface(146, 28, (25, 32, 54, 195))
            screen.blit(badge_bg, (x, y - 4))
            pygame.draw.rect(screen, (255, 215, 80), (x, y - 4, 146, 28), 2, border_radius=8)
            if icon is not None:
                screen.blit(icon, (x + 6, y - 2))
            st = self.font_tiny.render(f"{t('sword_ready')} x{sword_charges}", True, (255, 235, 130))
            screen.blit(st, (x + 34, y + 1))

    def draw_slowmo_overlay(self, screen: pygame.Surface) -> None:
        """Viền sáng xanh thời gian nhẹ khi kích hoạt Đồng Hồ Làm Chậm."""
        pygame.draw.rect(screen, (85, 225, 255), (0, 0, self.width, self.height), 6)

    def draw_milestone_and_toasts(self, screen: pygame.Surface) -> None:
        if self._biome_banner_text:
            txt = self.font_medium.render(self._biome_banner_text, True, self._biome_banner_color)
            bg = get_overlay_surface(txt.get_width() + 52, 50, (16, 20, 40, 220))
            bx = self.width // 2 - bg.get_width() // 2
            by = 142
            screen.blit(bg, (bx, by))
            pygame.draw.rect(screen, self._biome_banner_color, (bx, by, bg.get_width(), 50), 2, border_radius=12)
            screen.blit(txt, (self.width // 2 - txt.get_width() // 2, by + 8))

        if self._milestone_text:
            txt = self.font_medium.render(self._milestone_text, True, (255, 230, 80))
            bg = get_overlay_surface(txt.get_width() + 44, 48, (20, 22, 42, 200))
            bx = self.width // 2 - bg.get_width() // 2
            by = 86
            screen.blit(bg, (bx, by))
            pygame.draw.rect(screen, (255, 215, 70), (bx, by, bg.get_width(), 48), 2, border_radius=12)
            screen.blit(txt, (self.width // 2 - txt.get_width() // 2, by + 7))

        if self._current_toast is not None:
            w, h = 410, 74
            x = self.width // 2 - w // 2
            y = 18
            screen.blit(get_overlay_surface(w, h, (18, 28, 48, 235)), (x, y))
            col = self._current_toast.get("color", (255, 215, 70))
            pygame.draw.rect(screen, col, (x, y, w, h), 3, border_radius=12)
            # Huy hiệu tròn
            pygame.draw.circle(screen, col, (x + 38, y + h // 2), 24)
            badge = self.font_tiny.render(str(self._current_toast.get("badge", "*")), True, (18, 20, 32))
            screen.blit(badge, badge.get_rect(center=(x + 38, y + h // 2)))
            header = self.font_tiny.render(t("ach_banner"), True, col)
            name = self.font_small.render(str(self._current_toast.get("name", "")), True, (255, 255, 255))
            screen.blit(header, (x + 74, y + 10))
            screen.blit(name, (x + 74, y + 34))

    def draw_countdown(self, screen: pygame.Surface, remaining: float) -> None:
        """Vẽ đếm ngược 3 - 2 - 1 - CHẠY! rõ nét ở giữa màn hình."""
        screen.blit(get_overlay_surface(self.width, self.height, (10, 12, 24, 115)), (0, 0))
        if remaining > 1.6:
            label, col = "3", (255, 110, 90)
        elif remaining > 0.9:
            label, col = "2", (255, 200, 70)
        elif remaining > 0.25:
            label, col = "1", (100, 225, 120)
        else:
            label, col = t("go"), (80, 230, 255)
        big = get_cached_font("vn", 92, bold=True)
        shadow = big.render(label, True, (10, 10, 20))
        txt = big.render(label, True, col)
        cx, cy = self.width // 2, self.height // 2
        screen.blit(shadow, shadow.get_rect(center=(cx + 4, cy + 4)))
        screen.blit(txt, txt.get_rect(center=(cx, cy)))

    def draw_tutorial_overlay(self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None) -> None:
        """Hướng dẫn nhanh hiển thị 1 lần đầu tiên cho người chơi mới."""
        screen.blit(get_overlay_surface(self.width, self.height, (10, 14, 28, 205)), (0, 0))
        card = pygame.Rect(self.width // 2 - 390, self.height // 2 - 210, 780, 430)
        pygame.draw.rect(screen, (26, 32, 54), card, border_radius=18)
        pygame.draw.rect(screen, (255, 215, 70), card, 3, border_radius=18)

        title = self.font_medium.render(t("tutorial_title"), True, (255, 215, 70))
        screen.blit(title, title.get_rect(center=(card.centerx, card.y + 46)))

        lines = [
            t("info_controls"),
            t("info_pvp"),
            "",
            t("item_coin_desc"),
            t("item_shield_desc"),
            t("item_speed_desc"),
            t("item_x2_desc"),
            t("item_sword_desc"),
        ]
        y = card.y + 92
        for line in lines:
            if not line:
                y += 10
                continue
            surf = self.font_tiny.render(line, True, (235, 240, 255))
            screen.blit(surf, (card.x + 36, y))
            y += 30

        btn = self.tutorial_btn_rect
        hov = mouse_pos is not None and btn.collidepoint(mouse_pos)
        pygame.draw.rect(screen, (60, 195, 110) if hov else (40, 155, 90), btn, border_radius=12)
        pygame.draw.rect(screen, (255, 255, 255), btn, 2, border_radius=12)
        bt = self.font.render(t("tutorial_btn"), True, (255, 255, 255))
        screen.blit(bt, bt.get_rect(center=btn.center))

    def draw_pause_menu(self, screen: pygame.Surface, mouse_pos: Optional[Tuple[int, int]] = None) -> None:
        """Màn hình Tạm Dừng chuẩn thực tế: có Quick Settings chỉnh Nhạc/SFX/Cảm ứng/Fullscreen ngay trong trận."""
        from src.display_manager import get_display_manager
        from src.paths import is_web
        from src.storage import get_settings

        s = get_settings()
        dm = get_display_manager()

        screen.blit(get_overlay_surface(self.width, self.height, (10, 12, 24, 190)), (0, 0))
        card = self.pause_card
        pygame.draw.rect(screen, (24, 30, 52), card, border_radius=18)
        pygame.draw.rect(screen, (255, 215, 70), card, 3, border_radius=18)

        title = self.font_medium.render(t("paused"), True, (255, 220, 90))
        screen.blit(title, title.get_rect(center=(card.centerx, card.y + 38)))

        # Khung Cài đặt nhanh
        qs_box = pygame.Rect(card.x + 26, card.y + 68, card.width - 52, 218)
        pygame.draw.rect(screen, (32, 40, 68), qs_box, border_radius=12)
        pygame.draw.rect(screen, (90, 108, 155), qs_box, 1, border_radius=12)
        qs_lbl = self.font_tiny.render(t("quick_settings"), True, (175, 195, 235))
        screen.blit(qs_lbl, (qs_box.x + 14, qs_box.y + 8))

        def _draw_mini_btn(rect: pygame.Rect, text: str, active: bool = False, color=(55, 70, 110)) -> None:
            hov = mouse_pos is not None and rect.collidepoint(mouse_pos)
            base = (45, 155, 95) if active else color
            fill = tuple(min(255, c + 28) for c in base) if hov else base
            pygame.draw.rect(screen, fill, rect, border_radius=7)
            pygame.draw.rect(screen, (235, 240, 255) if hov else (130, 145, 185), rect, 1, border_radius=7)
            ts = self.font_tiny.render(text, True, (255, 255, 255))
            screen.blit(ts, ts.get_rect(center=rect.center))

        # Hàng 1: Nhạc nền + âm lượng
        r_mt = self.pause_setting_rects["music_toggle"]
        r_mm = self.pause_setting_rects["music_minus"]
        r_mp = self.pause_setting_rects["music_plus"]
        screen.blit(self.font_small.render(t("set_music"), True, (235, 240, 255)), (qs_box.x + 16, r_mt.y + 4))
        _draw_mini_btn(r_mt, t("on") if s.music_enabled else t("off"), active=s.music_enabled, color=(135, 55, 65))
        _draw_mini_btn(r_mm, "-")
        vol_m = self.font_tiny.render(f"{int(round(s.music_volume * 100))}%", True, (255, 225, 110))
        screen.blit(vol_m, vol_m.get_rect(center=((r_mm.right + r_mp.left) // 2, r_mt.centery)))
        _draw_mini_btn(r_mp, "+")

        # Hàng 2: SFX + âm lượng
        r_st = self.pause_setting_rects["sfx_toggle"]
        r_sm = self.pause_setting_rects["sfx_minus"]
        r_sp = self.pause_setting_rects["sfx_plus"]
        screen.blit(self.font_small.render(t("set_sfx"), True, (235, 240, 255)), (qs_box.x + 16, r_st.y + 4))
        _draw_mini_btn(r_st, t("on") if s.sound_enabled else t("off"), active=s.sound_enabled, color=(135, 55, 65))
        _draw_mini_btn(r_sm, "-")
        vol_s = self.font_tiny.render(f"{int(round(s.sfx_volume * 100))}%", True, (255, 225, 110))
        screen.blit(vol_s, vol_s.get_rect(center=((r_sm.right + r_sp.left) // 2, r_st.centery)))
        _draw_mini_btn(r_sp, "+")

        # Hàng 3: Nút cảm ứng
        r_tc = self.pause_setting_rects["touch_cycle"]
        screen.blit(self.font_small.render(t("set_touch"), True, (235, 240, 255)), (qs_box.x + 16, r_tc.y + 4))
        _draw_mini_btn(r_tc, t(s.touch_controls), active=(s.touch_controls == "on"))

        # Hàng 4: Toàn màn hình (PC)
        if not is_web():
            r_fs = self.pause_setting_rects["fullscreen_toggle"]
            screen.blit(self.font_small.render(t("set_fullscreen"), True, (235, 240, 255)), (qs_box.x + 16, r_fs.y + 4))
            _draw_mini_btn(r_fs, t("on") if dm.is_fullscreen else t("off"), active=dm.is_fullscreen)

        # 3 nút hành động chính
        labels = [
            ("resume", t("resume"), (45, 165, 95)),
            ("restart", t("restart"), (55, 130, 210)),
            ("menu", t("main_menu"), (175, 65, 75)),
        ]
        for key, label, col in labels:
            rect = self.pause_buttons[key]
            hov = mouse_pos is not None and rect.collidepoint(mouse_pos)
            fill = tuple(min(255, c + 30) for c in col) if hov else col
            pygame.draw.rect(screen, fill, rect, border_radius=12)
            pygame.draw.rect(screen, (255, 255, 255), rect, 2 if hov else 1, border_radius=12)
            txt = self.font.render(label, True, (255, 255, 255))
            screen.blit(txt, txt.get_rect(center=rect.center))

    def hit_test_pause(self, pos: Tuple[int, int]) -> Optional[str]:
        """Xử lý cả nút Quick Settings (áp dụng tức thì) lẫn nút Resume/Restart/Menu."""
        from src.assets_loader import play_sound, update_music_volume
        from src.display_manager import get_display_manager
        from src.paths import is_web
        from src.storage import get_settings

        s = get_settings()
        r = self.pause_setting_rects
        if r["music_toggle"].collidepoint(pos):
            s.music_enabled = not s.music_enabled
            s.save()
            update_music_volume()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if r["music_minus"].collidepoint(pos):
            s.music_volume = round(max(0.0, s.music_volume - 0.1), 1)
            s.save()
            update_music_volume()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if r["music_plus"].collidepoint(pos):
            s.music_volume = round(min(1.0, s.music_volume + 0.1), 1)
            s.save()
            update_music_volume()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if r["sfx_toggle"].collidepoint(pos):
            s.sound_enabled = not s.sound_enabled
            s.save()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if r["sfx_minus"].collidepoint(pos):
            s.sfx_volume = round(max(0.0, s.sfx_volume - 0.1), 1)
            s.save()
            play_sound("menu_click", volume=0.7)
            return "setting_changed"
        if r["sfx_plus"].collidepoint(pos):
            s.sfx_volume = round(min(1.0, s.sfx_volume + 0.1), 1)
            s.save()
            play_sound("menu_click", volume=0.7)
            return "setting_changed"
        if r["touch_cycle"].collidepoint(pos):
            opts = ["auto", "on", "off"]
            s.touch_controls = opts[(opts.index(s.touch_controls) + 1) % len(opts)]
            s.save()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"
        if not is_web() and r["fullscreen_toggle"].collidepoint(pos):
            get_display_manager().toggle_fullscreen()
            play_sound("menu_click", volume=0.6)
            return "setting_changed"

        for key, rect in self.pause_buttons.items():
            if rect.collidepoint(pos):
                return key
        return None

    def draw_game_over(
        self,
        screen: pygame.Surface,
        score: int,
        highscore: int,
        is_new_record: bool = False,
        title_text: Optional[str] = None,
        title_color: Tuple[int, int, int] = GO_DANGER,
        stats_rows: Optional[list[Tuple[str, str]]] = None,
        mouse_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        """Màn hình Kết thúc trận đấu chuyên nghiệp với bảng thống kê & nút bấm rõ ràng."""
        screen.blit(get_overlay_surface(self.width, self.height, (10, 12, 24, 195)), (0, 0))
        card = pygame.Rect(self.width // 2 - 260, self.height // 2 - 210, 520, 420)
        pygame.draw.rect(screen, (24, 30, 50), card, border_radius=18)
        pygame.draw.rect(screen, (255, 215, 70) if is_new_record else (120, 145, 200), card, 3, border_radius=18)

        header = title_text or t("game_over")
        t_surf = self.font_medium.render(header, True, title_color)
        screen.blit(t_surf, t_surf.get_rect(center=(card.centerx, card.y + 48)))

        if is_new_record and score > 0:
            # Không dùng ký tự ★ Unicode gây ô vuông trên font_vn.ttf — dùng khung huy hiệu vàng sạch đẹp
            badge = self.font_small.render(f"-- {t('new_record')} --", True, GO_RED)
            br = badge.get_rect(center=(card.centerx, card.y + 88))
            pygame.draw.rect(screen, (60, 48, 18), br.inflate(24, 10), border_radius=10)
            pygame.draw.rect(screen, GO_RED, br.inflate(24, 10), 2, border_radius=10)
            screen.blit(badge, br)

        rows = stats_rows or [
            (t("score"), str(int(score))),
            (t("best"), str(int(max(highscore, score)))),
        ]
        y = card.y + 124
        for label, value in rows:
            pygame.draw.rect(screen, (34, 42, 68), (card.x + 36, y, card.width - 72, 36), border_radius=8)
            ls = self.font_small.render(label, True, (205, 215, 235))
            vs = self.font_small.render(value, True, (255, 225, 110))
            screen.blit(ls, (card.x + 52, y + 6))
            screen.blit(vs, (card.right - 52 - vs.get_width(), y + 6))
            y += 44

        # Nút Chơi lại & Menu chính
        for key, label, col in [
            ("restart", f"{t('restart')} (R)", (45, 165, 95)),
            ("menu", f"{t('main_menu')} (ESC)", (175, 65, 75)),
        ]:
            rect = self.gameover_buttons[key]
            hov = mouse_pos is not None and rect.collidepoint(mouse_pos)
            fill = tuple(min(255, c + 30) for c in col) if hov else col
            pygame.draw.rect(screen, fill, rect, border_radius=12)
            pygame.draw.rect(screen, (255, 255, 255), rect, 2 if hov else 1, border_radius=12)
            bt = self.font_small.render(label, True, (255, 255, 255))
            screen.blit(bt, bt.get_rect(center=rect.center))

    def hit_test_gameover(self, pos: Tuple[int, int]) -> Optional[str]:
        for key, rect in self.gameover_buttons.items():
            if rect.collidepoint(pos):
                return key
        return None
