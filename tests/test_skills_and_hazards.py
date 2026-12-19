"""Tests for Active Hero Skills (all 10), FEVER Mode, and Platformer Biome Hazards."""
from __future__ import annotations

import config.settings as gs
from config.skins import SKIN_CATALOG
from tests._helpers import HeadlessGameTestCase


class TestSkillsAndBiomeHazards(HeadlessGameTestCase):
    def test_all_10_hero_active_skills_activate_and_render(self) -> None:
        from src.core.storage import get_settings
        from src.entities.dino import PlatformerInput
        from src.entities.enemies import WalkerEnemy
        from src.gameplay.platformer_session import SoloPlatformerSession

        self.assertEqual(len(SKIN_CATALOG), 10)
        for entry in SKIN_CATALOG:
            s = get_settings()
            s.skin_dino = entry["id"]
            gm = SoloPlatformerSession(self.screen, mode="classic", map_id="valley")
            gm.show_tutorial = False
            gm.skill.energy = gs.SKILL_MAX_ENERGY
            self.assertTrue(gm.skill.is_ready, f"Skill for {entry['id']} should be ready at 100%")

            gm.room.enemies = [WalkerEnemy(gm.dino.x + 90, gm.dino.y + 30, map_id="valley")]
            self.assertTrue(gm.try_activate_skill(), f"Skill activation failed for {entry['id']}")
            self.assertEqual(gm.skill.uses_count, 1)
            self.assertTrue(gm.skill.is_active)

            for _ in range(25):
                gm.update(PlatformerInput(jump_held=(entry["id"] == "astro_capy")), dt=1 / 60)
                gm.draw(mouse_pos=(640, 360))

    def test_near_miss_and_fever_mode_smash_enemies(self) -> None:
        from src.entities.dino import PlatformerInput
        from src.entities.enemies import WalkerEnemy
        from src.entities.items import EnergyOrbItem, FeverStarItem
        from src.gameplay.platformer_session import SoloPlatformerSession

        gm = SoloPlatformerSession(self.screen, mode="endless", map_id="valley")
        gm.show_tutorial = False

        start_e = gm.skill.energy
        orb = EnergyOrbItem(gm.dino.x + 8, 0.0, ground_y=int(gm.dino.y + gm.dino.height))
        orb.world_static = True
        orb.base_y = gm.dino.y + 10
        orb.y = orb.base_y
        gm.room.items = [orb]
        gm.check_items()
        self.assertGreater(gm.skill.energy, start_e + 30.0)

        for _ in range(3):
            star = FeverStarItem(gm.dino.x + 8, 0.0, ground_y=int(gm.dino.y + gm.dino.height))
            star.world_static = True
            star.base_y = gm.dino.y + 10
            star.y = star.base_y
            gm.room.items = [star]
            gm.check_items()
        self.assertTrue(gm.fever.is_active)

        prev_coins = gm.coins_earned
        en = WalkerEnemy(gm.dino.x + 12, gm.dino.y + 28, map_id="valley")
        gm.room.enemies = [en]
        gm.update(PlatformerInput(), dt=1 / 60)
        self.assertFalse(gm.game_over)
        self.assertGreater(gm.coins_earned, prev_coins)

    def test_biome_hazards_in_platformer(self) -> None:
        from src.entities.dino import PlatformerInput
        from src.entities.hazards import BouncePad, IceBoostPad, LowGravityZone, QuicksandZone, VoidPortal
        from src.gameplay.platformer_session import SoloPlatformerSession

        gm = SoloPlatformerSession(self.screen, mode="classic", map_id="valley")
        gm.show_tutorial = False
        gy = int(gm.dino.y + gm.dino.height)
        gm.room.hazards = [BouncePad(gm.dino.x + 10, 0.0, ground_y=gy, world_static=True)]
        gm._update_hazards_and_world(1 / 60)
        self.assertTrue(gm.dino.is_jumping)
        self.assertLess(gm.dino.vel_y, -500.0)

        gm_d = SoloPlatformerSession(self.screen, mode="classic", map_id="desert")
        gm_d.show_tutorial = False
        gy = int(gm_d.dino.y + gm_d.dino.height)
        gm_d.room.hazards = [QuicksandZone(gm_d.dino.x - 10, 0.0, ground_y=gy, world_static=True)]
        gm_d._update_hazards_and_world(1 / 60)
        self.assertTrue(gm_d._quicksand_slow)

        gm_g = SoloPlatformerSession(self.screen, mode="classic", map_id="glacier")
        gm_g.show_tutorial = False
        gy = int(gm_g.dino.y + gm_g.dino.height)
        gm_g.room.hazards = [IceBoostPad(gm_g.dino.x + 10, 0.0, ground_y=gy, world_static=True)]
        gm_g._update_hazards_and_world(1 / 60)
        self.assertGreater(gm_g._ice_boost_timer, 1.0)

        gm_c = SoloPlatformerSession(self.screen, mode="classic", map_id="cyber")
        gm_c.show_tutorial = False
        gy = int(gm_c.dino.y + gm_c.dino.height)
        gm_c.room.hazards = [LowGravityZone(gm_c.dino.x - 20, 0.0, ground_y=gy, world_static=True)]
        gm_c._update_hazards_and_world(1 / 60)
        self.assertLess(gm_c.dino.zone_gravity_mult, 0.7)

        gm_v = SoloPlatformerSession(self.screen, mode="classic", map_id="void_core")
        gm_v.show_tutorial = False
        gy = int(gm_v.dino.y + gm_v.dino.height)
        gm_v.room.hazards = [VoidPortal(gm_v.dino.x + 10, 0.0, ground_y=gy, world_static=True)]
        start_y = gm_v.dino.y
        gm_v._update_hazards_and_world(1 / 60)
        self.assertLess(gm_v.dino.y, start_y - 100.0)
        self.assertGreater(gm_v.dino.invuln_timer, 0.3)
        gm_v.update(PlatformerInput(), dt=1 / 60)
