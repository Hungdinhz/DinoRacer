"""Tests for Story Campaign v2 (60 stages = 6×10, 180 Stars, 12 distinct archetypes,
Mini-Boss X-5 & Chapter Boss X-10, save migration v1->v2, S-curve CampaignScreen nav,
Workshop Upgrades, Daily Quests, 7-Day Login Streak, and Hybrid Casual MonetizationService)."""
from __future__ import annotations

import pygame

from tests._helpers import HeadlessGameTestCase


class TestStoryCampaignAndMetaSystems(HeadlessGameTestCase):
    def test_campaign_60_stages_unique_archetypes_and_cosmic_rex_ending(self) -> None:
        from config.campaign import (
            ARCHETYPE_COLORS,
            BOSS_STAGE_IDS,
            CHAPTERS,
            FINAL_STAGE_ID,
            STAGES,
            STAGES_PER_CHAPTER,
            TOTAL_CAMPAIGN_STARS,
            get_next_stage_id,
            get_stage,
        )
        from src.core.i18n import TRANSLATIONS
        from src.core.storage import get_profile, get_settings

        self.assertEqual(len(CHAPTERS), 6)
        self.assertEqual(STAGES_PER_CHAPTER, 10)
        self.assertEqual(len(STAGES), 60)
        self.assertEqual(TOTAL_CAMPAIGN_STARS, 180)
        self.assertEqual(FINAL_STAGE_ID, "6-10")
        self.assertEqual(BOSS_STAGE_IDS, ("1-10", "2-10", "3-10", "4-10", "5-10", "6-10"))

        # Every stage has unique ID, unique deterministic seed, valid color, and VI/EN i18n keys
        self.assertEqual(len({s.id for s in STAGES}), 60)
        self.assertEqual(len({s.seed for s in STAGES}), 60)
        for st in STAGES:
            self.assertIn(st.archetype, ARCHETYPE_COLORS)
            for lang in ("vi", "en"):
                self.assertIn(st.name_key, TRANSLATIONS[lang], f"Missing {st.name_key} in {lang}")
                for spk_k, dlg_k in st.intro_dialogue + st.outro_dialogue:
                    self.assertIn(spk_k, TRANSLATIONS[lang], f"Missing {spk_k} in {lang}")
                    self.assertIn(dlg_k, TRANSLATIONS[lang], f"Missing {dlg_k} in {lang}")

        # Zero repeated archetypes inside any single chapter; X-5 is mini_boss; X-10 is chapter_boss
        all_seen_archetypes = set()
        for ch in CHAPTERS:
            self.assertEqual(len(ch.stage_ids), 10)
            archs = [get_stage(sid).archetype for sid in ch.stage_ids]
            self.assertEqual(len(set(archs)), 10, f"Duplicate archetype in chapter {ch.number}: {archs}")
            self.assertEqual(archs[4], "mini_boss")
            self.assertEqual(archs[9], "chapter_boss")
            all_seen_archetypes.update(archs)
        self.assertEqual(all_seen_archetypes, set(ARCHETYPE_COLORS.keys()))

        profile = get_profile()
        self.assertTrue(profile.is_stage_unlocked("1-1"))
        self.assertFalse(profile.is_stage_unlocked("1-2"))
        self.assertFalse(profile.is_stage_unlocked("6-10"))

        # Clearing 1-1 unlocks 1-2 and saves stars + rewards
        is_first, _, _ = profile.record_story_stage_clear(
            stage_id="1-1", stars=3, coins_earned=50, gems_earned=5, map_id="valley"
        )
        self.assertTrue(is_first)
        self.assertTrue(profile.is_stage_unlocked("1-2"))
        self.assertEqual(profile.get_stage_stars("1-1"), 3)
        self.assertEqual(profile.total_campaign_stars(), 3)

        # Mini-boss clear counts mini_bosses_defeated WITHOUT polluting the 6 chapter bosses_defeated list
        profile.record_story_stage_clear(
            stage_id="1-5",
            stars=2,
            coins_earned=90,
            gems_earned=8,
            boss_id="storm_roc",
            is_mini_boss=True,
            map_id="valley",
        )
        self.assertNotIn("storm_roc", profile.defeated_bosses())
        self.assertEqual(profile.data["campaign"]["mini_bosses_defeated"], 1)

        # Dev unlock toggle grants access to all 60 stages without altering saved unlock list
        s = get_settings()
        s.dev_unlock_all = True
        self.assertTrue(profile.is_stage_unlocked("6-10"))
        s.dev_unlock_all = False
        self.assertFalse(profile.is_stage_unlocked("6-10"))

        # Clearing final boss 6-10 sets story_cleared=True and grants Cosmic Rex!
        self.assertEqual(get_next_stage_id("1-10"), "2-1")
        self.assertIsNone(get_next_stage_id("6-10"))
        _, _, skin_unlocked = profile.record_story_stage_clear(
            stage_id="6-10",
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

    def test_save_migration_v1_to_v2_preserves_assets_and_resets_campaign(self) -> None:
        from config.campaign import CAMPAIGN_SCHEMA_VERSION
        from src.core.paths import get_user_file
        from src.core.storage import _atomic_write_json, get_profile, reset_stores

        p_path = get_user_file("profile.json")
        legacy_payload = {
            "coins": 540,
            "gems": 42,
            "unlocked_skins": ["dino", "dino2", "ninja_cat"],
            "selected_skin": "ninja_cat",
            "upgrades": {"max_hp": 3, "boss_damage": 2},
            "campaign": {
                "unlocked_stages": ["1-1", "1-2", "1-3", "2-1"],
                "stars": {"1-1": 3, "1-2": 2, "1-3": 3},
                "bosses_defeated": ["storm_roc"],
                "story_cleared": False,
            },
        }
        _atomic_write_json(p_path, legacy_payload, signed=True)
        reset_stores()

        store = get_profile()
        # Legacy wallet, skins, upgrades preserved 100%
        self.assertEqual(store.coins, 540)
        self.assertEqual(store.gems, 42)
        self.assertIn("ninja_cat", store.unlocked_skins())
        self.assertEqual(store.get_upgrade_level("max_hp"), 3)
        self.assertEqual(store.get_upgrade_level("boss_damage"), 2)
        # Legacy 18-stage campaign cleanly migrated to v2 starting at 1-1
        self.assertEqual(store.data["campaign"]["version"], CAMPAIGN_SCHEMA_VERSION)
        self.assertEqual(store.data["campaign"]["unlocked_stages"], ["1-1"])
        self.assertEqual(store.data["campaign"]["stars"], {})
        self.assertEqual(store.data["campaign"]["bosses_defeated"], [])
        self.assertFalse(store.is_story_cleared())

        # Reloading migrated v2 save does NOT reset new progress again!
        store.record_story_stage_clear("1-1", stars=3, coins_earned=30, gems_earned=2, map_id="valley")
        reset_stores()
        reloaded = get_profile()
        self.assertEqual(reloaded.get_stage_stars("1-1"), 3)
        self.assertTrue(reloaded.is_stage_unlocked("1-2"))

    def test_boss_battle_counter_orb_sword_parry_revive_and_victory(self) -> None:
        from src.entities.items import CounterOrbItem
        from src.entities.projectiles import BossProjectile
        from src.gameplay.story_session import StoryGameSession

        sess = StoryGameSession(self.screen, stage_id="1-10")
        # Draw intro dialogue & verify SKIP button click hit-test works
        sess.draw(mouse_pos=(640, 360))
        self.assertEqual(sess.dialogue_phase, "intro")
        skip_center = sess.ui.overlays.dialogue_skip_rect.center
        self.assertTrue(sess.ui.is_dialogue_skip_clicked(skip_center))
        sess.skip_dialogue()
        self.assertEqual(sess.dialogue_phase, "none")

        self.assertIsNotNone(sess.boss)
        self.assertFalse(sess.boss.is_mini)
        self.assertFalse(sess.boss.single_phase)
        sess.boss.entering = False
        sess.boss.x = sess.boss.target_x

        # 1. CounterOrb spawns homing shot that damages Boss
        start_hp = sess.boss.hp
        orb = CounterOrbItem(sess.dino.x + 8, 0.0, ground_y=int(sess.dino.y + sess.dino.height + 24), y_offset=0.0)
        orb.world_static = True
        orb.base_y = sess.dino.y + 12.0
        orb.y = orb.base_y
        sess.items = [orb]
        sess.check_items()
        self.assertEqual(len(sess.hero_projectiles), 1)
        for _ in range(140):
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
            world_space=True,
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

    def test_all_new_stage_archetypes_modifiers_and_rendering(self) -> None:
        from config.campaign import get_boss_spec
        from src.gameplay.story_session import StoryGameSession

        # coin_rush (1-2): higher coin rate & collect_coins goal
        s_coin = StoryGameSession(self.screen, stage_id="1-2")
        self.assertGreater(s_coin._coin_rate_mult, 2.0)
        s_coin.coins_earned = s_coin.stage.target_value
        self.assertTrue(s_coin._is_mission_objective_met())
        s_coin.draw()

        # sky_raid (1-3): high aerial_bias & dodge_aerial goal
        s_sky = StoryGameSession(self.screen, stage_id="1-3")
        self.assertGreaterEqual(s_sky._aerial_bias, 0.75)
        s_sky.aerials_dodged = s_sky.stage.target_value
        self.assertTrue(s_sky._is_mission_objective_met())
        s_sky.draw()

        # slash_arena (1-4): starts with 3 swords & 40% skill energy
        s_slash = StoryGameSession(self.screen, stage_id="1-4")
        self.assertGreaterEqual(s_slash.dino.sword_charges, 3)
        self.assertAlmostEqual(s_slash.skill.energy, s_slash.skill.max_energy * 0.40, delta=1.0)
        s_slash.obstacles_destroyed = s_slash.stage.target_value
        self.assertTrue(s_slash._is_mission_objective_met())
        s_slash.draw()

        # mini_boss (1-5): reduced HP (~58%), upgraded 2-phase (enrages <= 50% HP!)
        s_mini = StoryGameSession(self.screen, stage_id="1-5")
        s_mini.skip_dialogue()
        self.assertIsNotNone(s_mini.boss)
        self.assertTrue(s_mini.boss.is_mini)
        self.assertLess(s_mini.boss.max_hp, get_boss_spec("storm_roc").max_hp)
        s_mini.boss.take_damage(s_mini.boss.max_hp - 5)
        self.assertTrue(s_mini.boss.enraged)
        self.assertEqual(s_mini.boss.phase, 2)
        s_mini.draw()

        # time_rush (1-6): countdown triggers timeout, revive grants +18s
        s_time = StoryGameSession(self.screen, stage_id="1-6")
        self.assertGreater(s_time.stage_time_limit, 0.0)
        s_time.stage_time_remaining = 0.01
        s_time.update(dt=0.05)
        self.assertTrue(s_time.game_over)
        self.assertTrue(s_time.ended_by_timeout)
        self.assertTrue(s_time.revive_player())
        self.assertGreaterEqual(s_time.stage_time_remaining, 17.5)
        s_time.draw()

        # hazard_gauntlet (1-7): elevated hazard_rate & dodge_obstacles goal
        s_haz = StoryGameSession(self.screen, stage_id="1-7")
        self.assertGreaterEqual(s_haz.hazard_spawn_rate, 0.60)
        s_haz.obstacles_dodged = s_haz.stage.target_value
        self.assertTrue(s_haz._is_mission_objective_met())

        # fever_storm (1-8): boosted FEVER gauge fill multiplier
        s_fev = StoryGameSession(self.screen, stage_id="1-8")
        self.assertGreater(s_fev.fever.gain_mult, 1.5)
        s_fev.fever.add_gauge(20.0)
        self.assertGreater(s_fev.fever.gauge, 30.0)
        s_fev.draw()

        # sudden_death (1-9 & 5-9): hp_override + starting shield
        s_sd1 = StoryGameSession(self.screen, stage_id="1-9")
        self.assertEqual(s_sd1.max_hp, 2)
        self.assertTrue(s_sd1.dino.has_shield)
        s_sd5 = StoryGameSession(self.screen, stage_id="5-9")
        self.assertEqual(s_sd5.max_hp, 1)
        self.assertTrue(s_sd5.dino.has_shield)

        # night_raid (2-4): spotlight renders cleanly before HUD
        s_night = StoryGameSession(self.screen, stage_id="2-4")
        self.assertTrue(s_night.stage.modifiers.night_mode)
        s_night.draw()
        self.assertIsNotNone(s_night._night_surface)

        # turbo_run (3-6): boosted min target speed & wider gap_mult
        s_turbo = StoryGameSession(self.screen, stage_id="3-6")
        self.assertGreater(s_turbo._gap_mult, 1.2)
        self.assertGreater(s_turbo._compute_target_speed(7.5), 9.0)

    def test_campaign_screen_s_curve_navigation_and_dev_toggle(self) -> None:
        from src.core.storage import get_settings
        from src.ui.screens.campaign_screen import (
            draw_campaign_screen,
            handle_campaign_click,
            handle_campaign_key,
        )
        from src.ui.screens.menu_router import MenuRouter

        router = MenuRouter(self.screen)
        router.state = "campaign"
        router.campaign_chapter = 0
        router.campaign_stage_idx = 0
        draw_campaign_screen(router, mouse_pos=(640, 360))
        self.assertEqual(len(router._campaign_chapter_rects), 6)
        self.assertEqual(len(router._campaign_stage_rects), 10)

        # S-curve keyboard nav: 0 -> RIGHT -> 1 -> DOWN -> 8 -> LEFT -> 9 (Stage 1-10!) -> UP -> 0
        handle_campaign_key(router, pygame.K_RIGHT)
        self.assertEqual(router.campaign_stage_idx, 1)
        handle_campaign_key(router, pygame.K_DOWN)
        self.assertEqual(router.campaign_stage_idx, 8)
        handle_campaign_key(router, pygame.K_LEFT)
        self.assertEqual(router.campaign_stage_idx, 9)
        handle_campaign_key(router, pygame.K_UP)
        self.assertEqual(router.campaign_stage_idx, 0)

        # Chapter switching via E / Q
        handle_campaign_key(router, pygame.K_e)
        self.assertEqual(router.campaign_chapter, 1)
        handle_campaign_key(router, pygame.K_q)
        self.assertEqual(router.campaign_chapter, 0)

        # Enter launches unlocked Stage 1-1
        self.assertEqual(handle_campaign_key(router, pygame.K_RETURN), "Story:1-1")

        # Clicking already-selected unlocked node 1-1 launches immediately
        hit_r0 = router._campaign_stage_rects[0][0]
        self.assertEqual(handle_campaign_click(router, hit_r0.center), "Story:1-1")

        # F9 toggles dev unlock all cleanly
        s = get_settings()
        self.assertFalse(s.dev_unlock_all)
        handle_campaign_key(router, pygame.K_F9)
        self.assertTrue(s.dev_unlock_all)
        handle_campaign_key(router, pygame.K_F9)
        self.assertFalse(s.dev_unlock_all)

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

        # 2. Story Platformer non-boss stage has GoalFlagpole -> mission met + grabbing & sliding wins!
        sess = StoryGameSession(self.screen, stage_id="1-1")
        while sess.dialogue_phase != "none":
            sess.advance_dialogue()
        self.assertIsNotNone(sess.finish_gate)
        self.assertFalse(sess.finish_gate.reached)
        self.assertFalse(sess.game_won)
        # Fulfill stage 1-1 score mission so flagpole unlocks!
        sess.score = sess.stage.target_value
        flag = sess.finish_gate
        sess.dino.x = flag.x - sess.dino.width * 0.5
        sess.dino.y = flag.ground_y - flag.height + 24.0
        for _ in range(120):
            sess.dino.invuln_timer = 1.0
            sess.update(dt=1 / 60)
            if sess.game_won:
                break
        self.assertTrue(flag.reached)
        self.assertTrue(flag.crossed)
        self.assertGreater(flag.bonus_ratio, 0.75)
        self.assertTrue(sess.game_won)
        sess.draw(mouse_pos=(640, 360))
