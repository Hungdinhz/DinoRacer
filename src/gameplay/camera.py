"""
Camera2D - Hệ thống Camera 2D chuẩn Platformer (Super Mario World / Celeste):
- Horizontal deadzone chống rung khi nhích nhẹ
- Directional lookahead mượt về phía nhân vật đang nhìn/chạy (+130px)
- Vertical ground-lock chống lắc dọc trên cú nhảy thường, nhưng pan mượt khi leo thang / lên tầng cao / vào phòng ngầm
- Clamp chuẩn trong biên phòng (RoomBounds), chế độ khóa Đấu Trường Boss & chế độ Auto-Scroll rượt đuổi
"""
from __future__ import annotations

import random

import config.settings as gs


class Camera2D:
    """Camera mượt theo tọa độ Thế giới (world_x, world_y) cho Mario Platformer."""

    def __init__(
        self,
        view_w: int = gs.SCREEN_WIDTH,
        view_h: int = gs.SCREEN_HEIGHT,
        world_w: int = gs.SCREEN_WIDTH,
        world_h: int = gs.SCREEN_HEIGHT,
    ) -> None:
        self.view_w = int(view_w)
        self.view_h = int(view_h)
        self.world_w = max(self.view_w, int(world_w))
        self.world_h = max(self.view_h, int(world_h))

        self.x: float = 0.0
        self.y: float = float(max(0, self.world_h - self.view_h))
        self._lookahead_x: float = 110.0
        self._anchor_y: float = self.y
        self.locked_bounds: tuple[float, float, float, float] | None = None
        self.auto_scroll_speed: float = 0.0
        self.min_scroll_x: float = 0.0

    def set_bounds(self, world_w: int, world_h: int, auto_scroll_speed: float = 0.0) -> None:
        self.world_w = max(self.view_w, int(world_w))
        self.world_h = max(self.view_h, int(world_h))
        self.auto_scroll_speed = max(0.0, float(auto_scroll_speed))
        self.min_scroll_x = 0.0
        self.locked_bounds = None

    def snap_to(self, target_x: float, target_y: float, facing: int = 1) -> None:
        self._lookahead_x = 110.0 * (1 if facing >= 0 else -1)
        desired_x = target_x - self.view_w * 0.42 + self._lookahead_x
        desired_y = target_y - self.view_h * 0.64
        self.x = self._clamp_x(desired_x)
        self.y = self._clamp_y(desired_y)
        self._anchor_y = self.y

    def _clamp_x(self, val: float) -> float:
        if self.locked_bounds is not None:
            min_x, max_x, _, _ = self.locked_bounds
            return max(min_x, min(max_x, val))
        hi = max(0.0, float(self.world_w - self.view_w))
        lo = min(self.min_scroll_x, hi)
        return max(lo, min(hi, val))

    def _clamp_y(self, val: float) -> float:
        if self.locked_bounds is not None:
            _, _, min_y, max_y = self.locked_bounds
            return max(min_y, min(max_y, val))
        hi = max(0.0, float(self.world_h - self.view_h))
        return max(0.0, min(hi, val))

    def update(
        self,
        target_x: float,
        target_y: float,
        facing: int,
        on_ground: bool,
        is_climbing: bool,
        dt: float,
    ) -> None:
        dt = max(0.0, min(dt, gs.MAX_DT))

        # Chế độ Auto-Scroll (turbo_run): Camera tiến dần từ từ tạo áp lực rượt đuổi kiểu tàu bay Mario!
        if self.auto_scroll_speed > 0.0:
            self.min_scroll_x = min(
                float(max(0, self.world_w - self.view_w)),
                self.min_scroll_x + self.auto_scroll_speed * dt,
            )

        # Lookahead mượt theo hướng mặt nhân vật
        desired_la = 125.0 * (1 if facing >= 0 else -1)
        self._lookahead_x += (desired_la - self._lookahead_x) * min(1.0, dt * 4.2)

        # Horizontal Deadzone (48px quanh điểm ngọt 42% màn hình)
        screen_tx = target_x - self.x
        sweet_x = self.view_w * 0.42 - self._lookahead_x * 0.35
        desired_x = self.x
        if screen_tx > sweet_x + 48.0:
            desired_x = target_x - (sweet_x + 48.0)
        elif screen_tx < sweet_x - 48.0:
            desired_x = target_x - (sweet_x - 48.0)

        desired_x = self._clamp_x(desired_x)
        self.x += (desired_x - self.x) * min(1.0, dt * 7.5)
        self.x = self._clamp_x(self.x)

        # Vertical Ground-Lock: cập nhật anchor khi chạm đất/leo thang, hoặc khi nhảy quá cao/rơi quá thấp!
        target_cam_y = self._clamp_y(target_y - self.view_h * 0.62)
        if on_ground or is_climbing or abs(target_cam_y - self._anchor_y) > 155.0:
            self._anchor_y = target_cam_y
        self.y += (self._anchor_y - self.y) * min(1.0, dt * 6.0)
        self.y = self._clamp_y(self.y)

    def get_offset(self, shake_timer: float = 0.0) -> tuple[int, int]:
        if shake_timer > 0.0:
            return (
                int(round(self.x)) + random.randint(-5, 5),
                int(round(self.y)) + random.randint(-4, 4),
            )
        return int(round(self.x)), int(round(self.y))
