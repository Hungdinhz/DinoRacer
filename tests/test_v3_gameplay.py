"""
Unit tests for DinoRacer Ultimate v3.0 upgrades:
- Biome-exclusive Amber Relic blocks & 60/60 longer campaign + 6 solo maps reachability
- Real pixel-art enemy sprites across all 6 biomes x 8 enemy archetypes (zero rectangle fallbacks)
- Score-based 500-pt FEVER & per-hero 210-300 pt Skill charge (no idle passive fill)
- Stage mission objective enforcement (sealed Goal Flagpole + anti-softlock supply waves)
- Harder 3-phase Bosses (HP scaling, guard armor vs melee cheese, Parry guard break, 5 new patterns)
- Offline PvP removed, PvE merged cleanly into Solo hub (Online PvP preserved)
- 3-tab 12-upgrade Workshop with Lv.5 perks & Ancient Fossils collection bonuses
- Dino Dash / Air-Dash, Style Rank (D->S), and Visual AI Lab live spectator smoke test
"""
from __future__ import annotations

import os
from pathlib import Path
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

import config.settings as gs
from config.campaign import BOSS_CATALOG, STAGES
from config.skins import SKIN_CATALOG
from config.upgrades import UPGRADE_CATALOG, UPGRADE_TABS, compute_total_power, get_upgrades_by_category
from src.core.resources import get_enemy_sheet, get_upgrade_icon
from src.core.storage import get_profile
from src.entities.boss import BossEntity
from src.entities.dino import Dino, PlatformerInput
from src.entities.enemies import ChargerEnemy, HopperEnemy, ShieldGuardEnemy
from src.entities.level_tiles import TileMap, TileType, _get_cached_tile_surface, clear_tile_cache
from src.gameplay.ai_lab_session import AISpectatorSession, discover_ai_models
from src.gameplay.level_builder import (
    CHUNK_LIBRARY,
    build_campaign_level,
    build_solo_platformer_level,
    validate_level_reachability,
)
from src.gameplay.platformer_session import PlatformerSession
from src.gameplay.skills import FeverController, SkillController
from src.gameplay.story_session import StoryGameSession
from src.ui.screens.main_menu import get_main_entries
from src.ui.screens.menu_router import MenuRouter
from src.ui.screens.mode_setup import get_solo_entries


class TestV3GameplayUpgrades(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        cls.screen = pygame.display.set_mode((gs.SCREEN_WIDTH, gs.SCREEN_HEIGHT))

    def test_biome_chunks_and_60_stage_reachability(self) -> None:
        self.assertGreaterEqual(len(CHUNK_LIBRARY), 35)
        for st in STAGES:
            built = build_campaign_level(st)
            ok, msg = validate_level_reachability(built)
            self.assertTrue(ok, f"Stage {st.id} failed reachability: {msg}")
            if st.boss_id is None:
                self.assertGreaterEqual(st.modifiers.course_chunks, 9, f"Stage {st.id} too short!")

        for m in ("valley", "desert", "volcano", "glacier", "cyber", "void_core"):
            built = build_solo_platformer_level("classic", m, seed=101)
            ok, msg = validate_level_reachability(built)
            self.assertTrue(ok, f"Solo map {m} failed reachability: {msg}")
            self.assertGreaterEqual(len(built.main_room.checkpoints), 2)

    def test_all_6_biomes_x_8_enemy_pixel_sprites_exist(self) -> None:
        kinds = ("walker", "shell", "shell_idle", "spiky", "shooter", "charger", "hopper", "shield_guard")
        for biome in ("valley", "desert", "volcano", "glacier", "cyber", "void_core"):
            for kind in kinds:
                frames = get_enemy_sheet(biome, kind, 2, 44, 44)
                self.assertEqual(len(frames), 2, f"Missing pixel-art enemy sheet: {biome}/{kind}")

    def test_amber_relic_blocks_render_distinct_per_biome(self) -> None:
        clear_tile_cache()
        s_valley = _get_cached_tile_surface("valley", TileType.QUESTION, True, 48)
        s_glacier = _get_cached_tile_surface("glacier", TileType.QUESTION, True, 48)
        s_cyber = _get_cached_tile_surface("cyber", TileType.QUESTION, True, 48)
        self.assertNotEqual(pygame.image.tostring(s_valley, "RGBA"), pygame.image.tostring(s_glacier, "RGBA"))
        self.assertNotEqual(pygame.image.tostring(s_glacier, "RGBA"), pygame.image.tostring(s_cyber, "RGBA"))

    def test_fever_500_and_per_hero_skill_costs_no_idle_fill(self) -> None:
        self.assertEqual(gs.FEVER_MAX, 500.0)
        self.assertEqual(gs.SKILL_PASSIVE_CHARGE_PER_SEC, 0.0)

        costs = [int(meta["skill_point_cost"]) for meta in SKIN_CATALOG]
        self.assertTrue(all(200 <= c <= 310 for c in costs), f"Out-of-range hero skill costs: {costs}")
        self.assertGreater(len(set(costs)), 5, "Heroes should have diverse skill point costs")

        dino_dummy = Dino(x=100, folder="dino", platformer_mode=True, silent=True)
        sk_dino = SkillController("dino")
        sk_rex = SkillController("cosmic_rex")
        self.assertEqual(sk_dino.max_energy, 210.0)
        self.assertEqual(sk_rex.max_energy, 300.0)
        self.assertEqual(sk_dino.energy, 0.0)
        # Standing idle 10 seconds must NOT fill skill energy!
        for _ in range(600):
            sk_dino.update(1.0 / 60.0, dino_dummy)
        self.assertEqual(sk_dino.energy, 0.0)
        sk_dino.add_energy(209.0)
        self.assertFalse(sk_dino.is_ready)
        sk_dino.add_energy(2.0)
        self.assertTrue(sk_dino.is_ready)

        fvr = FeverController()
        self.assertFalse(fvr.add_gauge(499.0))
        self.assertFalse(fvr.is_active)
        self.assertTrue(fvr.add_gauge(2.0))
        self.assertTrue(fvr.is_active)

    def test_stage_mission_enforced_at_flagpole(self) -> None:
        # Stage 1-2 is coin_rush (collect_coins)
        sess = StoryGameSession(self.screen, stage_id="1-2")
        sess.dialogue_phase = "none"
        can_win, reason = sess._can_grab_flagpole()
        self.assertFalse(can_win)
        self.assertIn("Xu", reason)

        # Teleport Dino onto flagpole with 0 coins -> MUST NOT win!
        flag = sess.room.goal_flagpole
        self.assertIsNotNone(flag)
        sess.dino.x = flag.x - 20
        sess.dino.y = flag.ground_y - 90
        sess.update(PlatformerInput(), dt=1.0 / 60.0)
        self.assertFalse(sess.game_won)
        self.assertFalse(flag.reached)

        # Fulfill objective -> flagpole unlocks and allows victory!
        sess.coins_earned = sess.stage.target_value
        can_win2, reason2 = sess._can_grab_flagpole()
        self.assertTrue(can_win2)
        self.assertEqual(reason2, "")

    def test_harder_3_phase_boss_and_parry_guard_break(self) -> None:
        for bspec in BOSS_CATALOG.values():
            self.assertGreaterEqual(bspec.max_hp, 320)

        boss = BossEntity("chrono_rex", ground_y=672, arena_mode=True)
        boss.entering = False
        self.assertEqual(boss.phase, 1)
        self.assertEqual(boss.max_hp, 1050)

        # Melee spam against un-stunned boss is reduced by Guard Armor (40%)
        dealt_melee = boss.take_damage(100, source="melee")
        self.assertEqual(dealt_melee, 40)

        # 2 Parries break Boss guard and trigger Stomp Vulnerable Dizzy window!
        _, broke1 = boss.on_parry_hit(50)
        self.assertFalse(broke1)
        _, broke2 = boss.on_parry_hit(50)
        self.assertTrue(broke2)
        self.assertTrue(boss.is_stomp_vulnerable)

        # Phase 2 <= 65%, Phase 3 <= 30%
        boss.dizzy_timer = 0.0
        boss.take_damage(350, source="skill")
        self.assertEqual(boss.phase, 2)
        self.assertTrue(boss.enraged)
        boss.take_damage(380, source="skill")
        self.assertEqual(boss.phase, 3)

    def test_dino_dash_and_shield_guard_enemy(self) -> None:
        tm = TileMap(24, 17, map_id="valley")
        for c in range(24):
            for r in range(14, 17):
                tm.set_tile(c, r, TileType.SOLID)
        dino = Dino(x=96, folder="dino", ground_y=14 * 48, platformer_mode=True, silent=True)
        dino.x = 96.0
        dino.y = float(14 * 48 - dino.height)
        ev = dino.step_platformer(PlatformerInput(move_x=1, dash_pressed=True), tm, dt=1.0 / 60.0)
        self.assertTrue(ev.dashed)
        self.assertGreater(dino.dash_timer, 0.0)
        self.assertGreater(dino.dash_cooldown, 0.0)

        guard = ShieldGuardEnemy(300.0, 500.0, map_id="valley")
        guard.facing = -1
        self.assertTrue(guard.blocks_frontal_attack(200.0))   # Front blocked
        self.assertFalse(guard.blocks_frontal_attack(420.0))  # Backstab succeeds!

        ch = ChargerEnemy(300.0, 500.0, map_id="desert")
        hp = HopperEnemy(300.0, 500.0, map_id="glacier")
        self.assertEqual(ch.kind, "charger")
        self.assertEqual(hp.kind, "hopper")

    def test_offline_pvp_removed_and_pve_merged_in_solo(self) -> None:
        main_actions = [act for _, act in get_main_entries()]
        self.assertNotIn("pvp", main_actions)
        self.assertNotIn("pve", main_actions)
        self.assertIn("solo", main_actions)
        self.assertIn("online", main_actions)
        self.assertFalse(hasattr(MenuRouter, "STATE_PVP_SETUP"))

        router = MenuRouter(self.screen)
        router.solo_tab = "solo"
        self.assertEqual([e[2] for e in get_solo_entries(router)], ["Classic", "Time Attack", "Endless"])
        router.solo_tab = "pve"
        pve_acts = [e[2] for e in get_solo_entries(router)]
        self.assertTrue(any(a.startswith("PVE:") and a.endswith(":race") for a in pve_acts))
        self.assertTrue(any(a.startswith("PVE:") and a.endswith(":boss") for a in pve_acts))

    def test_workshop_12_upgrades_and_fossils(self) -> None:
        self.assertEqual(len(UPGRADE_TABS), 3)
        self.assertEqual(len(UPGRADE_CATALOG), 12)
        for tid, _, _ in UPGRADE_TABS:
            self.assertEqual(len(get_upgrades_by_category(tid)), 4)
        for spec in UPGRADE_CATALOG:
            ic = get_upgrade_icon(spec.id, (32, 32))
            self.assertIsNotNone(ic, f"Missing workshop icon: {spec.id}")

        profile = get_profile()
        pwr, cur, mx = compute_total_power(profile)
        self.assertEqual(mx, 60)
        self.assertGreaterEqual(pwr, 100)

        # Verify fossil biome bonus calculation (without polluting user's real profile)
        prev_fossils = list(profile._data.get("fossils_collected", []))
        try:
            profile._data["fossils_collected"] = ["valley_1", "valley_2", "valley_3", "void_core_1", "void_core_2", "void_core_3"]
            b = profile.get_fossil_bonuses()
            self.assertAlmostEqual(b["score_mult"], 1.05)
            self.assertEqual(b["start_swords"], 1.0)
        finally:
            profile._data["fossils_collected"] = prev_fossils

    def test_visual_ai_lab_spectator_and_arena_smoke(self) -> None:
        models = discover_ai_models()
        self.assertGreaterEqual(len(models), 1)
        spec = AISpectatorSession(self.screen, model_spec="fallback", map_id="valley", arena_mode=False, seed=42)
        for _ in range(90):
            spec.step_once()
        spec.draw((640, 360))

        arena = AISpectatorSession(self.screen, model_spec="fallback", map_id="cyber", arena_mode=True, seed=99)
        self.assertEqual(len(arena.sim.players), 4)
        for _ in range(45):
            arena.step_once()
        arena.draw((640, 360))


if __name__ == "__main__":
    unittest.main()
