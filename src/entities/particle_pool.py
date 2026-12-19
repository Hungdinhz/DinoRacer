"""
Zero-Allocation Fixed-Capacity ParticlePool for smooth 60FPS on laptop iGPU.
Pre-allocates fixed slot arrays once; emit/update/draw never allocate new objects per frame!
- 256 sparkle/burst particles
- 96 footstep/landing dust particles
- 64 brick debris chunks
- 32 floating text slots
"""
from __future__ import annotations

import random
import pygame

from src.core.utils import get_cached_font


class ParticlePool:
    """Fixed-capacity ring-buffer object pool for particles, dust, brick debris & floating text."""

    __slots__ = (
        "max_particles",
        "max_dust",
        "max_debris",
        "max_texts",
        "_p_active",
        "_p_x",
        "_p_y",
        "_p_vx",
        "_p_vy",
        "_p_life",
        "_p_max_life",
        "_p_size",
        "_p_color",
        "_p_cursor",
        "_d_active",
        "_d_x",
        "_d_y",
        "_d_vx",
        "_d_vy",
        "_d_life",
        "_d_max_life",
        "_d_r",
        "_d_color",
        "_d_cursor",
        "_b_active",
        "_b_x",
        "_b_y",
        "_b_vx",
        "_b_vy",
        "_b_life",
        "_b_color",
        "_b_cursor",
        "_t_active",
        "_t_x",
        "_t_y",
        "_t_vy",
        "_t_life",
        "_t_text",
        "_t_color",
        "_t_cursor",
        "_rng",
        "alloc_count_after_init",
    )

    def __init__(
        self,
        max_particles: int = 256,
        max_dust: int = 96,
        max_debris: int = 64,
        max_texts: int = 32,
        seed: int = 777,
    ) -> None:
        self.max_particles = int(max_particles)
        self.max_dust = int(max_dust)
        self.max_debris = int(max_debris)
        self.max_texts = int(max_texts)
        self._rng = random.Random(seed)
        self.alloc_count_after_init = 0

        # Sparkle / burst particles
        self._p_active = [False] * self.max_particles
        self._p_x = [0.0] * self.max_particles
        self._p_y = [0.0] * self.max_particles
        self._p_vx = [0.0] * self.max_particles
        self._p_vy = [0.0] * self.max_particles
        self._p_life = [0.0] * self.max_particles
        self._p_max_life = [0.5] * self.max_particles
        self._p_size = [4] * self.max_particles
        self._p_color: list[tuple[int, int, int]] = [(255, 255, 255)] * self.max_particles
        self._p_cursor = 0

        # Dust puffs
        self._d_active = [False] * self.max_dust
        self._d_x = [0.0] * self.max_dust
        self._d_y = [0.0] * self.max_dust
        self._d_vx = [0.0] * self.max_dust
        self._d_vy = [0.0] * self.max_dust
        self._d_life = [0.0] * self.max_dust
        self._d_max_life = [0.4] * self.max_dust
        self._d_r = [5] * self.max_dust
        self._d_color: list[tuple[int, int, int]] = [(210, 200, 180)] * self.max_dust
        self._d_cursor = 0

        # Brick debris
        self._b_active = [False] * self.max_debris
        self._b_x = [0.0] * self.max_debris
        self._b_y = [0.0] * self.max_debris
        self._b_vx = [0.0] * self.max_debris
        self._b_vy = [0.0] * self.max_debris
        self._b_life = [0.0] * self.max_debris
        self._b_color: list[tuple[int, int, int]] = [(182, 92, 54)] * self.max_debris
        self._b_cursor = 0

        # Floating text
        self._t_active = [False] * self.max_texts
        self._t_x = [0.0] * self.max_texts
        self._t_y = [0.0] * self.max_texts
        self._t_vy = [-48.0] * self.max_texts
        self._t_life = [0.0] * self.max_texts
        self._t_text: list[str] = [""] * self.max_texts
        self._t_color: list[tuple[int, int, int]] = [(255, 235, 95)] * self.max_texts
        self._t_cursor = 0

    def active_counts(self) -> tuple[int, int, int, int]:
        return (
            sum(self._p_active),
            sum(self._d_active),
            sum(self._b_active),
            sum(self._t_active),
        )

    def clear(self) -> None:
        for i in range(self.max_particles):
            self._p_active[i] = False
        for i in range(self.max_dust):
            self._d_active[i] = False
        for i in range(self.max_debris):
            self._b_active[i] = False
        for i in range(self.max_texts):
            self._t_active[i] = False

    def emit_burst(
        self,
        x: float,
        y: float,
        colors: list[tuple[int, int, int]],
        count: int = 12,
        speed_scale: float = 1.0,
    ) -> None:
        n_col = len(colors)
        for _ in range(count):
            i = self._p_cursor
            self._p_cursor = (i + 1) % self.max_particles
            self._p_active[i] = True
            self._p_x[i] = x
            self._p_y[i] = y
            self._p_vx[i] = self._rng.uniform(-220.0, 220.0) * speed_scale
            self._p_vy[i] = self._rng.uniform(-290.0, -40.0) * speed_scale
            life = self._rng.uniform(0.28, 0.56)
            self._p_life[i] = life
            self._p_max_life[i] = life
            self._p_size[i] = self._rng.randint(3, 6)
            self._p_color[i] = colors[self._rng.randrange(n_col)] if n_col else (255, 235, 110)

    def emit_dust(self, x: float, y: float, color: tuple[int, int, int] = (210, 198, 175), vx_dir: int = -1, count: int = 2) -> None:
        for _ in range(count):
            i = self._d_cursor
            self._d_cursor = (i + 1) % self.max_dust
            self._d_active[i] = True
            self._d_x[i] = x + self._rng.uniform(-6.0, 6.0)
            self._d_y[i] = y + self._rng.uniform(-3.0, 2.0)
            self._d_vx[i] = vx_dir * self._rng.uniform(28.0, 95.0)
            self._d_vy[i] = self._rng.uniform(-52.0, -14.0)
            life = self._rng.uniform(0.22, 0.38)
            self._d_life[i] = life
            self._d_max_life[i] = life
            self._d_r[i] = self._rng.randint(4, 7)
            self._d_color[i] = color

    def emit_brick_debris(self, cx: float, cy: float, color: tuple[int, int, int]) -> None:
        for vx, vy in ((-175.0, -480.0), (175.0, -480.0), (-110.0, -320.0), (110.0, -320.0)):
            i = self._b_cursor
            self._b_cursor = (i + 1) % self.max_debris
            self._b_active[i] = True
            self._b_x[i] = cx
            self._b_y[i] = cy
            self._b_vx[i] = vx
            self._b_vy[i] = vy
            self._b_life[i] = 0.85
            self._b_color[i] = color

    def emit_text(self, x: float, y: float, text: str, color: tuple[int, int, int] = (255, 228, 75)) -> None:
        i = self._t_cursor
        self._t_cursor = (i + 1) % self.max_texts
        self._t_active[i] = True
        self._t_x[i] = x
        self._t_y[i] = y
        self._t_vy[i] = -52.0
        self._t_life[i] = 0.78
        self._t_text[i] = text
        self._t_color[i] = color

    def update(self, dt: float) -> None:
        for i in range(self.max_particles):
            if not self._p_active[i]:
                continue
            self._p_life[i] -= dt
            if self._p_life[i] <= 0.0:
                self._p_active[i] = False
                continue
            self._p_vy[i] += 620.0 * dt
            self._p_x[i] += self._p_vx[i] * dt
            self._p_y[i] += self._p_vy[i] * dt

        for i in range(self.max_dust):
            if not self._d_active[i]:
                continue
            self._d_life[i] -= dt
            if self._d_life[i] <= 0.0:
                self._d_active[i] = False
                continue
            self._d_x[i] += self._d_vx[i] * dt
            self._d_y[i] += self._d_vy[i] * dt

        for i in range(self.max_debris):
            if not self._b_active[i]:
                continue
            self._b_life[i] -= dt
            if self._b_life[i] <= 0.0:
                self._b_active[i] = False
                continue
            self._b_vy[i] += 1350.0 * dt
            self._b_x[i] += self._b_vx[i] * dt
            self._b_y[i] += self._b_vy[i] * dt

        for i in range(self.max_texts):
            if not self._t_active[i]:
                continue
            self._t_life[i] -= dt
            if self._t_life[i] <= 0.0:
                self._t_active[i] = False
                continue
            self._t_y[i] += self._t_vy[i] * dt

    def draw(self, screen: pygame.Surface, cam_offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = int(round(cam_offset[0])), int(round(cam_offset[1]))
        for i in range(self.max_dust):
            if not self._d_active[i]:
                continue
            ratio = max(0.2, self._d_life[i] / self._d_max_life[i])
            r = max(2, int(round(self._d_r[i] * ratio)))
            pygame.draw.circle(screen, self._d_color[i], (int(round(self._d_x[i] - ox)), int(round(self._d_y[i] - oy))), r)

        for i in range(self.max_particles):
            if not self._p_active[i]:
                continue
            sz = max(2, int(round(self._p_size[i] * (self._p_life[i] / self._p_max_life[i]))))
            pygame.draw.rect(screen, self._p_color[i], (int(round(self._p_x[i] - ox)), int(round(self._p_y[i] - oy)), sz, sz))

        for i in range(self.max_debris):
            if not self._b_active[i]:
                continue
            sx, sy = int(round(self._b_x[i] - ox)), int(round(self._b_y[i] - oy))
            pygame.draw.rect(screen, self._b_color[i], (sx - 6, sy - 6, 12, 12))
            pygame.draw.rect(screen, (18, 14, 24), (sx - 6, sy - 6, 12, 12), 1)

        f = get_cached_font("vn", 16, bold=True)
        for i in range(self.max_texts):
            if not self._t_active[i]:
                continue
            sx, sy = int(round(self._t_x[i] - ox)), int(round(self._t_y[i] - oy))
            out = f.render(self._t_text[i], True, (14, 16, 26))
            txt = f.render(self._t_text[i], True, self._t_color[i])
            screen.blit(out, (sx + 1, sy + 1))
            screen.blit(txt, (sx, sy))
