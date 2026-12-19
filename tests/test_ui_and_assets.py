"""Tests for src/ui, menu screens, standardized asset integrity, and architectural import rules."""
from __future__ import annotations

import ast
from pathlib import Path

from tests._helpers import HeadlessGameTestCase


class TestUIAndAssetsIntegrity(HeadlessGameTestCase):
    def test_all_modes_and_menu_screens_smoke(self) -> None:
        from src.gameplay.lane import LaneGame
        from src.gameplay.solo_session import SoloGameSession
        from src.ui.screens.menu_router import MenuRouter
        from src.ui.widgets import draw_top_bar

        for factory in (
            lambda: SoloGameSession(self.screen, mode="classic"),
            lambda: SoloGameSession(self.screen, mode="endless"),
            lambda: SoloGameSession(self.screen, mode="time_attack", time_limit=90.0),
        ):
            g = factory()
            g.show_tutorial = False
            g.countdown_timer = 0.0
            for _ in range(60):
                g.update(dt=1 / 60)
                g.draw(mouse_pos=(640, 360))

        # Smoke test all biome HUD + weather rendering (all 6 biomes including void_core)
        for mid in ("desert", "volcano", "glacier", "cyber", "void_core"):
            gm = SoloGameSession(self.screen, mode="endless", map_id=mid)
            gm.show_tutorial = False
            gm.magnet_timer = 5.0
            gm.slowmo_timer = 3.0
            gm.double_jump_timer = 6.0
            gm.shield_timer = 8.0
            gm.x2_timer = 4.0
            gm.dino.sword_charges = 2
            for _ in range(20):
                gm.update(dt=1 / 60)
                gm.draw(mouse_pos=(640, 360))

        lane = LaneGame(0, "human", collect_data=True)
        for _ in range(60):
            lane.update(dt=1 / 60)
            lane.draw(self.screen, 0)
        lane.flush_collected_data()

        # Smoke test all 13 MenuRouter screens + paginated shop (10 heroes across 3 pages) & map picker
        menu = MenuRouter(self.screen)
        for st in (
            MenuRouter.STATE_MAIN,
            MenuRouter.STATE_CAMPAIGN,
            MenuRouter.STATE_WORKSHOP,
            MenuRouter.STATE_QUESTS,
            MenuRouter.STATE_SOLO,
            MenuRouter.STATE_AI_SELECT,
            MenuRouter.STATE_PVP_SETUP,
            MenuRouter.STATE_SHOP,
            MenuRouter.STATE_ACHIEVEMENTS,
            MenuRouter.STATE_STATS,
            MenuRouter.STATE_SETTINGS,
            MenuRouter.STATE_INFO,
            MenuRouter.STATE_AI_LAB,
        ):
            menu._set_state(st)
            menu._draw_background(1 / 60)
            menu._render_active_screen((640, 360))
            draw_top_bar(
                self.screen,
                is_main_state=(st == MenuRouter.STATE_MAIN),
                mouse_pos=(640, 360),
                back_btn=menu.back_btn,
                info_btn=menu.info_btn,
                gear_btn=menu.gear_btn,
                info_icon=menu.info_icon,
                gear_icon=menu.gear_icon,
                font_small=menu.font_small,
                font_btn=menu.font_btn,
            )

        for page in (0, 1):
            menu._set_state(MenuRouter.STATE_SHOP)
            menu.shop_page = page
            menu._render_active_screen((640, 360))
            self.assertEqual(len(menu._shop_rects), 4)
        menu._set_state(MenuRouter.STATE_SOLO)
        menu._render_active_screen((640, 360))
        self.assertTrue(any(grp == "selected_map" for _, grp, _ in menu._option_pills))

    def test_pause_quick_settings_and_system_settings_clean(self) -> None:
        from src.core.storage import get_settings
        from src.ui import UILayer
        from src.ui.screens.menu_router import MenuRouter
        from src.ui.screens.settings_screen import get_settings_rows

        ui = UILayer()
        s = get_settings()
        old_vol = s.music_volume
        ui.draw_pause_menu(self.screen, mouse_pos=(640, 360))
        res = ui.hit_test_pause(ui.pause_setting_rects["music_plus"].center)
        self.assertEqual(res, "setting_changed")
        self.assertAlmostEqual(s.music_volume, min(1.0, round(old_vol + 0.1, 1)))

        menu = MenuRouter(self.screen)
        setting_keys = [k for k, _ in get_settings_rows(menu)]
        self.assertNotIn("difficulty", setting_keys)
        self.assertNotIn("ai_difficulty", setting_keys)

    def test_standardized_assets_inventory_and_loading(self) -> None:
        from config.maps import MAP_ORDER, get_map_config
        from config.skins import SKIN_CATALOG
        from src.core.paths import get_resource_path
        from src.core.resources import (
            ITEM_FILES,
            get_character_sheet,
            get_item_sprite,
            load_image,
            load_ui_image,
        )

        # 1. All 8 skins + ai_dino have all 5 animation sheets
        char_ids = [s["id"] for s in SKIN_CATALOG] + ["ai_dino"]
        for cid in char_ids:
            for anim, cnt in (("idle", 3), ("move", 6), ("jump", 4), ("bow", 6), ("slash_sword", 7)):
                frames = get_character_sheet(cid, anim, cnt, 64, 64)
                self.assertEqual(len(frames), cnt, f"Missing/invalid character sheet: {cid}/{anim}.png")

        # 2. All 5 maps have complete backgrounds, tiles, ground, aerial & special sprites
        for bg_i in range(1, 6):
            self.assertIsNotNone(load_image(f"maps/valley/bg_{bg_i}.png"), f"Missing valley bg_{bg_i}.png")
        for mid in MAP_ORDER:
            cfg = get_map_config(mid)
            self.assertIsNotNone(load_image(cfg.tile_path), f"Missing tile for map '{mid}'")
            if cfg.bg_far_path:
                self.assertIsNotNone(load_image(cfg.bg_far_path), f"Missing bg_far for map '{mid}'")
            if cfg.bg_mid_path:
                self.assertIsNotNone(load_image(cfg.bg_mid_path), f"Missing bg_mid for map '{mid}'")
            for sp in cfg.ground_sprites:
                self.assertIsNotNone(load_image(sp), f"Missing ground sprite '{sp}'")
            for af in cfg.aerial_frames:
                self.assertIsNotNone(load_image(af), f"Missing aerial frame '{af}'")
            if cfg.special_sprite:
                self.assertIsNotNone(load_image(cfg.special_sprite), f"Missing special sprite '{cfg.special_sprite}'")

        # 3. All 12 snake_case items exist on disk with exact lowercase names and load cleanly
        self.assertEqual(len(ITEM_FILES), 12)
        items_dir = get_resource_path("assets", "images", "items")
        disk_names = {p.name for p in items_dir.iterdir() if p.is_file()}
        for key, fname in ITEM_FILES.items():
            self.assertEqual(fname, fname.lower(), f"Item filename must be snake_case: {fname}")
            self.assertIn(fname, disk_names, f"Exact snake_case filename missing on disk: {fname}")
            self.assertIsNotNone(get_item_sprite(key), f"Failed to load item '{key}' ({fname})")

        # 3b. All 6 Boss sheets (idle + enraged) and 8 Biome Hazard sprites load cleanly
        from config.campaign import BOSS_CATALOG
        from src.core.resources import get_boss_sheet, get_hazard_sprite

        self.assertEqual(len(BOSS_CATALOG), 6)
        for bid in BOSS_CATALOG:
            self.assertEqual(len(get_boss_sheet(bid, False, 140, 140)), 4, f"Missing boss idle sheet: {bid}")
            self.assertEqual(len(get_boss_sheet(bid, True, 140, 140)), 4, f"Missing boss enraged sheet: {bid}")
        for hz_name in (
            "bounce_pad",
            "quicksand",
            "platform_lava",
            "platform_cyber",
            "meteor",
            "icicle",
            "ice_boost",
            "void_portal",
        ):
            self.assertIsNotNone(get_hazard_sprite(hz_name), f"Missing hazard sprite: {hz_name}")

        # 4. UI icons, font, audio, JSON AI models & entrypoint boot cleanly
        import main
        from src.app import AppController

        self.assertIsNotNone(main.main)
        self.assertIsNotNone(AppController())
        for icon_name in ("app_icon.png", "gear.png", "info.png"):
            self.assertIsNotNone(load_ui_image(icon_name), f"Missing UI icon: {icon_name}")
        self.assertTrue(get_resource_path("assets", "images", "ui", "app_icon.ico").exists())
        self.assertTrue(get_resource_path("assets", "fonts", "font_vn.ttf").exists())
        self.assertTrue(get_resource_path("config", "neat_config.txt").exists())
        for track in ("music_menu", "music_gameplay", "music_boss"):
            has_track = (
                get_resource_path("assets", "audio", "music", f"{track}.ogg").exists()
                or get_resource_path("assets", "audio", "music", f"{track}.wav").exists()
            )
            self.assertTrue(has_track, f"Missing music track '{track}'")
        for sfx in (
            "jump",
            "duck",
            "score",
            "hit",
            "gameover",
            "victory",
            "bird",
            "combo",
            "achievement",
            "menu_hover",
            "menu_click",
            "pause",
            "coin",
            "item_pickup",
            "sword_slash",
            "shield_broken",
            "magnet_pickup",
            "slowmo_start",
            "double_jump",
            "chest_open",
            "skill_activate",
            "laser_beam",
            "fever_start",
            "near_miss",
            "boss_warning",
            "boss_hit",
            "boss_defeat",
            "bounce_pad",
            "stomp",
            "block_bump",
            "brick_break",
            "pipe_warp",
            "checkpoint",
            "flagpole",
            "ground_pound",
            "wall_jump",
        ):
            self.assertTrue(
                get_resource_path("assets", "audio", "sfx", f"{sfx}.wav").exists(),
                f"Missing SFX '{sfx}.wav'",
            )

    def test_architecture_ast_and_zero_legacy_imports(self) -> None:
        from src.core.paths import get_project_root

        root = get_project_root()
        forbidden_legacy = {
            "src.achievements",
            "src.ai_handler",
            "src.ai_inference",
            "src.assets_loader",
            "src.data_collector",
            "src.dino",
            "src.display_manager",
            "src.endless",
            "src.game_manager",
            "src.i18n",
            "src.items",
            "src.lane_game",
            "src.maps",
            "src.menu",
            "src.neat_visual",
            "src.obstacle",
            "src.paths",
            "src.storage",
            "src.supervised_trainer",
            "src.time_attack",
            "src.touch_handler",
            "src.track_generator",
            "src.ui",
            "src.utils",
            "src.database_handler",
            "src.multiplayer_client",
            "src.user_ui",
            "src.highscore",
        }
        # Note: `src.ui` IS now a valid package (`src/ui/__init__.py`)!
        forbidden_legacy.discard("src.ui")

        heavy_runtime_mods = {"sklearn", "psycopg2", "pickle", "neat", "numpy"}
        py_files = [root / "main.py"]
        for sub in ("config", "src", "tools", "tests"):
            py_files.extend((root / sub).rglob("*.py"))

        for path in py_files:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
            rel = path.relative_to(root).as_posix()

            # Check top-level & nested imports for forbidden legacy flat paths
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(
                        node.module,
                        forbidden_legacy,
                        f"Legacy flat import '{node.module}' found in {rel}",
                    )
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(
                            alias.name,
                            forbidden_legacy,
                            f"Legacy flat import '{alias.name}' found in {rel}",
                        )

            # Runtime modules (everything under src/ except trainers, plus main.py & config/) must have 0 top-level heavy imports
            is_runtime = (
                rel == "main.py"
                or rel.startswith("config/")
                or (
                    rel.startswith("src/")
                    and rel not in ("src/ai/supervised_trainer.py", "src/ai/neat_trainer.py")
                )
            )
            if is_runtime:
                for node in tree.body:
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            top = alias.name.split(".")[0]
                            self.assertNotIn(
                                top,
                                heavy_runtime_mods,
                                f"Heavy dependency '{top}' imported at top-level of runtime module {rel}",
                            )
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        top = node.module.split(".")[0]
                        self.assertNotIn(
                            top,
                            heavy_runtime_mods,
                            f"Heavy dependency '{top}' imported at top-level of runtime module {rel}",
                        )
