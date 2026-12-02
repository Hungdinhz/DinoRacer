"""Tests for v3.0 Active Hero Skills (all 10), FEVER Mode, Near-Miss, and all 6 Biome Hazards."""
from __future__ import annotations

import config.settings as gs
from config.skins import SKIN_CATALOG
from tests._helpers import HeadlessGameTestCase


class TestSkillsAndBiomeHazards(HeadlessGameTestCase):
    def test_all_10_hero_active_skills_activate_and_render(self) -> None:
        from src.core.storage import get_settings
        from src.entities.obstacle import Cactus
        from src.gameplay.solo_session import SoloGameSession

        self.assertEqual(len(SKIN_CATALOG), 10)
        for entry in SKIN_CATALOG:
            s = get_settings()
            s.skin_dino = entry["id"]
            gm = SoloGameSession(self.screen, mode="classic", map_id="valley")
            gm.show_tutorial = False
            gm.skill.energy = gs.SKILL_MAX_ENERGY
            self.assertTrue(gm.skill.is_ready, f"Skill for {entry['id']} should be ready at 100%")

            gm.obstacles = [Cactus(gm.dino.x + 120, 8.0)]
            self.assertTrue(gm.try_activate_skill(), f"Skill activation failed for {entry['id']}")
            self.assertEqual(gm.skill.uses_count, 1)
            self.assertTrue(gm.skill.is_active)

            # Simulate 25 frames with draw to verify VFX, projectiles & transformations never crash
            for _ in range(25):
                gm.update(jump_held=(entry["id"] == "astro_capy"), dt=1 / 60)
                gm.draw(mouse_pos=(640, 360))

    def test_near_miss_and_fever_mode_smash_obstacles(self) -> None:
        from src.entities.items import EnergyOrbItem, FeverStarItem
        from src.entities.obstacle import Cactus
        from src.gameplay.solo_session import SoloGameSession

        gm = SoloGameSession(self.screen, mode="endless", map_id="valley")
        gm.show_tutorial = False

        # EnergyOrb charges skill
        start_e = gm.skill.energy
        gm.items = [EnergyOrbItem(gm.dino.x + 8, 8.0)]
        gm.check_items()
        self.assertGreater(gm.skill.energy, start_e + 30.0)

        # FeverStar x3 triggers FEVER Mode!
        for _ in range(3):
            gm.items = [FeverStarItem(gm.dino.x + 8, 8.0)]
            gm.check_items()
        self.assertTrue(gm.fever.is_active)
        self.assertGreaterEqual(gm.fever.triggers_count, 1)

        # In FEVER Mode, colliding with Cactus smashes it for bonus coins instead of dying!
        prev_coins = gm.coins_earned
        c = Cactus(gm.dino.x + 8, 8.0)
        gm.obstacles = [c]
        self.assertFalse(gm.check_collision())
        self.assertFalse(gm.game_over)
        self.assertNotIn(c, gm.obstacles)
        self.assertGreater(gm.coins_earned, prev_coins)

    def test_biome_hazards_bounce_quicksand_platform_lowg_and_portal(self) -> None:
        from src.entities.hazards import (
            BouncePad,
            ElevatedPlatform,
            IceBoostPad,
            LowGravityZone,
            QuicksandZone,
            VoidPortal,
            spawn_biome_hazard,
        )
        from src.gameplay.solo_session import SoloGameSession

        # 1. BouncePad launches Dino high
        gm = SoloGameSession(self.screen, mode="classic", map_id="valley")
        gm.show_tutorial = False
        gm.hazards = [BouncePad(gm.dino.x, 8.0)]
        gm.update(dt=1 / 60)
        self.assertTrue(gm.dino.is_jumping)
        self.assertLess(gm.dino.vel_y, gs.JUMP_VELOCITY)

        # 2. Quicksand slows speed
        gm_d = SoloGameSession(self.screen, mode="classic", map_id="desert")
        gm_d.show_tutorial = False
        gm_d.hazards = [QuicksandZone(gm_d.dino.x - 10, 8.0)]
        gm_d.update(dt=1 / 60)
        self.assertTrue(gm_d._quicksand_slow)

        # 3. IceBoostPad grants speed boost
        gm_g = SoloGameSession(self.screen, mode="classic", map_id="glacier")
        gm_g.show_tutorial = False
        gm_g.hazards = [IceBoostPad(gm_g.dino.x, 8.0)]
        gm_g.update(dt=1 / 60)
        self.assertGreater(gm_g._ice_boost_timer, 1.0)

        # 4. LowGravityZone reduces gravity
        gm_c = SoloGameSession(self.screen, mode="classic", map_id="cyber")
        gm_c.show_tutorial = False
        gm_c.hazards = [LowGravityZone(gm_c.dino.x - 20, 8.0)]
        gm_c.update(dt=1 / 60)
        self.assertLess(gm_c.dino.zone_gravity_mult, 0.7)

        # 5. VoidPortal warps Dino upward with invulnerability
        gm_v = SoloGameSession(self.screen, mode="classic", map_id="void_core")
        gm_v.show_tutorial = False
        gm_v.hazards = [VoidPortal(gm_v.dino.x, 8.0)]
        gm_v.update(dt=1 / 60)
        self.assertLess(gm_v.dino.y, gs.GROUND_Y - 180)
        self.assertGreater(gm_v.dino.invuln_timer, 0.3)

        # 6. ElevatedPlatform supports Dino on 2nd tier
        gm_p = SoloGameSession(self.screen, mode="classic", map_id="volcano")
        gm_p.show_tutorial = False
        plat = ElevatedPlatform(gm_p.dino.x - 40, 8.0, elevation=120, width=260)
        gm_p.hazards = [plat]
        gm_p.dino.y = float(plat.y - gm_p.dino.height - 2)
        gm_p.dino.vel_y = 2.0
        gm_p.dino.is_jumping = True
        gm_p.dino.is_on_ground = False
        gm_p.update(dt=1 / 60)
        self.assertEqual(gm_p.dino._support_y, plat.y)

        # 7. spawn_biome_hazard works on all 6 maps
        for mid in ("valley", "desert", "volcano", "glacier", "cyber", "void_core"):
            hzs, _ = spawn_biome_hazard(mid, 1400.0, 8.0)
            self.assertGreaterEqual(len(hzs), 1, f"No hazard spawned for map '{mid}'")
