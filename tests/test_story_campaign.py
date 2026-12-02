"""Tests for Story Campaign (18 stages, 6 Bosses, Sword Parry, 1-3 Stars, Cosmic Rex unlock,
Workshop Upgrades, Daily Quests, 7-Day Login Streak, and Hybrid Casual MonetizationService)."""
from __future__ import annotations

from tests._helpers import HeadlessGameTestCase


class TestStoryCampaignAndMetaSystems(HeadlessGameTestCase):
    def test_campaign_sequential_unlock_stars_and_cosmic_rex_ending(self) -> None:
        from config.campaign import CHAPTERS, STAGES, get_next_stage_id
        from src.core.storage import get_profile, get_settings

        self.assertEqual(len(CHAPTERS), 6)
        self.assertEqual(len(STAGES), 18)

        profile = get_profile()
        self.assertTrue(profile.is_stage_unlocked("1-1"))
        self.assertFalse(profile.is_stage_unlocked("1-2"))
        self.assertFalse(profile.is_stage_unlocked("6-3"))

        # Clearing 1-1 unlocks 1-2 and saves stars + rewards
        is_first, _, _ = profile.record_story_stage_clear(
            stage_id="1-1", stars=3, coins_earned=50, gems_earned=5, map_id="valley"
        )
        self.assertTrue(is_first)
        self.assertTrue(profile.is_stage_unlocked("1-2"))
        self.assertEqual(profile.get_stage_stars("1-1"), 3)
        self.assertEqual(profile.total_campaign_stars(), 3)

        # Dev unlock toggle grants access to all 18 stages without altering saved unlock list
        s = get_settings()
        s.dev_unlock_all = True
        self.assertTrue(profile.is_stage_unlocked("6-3"))
        s.dev_unlock_all = False
        self.assertFalse(profile.is_stage_unlocked("6-3"))

        # Clearing final boss 6-3 sets story_cleared=True and grants Cosmic Rex!
        self.assertIsNone(get_next_stage_id("6-3"))
        _, _, skin_unlocked = profile.record_story_stage_clear(
            stage_id="6-3",
            stars=3,
            coins_earned=600,
            gems_earned=80,
            boss_id="chrono_rex",
            unlock_skin_id="cosmic_rex",
            map_id="void_core",
        )
        self.assertTrue(skin_unlocked)
        self.assertTrue(profile.is_story_cleared())
        self.assertIn("cosmic_rex", profile.unlocked_skins())
        self.assertIn("chrono_rex", profile.defeated_bosses())

    def test_boss_battle_counter_orb_sword_parry_revive_and_victory(self) -> None:
        from src.entities.items import CounterOrbItem
        from src.entities.projectiles import BossProjectile
        from src.gameplay.story_session import StoryGameSession

        sess = StoryGameSession(self.screen, stage_id="1-3")
        # Advance intro dialogue
        while sess.dialogue_phase != "none":
            sess.advance_dialogue()
        self.assertIsNotNone(sess.boss)
        sess.boss.entering = False
        sess.boss.x = sess.boss.target_x

        # 1. CounterOrb spawns homing shot that damages Boss
        start_hp = sess.boss.hp
        sess.items = [CounterOrbItem(sess.dino.x + 8, 8.0)]
        sess.check_items()
        self.assertEqual(len(sess.hero_projectiles), 1)
        for _ in range(90):
            sess.update(dt=1 / 60)
            if sess.boss.hp < start_hp:
                break
        self.assertLess(sess.boss.hp, start_hp)

        # 2. Sword Slash parries BossProjectile back into a HeroProjectile!
        bp = BossProjectile(
            sess.dino.x + sess.dino.width + 18,
            sess.dino.y + 16,
            vx=-300.0,
            parriable=True,
        )
        sess.boss_projectiles = [bp]
        sess.dino.sword_charges = 2
        prev_projs = len(sess.hero_projectiles)
        sess.try_sword_slash()
        self.assertFalse(bp.alive)
        self.assertGreater(len(sess.hero_projectiles), prev_projs)

        # 3. Taking damage drops Story Hearts, and Revive restores 2 HP once
        sess.hp = 1
        sess.dino.has_shield = False
        sess.dino.invuln_timer = 0.0
        self.assertTrue(sess._on_lethal_hit())
        self.assertTrue(sess.game_over)
        self.assertTrue(sess.revive_player())
        self.assertFalse(sess.game_over)
        self.assertEqual(sess.hp, 2)
        self.assertFalse(sess.revive_player())  # 1x limit enforced

        # 4. Defeating Boss triggers Phase 2 Enraged then Victory (after outro dialogue)
        sess.boss.take_damage(sess.boss.hp - 10)
        self.assertTrue(sess.boss.enraged)
        sess.boss.take_damage(50)
        self.assertTrue(sess.boss.defeated)
        sess.update(dt=1 / 60)
        while sess.dialogue_phase != "none":
            sess.advance_dialogue()
        self.assertTrue(sess.game_won)
        self.assertGreaterEqual(sess.stars_earned, 1)

        # Render victory card cleanly
        sess.draw(mouse_pos=(640, 360))

    def test_workshop_upgrades_daily_quests_streak_and_monetization(self) -> None:
        from src.core.monetization import get_monetization, reset_monetization
        from src.core.storage import get_profile
        from src.gameplay.daily_quests import (
            claim_daily_login,
            claim_daily_quest,
            ensure_daily_quests,
            update_daily_quest_progress,
        )

        reset_monetization()
        profile = get_profile()
        profile.add_coins(500)

        # 1. Workshop upgrades increment level & deduct coins
        ok, lv1 = profile.upgrade_stat("max_hp")
        self.assertTrue(ok)
        self.assertEqual(lv1, 1)
        ok2, lv2 = profile.upgrade_stat("max_hp")
        self.assertTrue(ok2)
        self.assertEqual(lv2, 2)

        # 2. Daily quests deterministic & claimable
        quests = ensure_daily_quests(today="2026-12-01")
        self.assertEqual(len(quests), 3)
        update_daily_quest_progress(
            coins=50, obstacles=50, skills=5, near_miss=5, fever=2, story_clear=1, today="2026-12-01"
        )
        ok_q, c_gain, g_gain = claim_daily_quest(quests[0]["id"], today="2026-12-01")
        self.assertTrue(ok_q)
        self.assertGreater(c_gain, 0)
        self.assertGreater(g_gain, 0)

        # 3. 7-Day Login Streak grants rewards once per day and Ninja Cat on Day 7
        for day_num in range(1, 8):
            ok_d, rew = claim_daily_login(today=f"2026-12-0{day_num}")
            self.assertTrue(ok_d)
            self.assertEqual(rew["day"], day_num)
        self.assertFalse(claim_daily_login(today="2026-12-07")[0])
        self.assertIn("ninja_cat", profile.unlocked_skins())

        # 4. Hybrid Casual MonetizationService: Starter Pack grants Coins, Gems, Remove Ads
        monet = get_monetization()
        self.assertFalse(monet.has_removed_ads())
        res = monet.purchase_pack("starter_pack")
        self.assertTrue(res.success)
        self.assertTrue(monet.has_removed_ads())
        self.assertFalse(monet.purchase_pack("starter_pack").success)  # One-time pack
        ad_res = monet.show_rewarded_ad("double_coins")
        self.assertTrue(ad_res.rewarded)
        self.assertTrue(ad_res.skipped_via_remove_ads)

    def test_fair_falling_meteors_and_score_finish_line_gate(self) -> None:
        from src.entities.boss import BossEntity
        from src.entities.hazards import FallingHazard
        from src.gameplay.story_session import StoryGameSession

        # 1. Boss meteors & FallingHazards MUST always land far ahead of Dino (x >= 500), NEVER on Dino's head!
        boss = BossEntity("chrono_rex")
        meteors = boss._fire_pattern("meteor_rain", game_speed=8.0)
        self.assertGreaterEqual(len(meteors), 2)
        for m in meteors:
            while not m.landed:
                m.update(1 / 60)
            self.assertGreaterEqual(m.x, 550.0, f"Boss meteor landed too close to Dino: x={m.x}")

        fh = FallingHazard(1340.0, speed=8.0, variant="meteor")
        while not fh.landed:
            fh.update(1 / 60)
        self.assertGreaterEqual(fh.x, 500.0, f"FallingHazard landed too close to Dino: x={fh.x}")

        # 2. Story non-boss stage requires reaching target score -> spawns FinishLineGate -> crossing wins!
        sess = StoryGameSession(self.screen, stage_id="1-1")
        while sess.dialogue_phase != "none":
            sess.advance_dialogue()
        self.assertIsNone(sess.finish_gate)
        sess.score = sess.stage.target_value
        sess.update(dt=1 / 60)
        self.assertIsNotNone(sess.finish_gate)
        self.assertFalse(sess.game_won)
        # Scroll gate until Dino crosses it
        for _ in range(300):
            sess.dino.invuln_timer = 1.0
            sess.update(dt=1 / 60)
            if sess.game_won:
                break
        self.assertTrue(sess.finish_gate.crossed)
        self.assertTrue(sess.game_won)
        sess.draw(mouse_pos=(640, 360))
