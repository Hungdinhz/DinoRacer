"""Tests for unified 1-lane Platformer gameplay modes, shield, sword slash, items & biome cycle."""
from __future__ import annotations

from tests._helpers import HeadlessGameTestCase


class TestGameplayModes(HeadlessGameTestCase):
    def test_solo_platformer_shield_damage_and_record(self) -> None:
        from src.core.storage import get_profile
        from src.gameplay.platformer_session import SoloPlatformerSession

        gm = SoloPlatformerSession(self.screen, mode="classic")
        gm.show_tutorial = False
        gm.score = 125
        gm.obstacles_dodged = 12
        gm.coins_earned = 7

        gm.dino.has_shield = True
        gm.shield_timer = 10.0
        self.assertFalse(gm._try_absorb_or_take_hit())
        self.assertFalse(gm.dino.has_shield)
        self.assertGreater(gm.dino.invuln_timer, 0.5)

        gm.hp = 1
        self.assertTrue(gm._try_absorb_or_take_hit())
        gm._finalize_run(won=False, timeout=False)
        self.assertTrue(gm.game_over)
        self.assertEqual(get_profile().get_highscore("classic"), 125)
        self.assertEqual(get_profile().coins, 7)

    def test_active_sword_slash_and_biome_cycle(self) -> None:
        from src.entities.enemies import WalkerEnemy
        from src.gameplay.platformer_session import SoloPlatformerSession

        gm = SoloPlatformerSession(self.screen, mode="classic", map_id="valley")
        gm.show_tutorial = False
        gm.dino.sword_charges = 1
        en = WalkerEnemy(gm.dino.x + 70, gm.dino.y + 30, map_id="valley")
        gm.room.enemies = [en]
        self.assertTrue(gm.try_sword_slash())
        self.assertTrue(gm.dino.slash_effect_active)
        self.assertFalse(en.alive)

        gm_cyc = SoloPlatformerSession(self.screen, mode="endless", map_id="cycle")
        self.assertEqual(gm_cyc.map_id, "valley")
        for expected in ("desert", "volcano", "glacier", "cyber"):
            gm_cyc._add_score(300)
            self.assertEqual(gm_cyc.map_id, expected)
        self.assertEqual(len(gm_cyc.maps_visited), 5)

    def test_items_magnet_double_jump_and_chest(self) -> None:
        from src.entities.dino import PlatformerInput
        from src.entities.items import Coin, DoubleJumpItem, MagnetItem, MysteryChestItem
        from src.gameplay.platformer_session import SoloPlatformerSession

        gm = SoloPlatformerSession(self.screen, mode="classic", map_id="valley")
        gm.show_tutorial = False

        mag = MagnetItem(gm.dino.x + 10, 0.0, ground_y=int(gm.dino.y + gm.dino.height))
        mag.world_static = True
        mag.base_y = gm.dino.y + 10
        mag.y = mag.base_y
        gm.room.items = [mag]
        gm.check_items()
        self.assertGreater(gm.magnet_timer, 7.0)

        far_coin = Coin(gm.dino.x + 190, 0.0, ground_y=int(gm.dino.y + gm.dino.height))
        far_coin.world_static = True
        far_coin.base_y = gm.dino.y + 20
        far_coin.y = far_coin.base_y
        gm.room.items = [far_coin]
        start_x = far_coin.x
        gm.update(PlatformerInput(), dt=1 / 60)
        self.assertLess(far_coin.x, start_x - 5.0)

        dj = DoubleJumpItem(gm.dino.x + 10, 0.0, ground_y=int(gm.dino.y + gm.dino.height))
        dj.world_static = True
        dj.base_y = gm.dino.y + 10
        dj.y = dj.base_y
        gm.room.items = [dj]
        gm.check_items()
        self.assertTrue(gm.dino.double_jump_enabled)

        chest = MysteryChestItem(gm.dino.x + 10, 0.0, ground_y=int(gm.dino.y + gm.dino.height))
        chest.world_static = True
        chest.base_y = gm.dino.y + 10
        chest.y = chest.base_y
        gm.room.items = [chest]
        gm.check_items()
        self.assertEqual(gm.chests_opened, 1)
