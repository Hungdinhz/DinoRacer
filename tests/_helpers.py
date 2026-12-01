"""Shared headless Pygame test base class with isolated temporary user data directory."""
from __future__ import annotations

import os
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

_SHARED_RAW_SURFACE: pygame.Surface | None = None


def get_headless_surface() -> pygame.Surface:
    global _SHARED_RAW_SURFACE
    if not pygame.get_init():
        pygame.init()
    if _SHARED_RAW_SURFACE is None:
        _SHARED_RAW_SURFACE = pygame.display.set_mode((1280, 720))
    return _SHARED_RAW_SURFACE


class HeadlessGameTestCase(unittest.TestCase):
    """Base test case providing a headless 1280x720 virtual screen and isolated save directory."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DINORACER_DATA_DIR"] = self._tmp_dir.name

        from src.core.display import get_display_manager
        from src.core.storage import reset_stores
        from src.gameplay.achievements import reset_achievements_cache

        reset_stores()
        reset_achievements_cache()
        dm = get_display_manager()
        self.screen = dm.attach_surface(get_headless_surface())

    def tearDown(self) -> None:
        os.environ.pop("DINORACER_DATA_DIR", None)
        self._tmp_dir.cleanup()
