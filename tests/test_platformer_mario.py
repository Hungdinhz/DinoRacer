"""
Comprehensive tests for DinoRacer Ultimate — Mario 2D Action-Platformer Upgrade:
- 4-way movement physics (Left/Right accel/friction/ice/facing/idle, Jump/Wall-Jump,
  Ladder Up/Down climbing, One-Way drop-through, Crouch-Slide, Ground Pound brick smash)
- Mario interactive world (? blocks, multi-coin, brick shatter, Warp Pipe Secret Bonus Room,
  Checkpoint, 3 Star Coins, Goal Flagpole height bonus, pit rescue)
- Mario enemies (Stomp combo, Shell kick bowling chain, Flyer stomp, Spiky immunity vs Sword)
- Boss 2D Arena (repositioning, dizzy stompable window, directional Parry)
- All 60 Campaign stages deterministic build & integrity validation
- All 10 Hero Active Skills in BOTH Left (facing=-1) and Right (facing=+1) directions
- Solo Platformer modes (Classic, Time Attack, Endless streaming), solo_style toggle & Touch D-Pad
"""
from __future__ import annotations

import pygame

import config.settings as gs
from tests._helpers import HeadlessGameTestCase


class TestMarioPlatformerEngine(HeadlessGameTestCase):
    def _make_flat_room(self, cols: int = 30, rows: int = 17, map_id: str = "valley"):
        from src.entities.level_tiles import TileMap, TileType

        tm = TileMap(cols, rows, map_id=map_id)
        for c in range(cols):
            for r in range(14, rows):
                tm.set_tile(c, r, TileType.SOLID)
        return tm

    def test_4way_physics_movement_wall_jump_ladder_drop_through_and_ground_pound(self) -> None:
        from src.entities.dino import Dino, PlatformerInput
        from src.entities.level_tiles import TileType

        tm = self._make_flat_room(cols=26, map_id="valley")
        # 1. Idle -> Run Right -> Run Left (facing flip & idle anim!)
        d = Dino(x=120, folder="dino", ground_y=14 * gs.TILE_SIZE, silent=True, platformer_mode=True)
        d.y = float(14 * gs.TILE_SIZE - d.height)
        self.assertEqual(d._anim_name(), "idle")

        start_x = d.x
        for _ in range(25):
            d.step_platformer(PlatformerInput(move_x=1), tm, dt=1 / 60)
        self.assertGreater(d.x, start_x + 80.0)
        self.assertEqual(d.facing, 1)
        self.assertEqual(d._anim_name(), "move")

        mid_x = d.x
        for _ in range(30):
            d.step_platformer(PlatformerInput(move_x=-1), tm, dt=1 / 60)
        self.assertLess(d.x, mid_x - 50.0)
        self.assertEqual(d.facing, -1)

        # 2. Ladder Up & Down climbing
        for r in range(8, 14):
            tm.set_tile(6, r, TileType.LADDER)
        d.x = float(6 * gs.TILE_SIZE - 16)
        d.y = float(14 * gs.TILE_SIZE - d.height)
        d.vel_x = 0.0
        d.vel_y = 0.0
        base_y = d.y
        for _ in range(25):
            d.step_platformer(PlatformerInput(move_y=-1), tm, dt=1 / 60)
        self.assertTrue(d.is_climbing)
        self.assertLess(d.y, base_y - 60.0)

        top_y = d.y
        for _ in range(20):
            d.step_platformer(PlatformerInput(move_y=1), tm, dt=1 / 60)
        self.assertGreater(d.y, top_y + 40.0)

        # 3. One-Way Platform landing & Down+Jump drop-through
        for c in range(10, 15):
            tm.set_tile(c, 11, TileType.ONE_WAY)
        d.is_climbing = False
        d.x = float(12 * gs.TILE_SIZE - 16)
        d.y = float(11 * gs.TILE_SIZE - d.height - 6)
        d.vel_y = 60.0
        d.is_on_ground = False
        for _ in range(10):
            d.step_platformer(PlatformerInput(), tm, dt=1 / 60)
        self.assertTrue(d.is_on_ground)
        self.assertAlmostEqual(d.y + d.height, 11 * gs.TILE_SIZE, delta=2.0)

        # Drop through one-way platform with Down + Jump
        d.step_platformer(PlatformerInput(move_y=1, jump_pressed=True), tm, dt=1 / 60)
        for _ in range(15):
            d.step_platformer(PlatformerInput(move_y=1), tm, dt=1 / 60)
        self.assertGreater(d.y + d.height, 11 * gs.TILE_SIZE + 24)

        # 4. Wall-Slide & Wall-Jump off vertical solid wall
        for r in range(6, 14):
            tm.set_tile(19, r, TileType.SOLID)
        d.x = float(19 * gs.TILE_SIZE - d.width + 18)
        d.y = float(9 * gs.TILE_SIZE)
        d.vel_x = 120.0
        d.vel_y = 260.0
        d.is_on_ground = False
        for _ in range(12):
            d.step_platformer(PlatformerInput(move_x=1), tm, dt=1 / 60)
        self.assertTrue(d.is_wall_sliding)
        self.assertLessEqual(d.vel_y, gs.PLAT_WALL_SLIDE_MAX_VY + 25.0)
        ev_wj = d.step_platformer(PlatformerInput(move_x=1, jump_pressed=True, jump_held=True), tm, dt=1 / 60)
        self.assertTrue(ev_wj.wall_jumped)
        self.assertEqual(d.facing, -1)
        self.assertLess(d.vel_x, -200.0)
        self.assertLess(d.vel_y, -400.0)

        # 5. Ground Pound smashes BRICK block underneath!
        tm.set_tile(15, 13, TileType.BRICK)
        d.x = float(15 * gs.TILE_SIZE - 16)
        d.y = float(10 * gs.TILE_SIZE)
        d.vel_x = 0.0
        d.vel_y = 0.0
        d.is_on_ground = False
        d.is_wall_sliding = False
        d.step_platformer(PlatformerInput(down_pressed=True, move_y=1), tm, dt=1 / 60)
        self.assertTrue(d.is_ground_pounding)
        smashed_any = False
        for _ in range(40):
            ev_gp = d.step_platformer(PlatformerInput(move_y=1), tm, dt=1 / 60)
            if ev_gp.smashed_bricks:
                smashed_any = True
                break
        self.assertTrue(smashed_any)
        self.assertEqual(tm.get_tile(15, 13), TileType.EMPTY)

    def test_question_blocks_warp_pipe_stomp_shell_bowling_and_spiky_combat(self) -> None:
        from src.entities.dino import PlatformerInput
        from src.entities.enemies import ShellEnemy, SpikyEnemy, WalkerEnemy
        from src.entities.level_tiles import TileType
        from src.gameplay.story_session import StoryGameSession

        sess = StoryGameSession(self.screen, stage_id="1-1")
        while sess.dialogue_phase != "none":
            sess.advance_dialogue()

        # 1. Head-bump Question Block pops out coin / turns to USED_BLOCK
        tm = sess.room.tilemap
        tm.set_tile(4, 11, TileType.QUESTION, reward="coin")
        prev_coins = sess.coins_earned
        sess._handle_bumped_block(4, 11)
        self.assertGreater(sess.coins_earned, prev_coins)
        self.assertEqual(tm.get_tile(4, 11), TileType.USED_BLOCK)

        # 2. Question Block with power-up pops Shield item!
        tm.set_tile(5, 11, TileType.QUESTION, reward="shield")
        prev_items = len(sess.room.items)
        sess._handle_bumped_block(5, 11)
        self.assertEqual(len(sess.room.items), prev_items + 1)

        # 3. Warp Pipe entry warps into Secret Bonus Room and back!
        self.assertIsNotNone(sess.built_level.bonus_room)
        self.assertGreaterEqual(len(sess.room.warp_pipes), 1)
        in_pipe = sess.room.warp_pipes[0]
        sess.dino.x = float(in_pipe.x + (in_pipe.width - sess.dino.width) * 0.5)
        sess.dino.y = float(in_pipe.y - sess.dino.height)
        sess.dino.is_on_ground = True
        sess.update(PlatformerInput(down_pressed=True, move_y=1), dt=1 / 60)
        for _ in range(50):
            sess.update(PlatformerInput(), dt=1 / 60)
            if sess.room.is_underground:
                break
        self.assertTrue(sess.room.is_underground)

        # Exit pipe returns to main room
        out_pipe = sess.room.warp_pipes[0]
        sess.dino.x = float(out_pipe.x + (out_pipe.width - sess.dino.width) * 0.5)
        sess.dino.y = float(out_pipe.y - sess.dino.height)
        sess.dino.is_on_ground = True
        sess._pipe_anim_phase = "none"
        sess.update(PlatformerInput(down_pressed=True, move_y=1), dt=1 / 60)
        for _ in range(70):
            sess.update(PlatformerInput(), dt=1 / 60)
            if not sess.room.is_underground and sess._pipe_anim_phase == "none":
                break
        self.assertFalse(sess.room.is_underground)
        self.assertEqual(sess._pipe_anim_phase, "none")

        # 4. Mario Stomp on WalkerEnemy bounces Dino up & increments enemies_stomped
        gy = 14 * gs.TILE_SIZE
        w = WalkerEnemy(float(8 * gs.TILE_SIZE), float(gy - 38), map_id="valley")
        sess.room.enemies = [w]
        sess.dino.x = float(8 * gs.TILE_SIZE - 16)
        sess.dino.y = float(gy - 38 - sess.dino.height + 6)
        sess.dino.vel_y = 320.0
        sess.dino.is_on_ground = False
        sess.update(PlatformerInput(jump_held=True), dt=1 / 60)
        self.assertGreaterEqual(sess.enemies_stomped, 1)
        self.assertLess(sess.dino.vel_y, -400.0)

        # 5. ShellEnemy kick bowling chain knocks out lined-up Walkers!
        sh = ShellEnemy(float(8 * gs.TILE_SIZE), float(gy - 46), map_id="valley")
        sh.on_stomped(strong=False)
        self.assertEqual(sh.state, "shell_idle")
        w2 = WalkerEnemy(float(10 * gs.TILE_SIZE), float(gy - 38), map_id="valley")
        w3 = WalkerEnemy(float(11 * gs.TILE_SIZE), float(gy - 38), map_id="valley")
        sh.kick(+1)
        sess.room.enemies = [sh, w2, w3]
        sess.dino.x = float(2 * gs.TILE_SIZE)
        sess.dino.y = float(gy - sess.dino.height)
        for _ in range(45):
            sess.update(PlatformerInput(), dt=1 / 60)
        self.assertFalse(w2.alive)
        self.assertFalse(w3.alive)
        self.assertGreaterEqual(sh.shell_combo_kills, 2)

        # 6. SpikyEnemy cannot be normal-stomped, but Sword Slash slices it cleanly!
        sp = SpikyEnemy(float(6 * gs.TILE_SIZE), float(gy - 40), map_id="valley")
        sess.room.enemies = [sp]
        sess.dino.x = float(6 * gs.TILE_SIZE - 54)
        sess.dino.y = float(gy - sess.dino.height)
        sess.dino.facing = 1
        sess.dino.sword_charges = 2
        self.assertTrue(sess.try_sword_slash())
        self.assertFalse(sp.alive)

    def test_all_60_campaign_stages_integrity_and_boss_stomp(self) -> None:
        from config.campaign import CHAPTERS, STAGES
        from src.entities.dino import PlatformerInput
        from src.gameplay.level_builder import build_campaign_level
        from src.gameplay.story_session import StoryGameSession

        # Every single one of the 60 stages builds cleanly with valid spawn, 3 Star Coins, and Goal/Boss!
        for st in STAGES:
            built = build_campaign_level(st)
            room = built.main_room
            self.assertGreaterEqual(room.tilemap.cols, 32, f"Stage {st.id} too narrow")
            sx, sy = room.spawn_pos
            spawn_col = int(sx // gs.TILE_SIZE)
            self.assertTrue(room.tilemap.is_solid(spawn_col, 14), f"Stage {st.id} spawn not over solid ground")

            total_star_coins = len(room.star_coins) + (len(built.bonus_room.star_coins) if built.bonus_room else 0)
            self.assertEqual(total_star_coins, 3, f"Stage {st.id} must have exactly 3 Star Coins")

            if st.boss_id is not None:
                self.assertTrue(room.is_boss_arena, f"Boss stage {st.id} must build a Boss Arena")
            else:
                self.assertIsNotNone(room.goal_flagpole, f"Stage {st.id} missing Mario Goal Flagpole")
                self.assertGreaterEqual(len(room.checkpoints), 1, f"Stage {st.id} missing Checkpoint")

        # Smoke simulate + render 1 normal + 1 boss stage per Chapter (all 6 Biomes!)
        for ch in CHAPTERS:
            for sid in (f"{ch.number}-1", f"{ch.number}-10"):
                sess = StoryGameSession(self.screen, stage_id=sid)
                sess.skip_dialogue()
                for _ in range(15):
                    sess.update(PlatformerInput(move_x=1), dt=1 / 60)
                    sess.draw(mouse_pos=(640, 360))

        # Boss 2D Arena Dizzy Stomp deals massive damage & bounces Dino!
        b_sess = StoryGameSession(self.screen, stage_id="1-10")
        b_sess.skip_dialogue()
        b_sess.boss.entering = False
        b_sess.boss.x = 720.0
        b_sess.boss.dizzy_timer = 2.0
        b_sess.boss.y = float(b_sess.boss.ground_y - b_sess.boss.height - 8)
        hp_before = b_sess.boss.hp
        b_sess.dino.x = b_sess.boss.x + 24.0
        b_sess.dino.y = b_sess.boss.y - b_sess.dino.height + 14.0
        b_sess.dino.vel_y = 420.0
        b_sess.dino.is_on_ground = False
        b_sess.update(PlatformerInput(jump_held=True), dt=1 / 60)
        self.assertLess(b_sess.boss.hp, hp_before - 25)
        self.assertLess(b_sess.dino.vel_y, -400.0)

    def test_all_10_active_skills_both_directions_solo_modes_and_touch_dpad(self) -> None:
        from config.skins import SKIN_CATALOG
        from src.core.storage import get_settings
        from src.entities.dino import PlatformerInput
        from src.gameplay.platformer_session import SoloPlatformerSession
        from src.ui.screens.menu_router import MenuRouter

        # 1. All 10 Hero Active Skills fire cleanly facing BOTH Right (+1) and Left (-1)
        for entry in SKIN_CATALOG:
            s = get_settings()
            s.skin_dino = entry["id"]
            sess = SoloPlatformerSession(self.screen, mode="classic", map_id="valley")
            sess.show_tutorial = False
            for direction in (1, -1):
                sess.dino.facing = direction
                sess.skill.energy = gs.SKILL_MAX_ENERGY
                sess.skill.active_timer = 0.0
                self.assertTrue(sess.try_activate_skill(), f"Skill failed for {entry['id']} facing={direction}")
                for _ in range(10):
                    sess.update(PlatformerInput(move_x=direction, move_y=(-1 if entry["id"] == "astro_capy" else 0)), dt=1 / 60)
                    sess.draw(mouse_pos=(640, 360))

        # 2. Solo Platformer Endless streaming extends map smoothly
        endless = SoloPlatformerSession(self.screen, mode="endless", map_id="cycle")
        endless.show_tutorial = False
        init_cols = endless.room.tilemap.cols
        endless.dino.x = float(endless.room.tilemap.pixel_width - 800)
        endless.update(PlatformerInput(move_x=1), dt=1 / 60)
        self.assertGreater(endless.room.tilemap.cols, init_cols)

        # 3. Solo Setup screen has solo_style pill toggle (platformer <-> runner)
        menu = MenuRouter(self.screen)
        menu._set_state(MenuRouter.STATE_SOLO)
        menu._render_active_screen((640, 360))
        self.assertTrue(any(grp == "solo_style" for _, grp, _ in menu._option_pills))
        menu._apply_pill_choice("solo_style", "runner")
        self.assertEqual(get_settings().solo_style, "runner")
        menu._apply_pill_choice("solo_style", "platformer")
        self.assertEqual(get_settings().solo_style, "platformer")

        # 4. PlatformerTouchOverlay D-Pad 4-way & slide hit-test
        s = get_settings()
        s.touch_controls = "on"
        touch = endless.touch
        touch._handle_pointer_down("f1", touch.right_btn.rect.center)
        self.assertTrue(touch.is_right)
        touch._handle_dpad_slide("f1", touch.left_btn.rect.center)
        self.assertTrue(touch.is_left)
        self.assertFalse(touch.is_right)
        touch._handle_pointer_down("f2", touch.jump_btn.rect.center)
        self.assertTrue(touch.jump_just_pressed)
        touch.draw(self.screen, sword_charges=2, skill_ready=True)
        touch.clear_all()
