"""
Touch Controls - Hệ thống điều khiển cảm ứng đa chạm chuẩn cho Mobile / Web / Tablet.
Ánh xạ tọa độ chuẩn qua DisplayManager 1280x720; hỗ trợ DUCK, JUMP và SWORD.
"""
from __future__ import annotations

from typing import Optional, Tuple

import pygame

from config.settings import SCREEN_HEIGHT, SCREEN_WIDTH
from src.core.display import get_display_manager
from src.core.i18n import t
from src.core.paths import is_web
from src.core.storage import get_settings
from src.core.utils import get_cached_font


class TouchButton:
    """Nút ảo trên màn hình theo dõi riêng từng finger_id (hoặc chuột trái)."""

    def __init__(self, rect: pygame.Rect, label_key: str, base_color: Tuple[int, int, int]) -> None:
        self.rect = rect
        self.label_key = label_key
        self.base_color = base_color
        self.active_pointers: set[int | str] = set()
        self.visible: bool = True

    @property
    def is_pressed(self) -> bool:
        return bool(self.active_pointers)

    def press(self, pointer_id: int | str) -> bool:
        was = self.is_pressed
        self.active_pointers.add(pointer_id)
        return not was

    def release(self, pointer_id: int | str) -> bool:
        if pointer_id in self.active_pointers:
            self.active_pointers.discard(pointer_id)
            return not self.is_pressed
        return False

    def clear(self) -> None:
        self.active_pointers.clear()

    def draw(self, screen: pygame.Surface, badge_text: Optional[str] = None) -> None:
        if not self.visible:
            return
        alpha = 185 if self.is_pressed else 105
        surf = pygame.Surface((self.rect.width, self.rect.height), pygame.SRCALPHA)
        r, g, b = self.base_color
        fill = (
            (min(255, r + 40), min(255, g + 40), min(255, b + 40), alpha)
            if self.is_pressed
            else (r, g, b, alpha)
        )
        pygame.draw.rect(surf, fill, surf.get_rect(), border_radius=18)
        pygame.draw.rect(
            surf, (255, 255, 255, 210 if self.is_pressed else 140), surf.get_rect(), 3, border_radius=18
        )
        screen.blit(surf, self.rect.topleft)

        font = get_cached_font("vn", 22, bold=True)
        label = badge_text if badge_text is not None else t(self.label_key)
        txt = font.render(label, True, (255, 255, 255))
        screen.blit(txt, txt.get_rect(center=self.rect.center))


class TouchControlsOverlay:
    """Bộ nút cảm ứng cho chế độ 1 người chơi (Classic, Endless, Time Attack, PVE)."""

    def __init__(self, show_sword: bool = True) -> None:
        self.show_sword = show_sword
        self.duck_btn = TouchButton(pygame.Rect(32, SCREEN_HEIGHT - 128, 155, 96), "touch_duck", (45, 130, 215))
        self.jump_btn = TouchButton(
            pygame.Rect(SCREEN_WIDTH - 187, SCREEN_HEIGHT - 128, 155, 96), "touch_jump", (50, 175, 95)
        )
        self.sword_btn = TouchButton(
            pygame.Rect(SCREEN_WIDTH - 187, SCREEN_HEIGHT - 232, 155, 82), "touch_sword", (225, 145, 35)
        )
        self.sword_btn.visible = False
        self.skill_btn = TouchButton(
            pygame.Rect(32, SCREEN_HEIGHT - 232, 155, 82), "touch_skill", (175, 75, 235)
        )
        self.skill_btn.visible = False

        self.jump_just_pressed = False
        self.jump_just_released = False
        self.duck_state_changed = False
        self.sword_just_pressed = False
        self.skill_just_pressed = False

    def is_enabled(self) -> bool:
        mode = get_settings().touch_controls
        if mode == "on":
            return True
        if mode == "off":
            return False
        return is_web() or get_display_manager().touch_detected

    def reset_frame_flags(self) -> None:
        self.jump_just_pressed = False
        self.jump_just_released = False
        self.duck_state_changed = False
        self.sword_just_pressed = False
        self.skill_just_pressed = False

    def clear_all(self) -> None:
        self.duck_btn.clear()
        self.jump_btn.clear()
        self.sword_btn.clear()
        self.skill_btn.clear()
        self.reset_frame_flags()

    @property
    def is_ducking(self) -> bool:
        return self.duck_btn.is_pressed

    @property
    def is_jumping_held(self) -> bool:
        return self.jump_btn.is_pressed

    def handle_event(self, event: pygame.event.Event, sword_charges: int = 0, skill_ready: bool = False) -> bool:
        self.sword_btn.visible = self.show_sword and sword_charges > 0
        self.skill_btn.visible = skill_ready
        dm = get_display_manager()

        if event.type == pygame.FINGERDOWN:
            pos = dm.finger_to_virtual(event.x, event.y)
            return self._handle_pointer_down(event.finger_id, pos)
        if event.type == pygame.FINGERUP:
            return self._handle_pointer_up(event.finger_id)

        if self.is_enabled():
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = dm.window_to_virtual(event.pos)
                return self._handle_pointer_down("mouse_1", pos)
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                return self._handle_pointer_up("mouse_1")

        return False

    def _handle_pointer_down(self, pointer_id: int | str, pos: Tuple[int, int]) -> bool:
        if self.skill_btn.visible and self.skill_btn.rect.collidepoint(pos):
            if self.skill_btn.press(pointer_id):
                self.skill_just_pressed = True
            return True
        if self.sword_btn.visible and self.sword_btn.rect.collidepoint(pos):
            if self.sword_btn.press(pointer_id):
                self.sword_just_pressed = True
            return True
        if self.jump_btn.rect.collidepoint(pos):
            if self.jump_btn.press(pointer_id):
                self.jump_just_pressed = True
            return True
        if self.duck_btn.rect.collidepoint(pos):
            if self.duck_btn.press(pointer_id):
                self.duck_state_changed = True
            return True

        if pointer_id != "mouse_1" and pos[1] > 90:
            if pos[0] < SCREEN_WIDTH // 2:
                if self.duck_btn.press(pointer_id):
                    self.duck_state_changed = True
            else:
                if self.jump_btn.press(pointer_id):
                    self.jump_just_pressed = True
            return True
        return False

    def _handle_pointer_up(self, pointer_id: int | str) -> bool:
        handled = False
        if self.jump_btn.release(pointer_id):
            self.jump_just_released = True
            handled = True
        if self.duck_btn.release(pointer_id):
            self.duck_state_changed = True
            handled = True
        if self.sword_btn.release(pointer_id):
            handled = True
        if self.skill_btn.release(pointer_id):
            handled = True
        return handled

    def draw(self, screen: pygame.Surface, sword_charges: int = 0, skill_ready: bool = False) -> None:
        if not self.is_enabled():
            return
        self.sword_btn.visible = self.show_sword and sword_charges > 0
        self.skill_btn.visible = skill_ready
        self.duck_btn.draw(screen)
        self.jump_btn.draw(screen)
        if self.sword_btn.visible:
            self.sword_btn.draw(screen, badge_text=f"{t('touch_sword')} x{sword_charges}")
        if self.skill_btn.visible:
            self.skill_btn.draw(screen, badge_text=t("touch_skill"))


class PlatformerTouchOverlay:
    """Bộ điều khiển cảm ứng đa chạm chuẩn Mario Platformer:
    - Trái: Cụm D-Pad 4 hướng (← → ↑ ↓) hỗ trợ trượt ngón tay liền mạch (FINGERMOTION).
    - Phải: Nút NHẢY (lớn), KIẾM và SKILL.
    """

    def __init__(self, show_sword: bool = True) -> None:
        self.show_sword = show_sword
        # Cụm D-Pad góc trái dưới
        self.left_btn = TouchButton(pygame.Rect(24, SCREEN_HEIGHT - 134, 78, 72), "touch_left", (48, 128, 212))
        self.right_btn = TouchButton(pygame.Rect(184, SCREEN_HEIGHT - 134, 78, 72), "touch_right", (48, 128, 212))
        self.up_btn = TouchButton(pygame.Rect(104, SCREEN_HEIGHT - 208, 78, 72), "touch_up", (56, 152, 225))
        self.down_btn = TouchButton(pygame.Rect(104, SCREEN_HEIGHT - 96, 78, 68), "touch_down", (42, 108, 186))
        self._dpad_buttons = (self.left_btn, self.right_btn, self.up_btn, self.down_btn)
        self._dpad_zone = pygame.Rect(12, SCREEN_HEIGHT - 224, 268, 212)

        # Cụm hành động góc phải dưới
        self.jump_btn = TouchButton(
            pygame.Rect(SCREEN_WIDTH - 168, SCREEN_HEIGHT - 132, 140, 100), "touch_jump", (50, 180, 96)
        )
        self.sword_btn = TouchButton(
            pygame.Rect(SCREEN_WIDTH - 318, SCREEN_HEIGHT - 122, 134, 86), "touch_sword", (225, 145, 35)
        )
        self.sword_btn.visible = False
        self.skill_btn = TouchButton(
            pygame.Rect(SCREEN_WIDTH - 168, SCREEN_HEIGHT - 236, 140, 84), "touch_skill", (175, 75, 235)
        )
        self.skill_btn.visible = False

        self.jump_just_pressed = False
        self.jump_just_released = False
        self.down_just_pressed = False
        self.sword_just_pressed = False
        self.skill_just_pressed = False

    def is_enabled(self) -> bool:
        mode = get_settings().touch_controls
        if mode == "on":
            return True
        if mode == "off":
            return False
        return is_web() or get_display_manager().touch_detected

    def reset_frame_flags(self) -> None:
        self.jump_just_pressed = False
        self.jump_just_released = False
        self.down_just_pressed = False
        self.sword_just_pressed = False
        self.skill_just_pressed = False

    def clear_all(self) -> None:
        for b in (*self._dpad_buttons, self.jump_btn, self.sword_btn, self.skill_btn):
            b.clear()
        self.reset_frame_flags()

    @property
    def is_left(self) -> bool:
        return self.left_btn.is_pressed

    @property
    def is_right(self) -> bool:
        return self.right_btn.is_pressed

    @property
    def is_up(self) -> bool:
        return self.up_btn.is_pressed

    @property
    def is_down(self) -> bool:
        return self.down_btn.is_pressed

    @property
    def is_jumping_held(self) -> bool:
        return self.jump_btn.is_pressed

    def handle_event(self, event: pygame.event.Event, sword_charges: int = 0, skill_ready: bool = False) -> bool:
        self.sword_btn.visible = self.show_sword and sword_charges > 0
        self.skill_btn.visible = skill_ready
        dm = get_display_manager()

        if event.type == pygame.FINGERDOWN:
            pos = dm.finger_to_virtual(event.x, event.y)
            return self._handle_pointer_down(event.finger_id, pos)
        if event.type == pygame.FINGERMOTION:
            pos = dm.finger_to_virtual(event.x, event.y)
            return self._handle_dpad_slide(event.finger_id, pos)
        if event.type == pygame.FINGERUP:
            return self._handle_pointer_up(event.finger_id)

        if self.is_enabled():
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = dm.window_to_virtual(event.pos)
                return self._handle_pointer_down("mouse_1", pos)
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                return self._handle_pointer_up("mouse_1")
        return False

    def _handle_dpad_slide(self, pointer_id: int | str, pos: Tuple[int, int]) -> bool:
        if not self._dpad_zone.collidepoint(pos):
            return False
        any_dpad = any(pointer_id in b.active_pointers for b in self._dpad_buttons)
        if not any_dpad:
            return False
        for b in self._dpad_buttons:
            b.release(pointer_id)
        for b in self._dpad_buttons:
            if b.rect.collidepoint(pos):
                if b.press(pointer_id) and b is self.down_btn:
                    self.down_just_pressed = True
                return True
        return True

    def _handle_pointer_down(self, pointer_id: int | str, pos: Tuple[int, int]) -> bool:
        if self.skill_btn.visible and self.skill_btn.rect.collidepoint(pos):
            if self.skill_btn.press(pointer_id):
                self.skill_just_pressed = True
            return True
        if self.sword_btn.visible and self.sword_btn.rect.collidepoint(pos):
            if self.sword_btn.press(pointer_id):
                self.sword_just_pressed = True
            return True
        if self.jump_btn.rect.collidepoint(pos):
            if self.jump_btn.press(pointer_id):
                self.jump_just_pressed = True
            return True
        for b in self._dpad_buttons:
            if b.rect.collidepoint(pos):
                if b.press(pointer_id) and b is self.down_btn:
                    self.down_just_pressed = True
                return True
        return False

    def _handle_pointer_up(self, pointer_id: int | str) -> bool:
        handled = False
        if self.jump_btn.release(pointer_id):
            self.jump_just_released = True
            handled = True
        for b in (*self._dpad_buttons, self.sword_btn, self.skill_btn):
            if b.release(pointer_id):
                handled = True
        return handled

    def draw(self, screen: pygame.Surface, sword_charges: int = 0, skill_ready: bool = False) -> None:
        if not self.is_enabled():
            return
        self.sword_btn.visible = self.show_sword and sword_charges > 0
        self.skill_btn.visible = skill_ready
        for b in self._dpad_buttons:
            b.draw(screen)
        self.jump_btn.draw(screen)
        if self.sword_btn.visible:
            self.sword_btn.draw(screen, badge_text=f"{t('touch_sword')} x{sword_charges}")
        if self.skill_btn.visible:
            self.skill_btn.draw(screen, badge_text=t("touch_skill"))
