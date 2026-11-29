"""
NEAT Visual Training - Huấn luyện AI trực quan cho PC AI Lab.
Đã sửa: không tạo thư mục khi import, nhấn ESC thoát sạch không crash, nhấn R reset thật sự,
dùng background cache, không nhân bản reporter, dùng extract_ai_features() thống nhất và xuất JSON.
"""
from __future__ import annotations

import asyncio
import pygame
import neat

from config.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    FPS,
    GROUND_Y,
    DINO_X,
    INITIAL_SCORE,
    SPEED_INCREASE_INTERVAL,
    SPEED_INCREASE_AMOUNT,
    MIN_OBSTACLE_SPAWN_DISTANCE,
    OBSTACLE_SPEED_MIN,
    OBSTACLE_SPEED_MAX,
)
from src.ai_handler import export_neat_genome_to_json
from src.ai_inference import extract_ai_features
from src.dino import Dino
from src.display_manager import get_display_manager, present_frame
from src.obstacle import create_obstacle
from src.utils import get_cached_font, get_gradient_bg, get_overlay_surface

SKY_TOP = (24, 24, 54)
SKY_BOT = (72, 46, 98)
GROUND_COL = (46, 38, 66)
GROUND_LN = (95, 75, 130)
TEXT_COL = (230, 230, 255)


class _AbortTraining(Exception):
    """Ngoại lệ nội bộ để dừng gọn population.run() khi người dùng nhấn ESC."""


def _rank_color(rank: int, total: int) -> tuple[int, int, int]:
    t = rank / max(total - 1, 1)
    return (int(50 + 205 * t), int(220 - 180 * t), int(50 + 50 * (1 - t)))


class NeatVisualTrainer:
    """Chạy NEAT training với hình ảnh trực quan trên virtual canvas 1280x720."""

    def __init__(self, screen: pygame.Surface, config) -> None:
        self.screen = screen
        self.config = config
        self.clock = pygame.time.Clock()
        self.dm = get_display_manager()

        self.font_hud = get_cached_font("vn", 22, bold=True)
        self.font_small = get_cached_font("vn", 17)
        self.font_title = get_cached_font("vn", 28, bold=True)

        self.generation = 0
        self.best_fitness = 0.0
        self.best_score = 0
        self.winner_genome = None
        self.user_quit_app = False
        self.reset_requested = False

    def eval_genomes_visual(self, genomes, config) -> None:
        self.generation += 1

        nets = []
        dinos = []
        fitnesses = []
        for gid, genome in genomes:
            genome.fitness = 0.0
            net = neat.nn.FeedForwardNetwork.create(genome, config)
            nets.append((gid, genome, net))
            dinos.append(Dino(silent=True))
            fitnesses.append(0.0)

        alive = list(range(len(dinos)))
        obstacles = []
        score = INITIAL_SCORE
        game_speed = OBSTACLE_SPEED_MIN
        last_obs_x = SCREEN_WIDTH
        frame = 0
        ground_off = 0.0
        bg_surf = get_gradient_bg(SCREEN_WIDTH, GROUND_Y, bg_index=77, top_color=SKY_TOP, bottom_color=SKY_BOT)
        panel_bg = get_overlay_surface(390, 148, (12, 14, 34, 210))

        running = True
        while running and alive:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)

            for event in pygame.event.get():
                if self.dm.handle_window_event(event):
                    continue
                if event.type == pygame.QUIT:
                    self.user_quit_app = True
                    raise _AbortTraining()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        raise _AbortTraining()
                    if event.key == pygame.K_s:
                        running = False
                        break
                    if event.key == pygame.K_r:
                        self.reset_requested = True
                        raise _AbortTraining()

            if not running:
                break

            if not obstacles or last_obs_x <= SCREEN_WIDTH - MIN_OBSTACLE_SPAWN_DISTANCE:
                obs = create_obstacle(SCREEN_WIDTH + 50, min(game_speed, OBSTACLE_SPEED_MAX), silent=True)
                obstacles.append(obs)
                last_obs_x = obs.x

            for idx in alive:
                _, _, net = nets[idx]
                d = dinos[idx]
                inputs = extract_ai_features(d, obstacles, game_speed, ground_y=GROUND_Y)
                out = net.activate(inputs)
                if out[0] > 0.5:
                    d.jump()
                d.set_duck(len(out) > 1 and out[1] > 0.5)
                d.update(jump_held=False, dt=dt)

            for obs in obstacles:
                obs.update(dt=dt)
                if obs.x + obs.width < DINO_X and not obs.passed:
                    obs.passed = True
                    score += 1

            obstacles = [o for o in obstacles if not o.is_off_screen()]
            if obstacles:
                last_obs_x = max(o.x for o in obstacles)

            game_speed = min(
                OBSTACLE_SPEED_MIN + (score // SPEED_INCREASE_INTERVAL) * SPEED_INCREASE_AMOUNT,
                OBSTACLE_SPEED_MAX,
            )

            margin = 4
            for idx in list(alive):
                d = dinos[idx]
                dr = d.get_rect().inflate(-margin * 2, -margin * 2)
                for obs in obstacles:
                    if dr.colliderect(obs.get_rect().inflate(-margin, -margin)):
                        _, genome, _ = nets[idx]
                        genome.fitness = frame * 0.2 + score * 10.0
                        fitnesses[idx] = genome.fitness
                        alive.remove(idx)
                        break

            for idx in alive:
                _, genome, _ = nets[idx]
                genome.fitness = frame * 0.2 + score * 10.0
                fitnesses[idx] = genome.fitness

            ground_off = (ground_off + game_speed * (dt * 60.0)) % 64
            self._draw(bg_surf, panel_bg, dinos, alive, fitnesses, obstacles, score, game_speed, ground_off)
            present_frame()
            frame += 1

        for _, genome, _ in nets:
            if (genome.fitness or 0.0) > self.best_fitness:
                self.best_fitness = float(genome.fitness or 0.0)
                self.best_score = score
                self.winner_genome = genome

        if self.winner_genome is not None:
            export_neat_genome_to_json(self.winner_genome, self.config)

    def _draw(self, bg_surf, panel_bg, dinos, alive, fitnesses, obstacles, score, speed, ground_off) -> None:
        self.screen.blit(bg_surf, (0, 0))
        pygame.draw.rect(self.screen, GROUND_COL, (0, GROUND_Y, SCREEN_WIDTH, SCREEN_HEIGHT - GROUND_Y))
        pygame.draw.line(self.screen, GROUND_LN, (0, GROUND_Y), (SCREEN_WIDTH, GROUND_Y), 3)
        for gx in range(-int(ground_off), SCREEN_WIDTH, 64):
            pygame.draw.line(self.screen, (68, 54, 96), (gx, GROUND_Y + 18), (gx + 28, GROUND_Y + 18), 2)

        for obs in obstacles:
            obs.draw(self.screen)

        # Vẽ tối đa 25 dino còn sống đại diện để giữ 60 FPS mượt
        ranked = sorted(alive, key=lambda idx: fitnesses[idx], reverse=True)
        total_alive = len(ranked)
        for rank, idx in enumerate(ranked[:25]):
            d = dinos[idx]
            rect = d.get_rect()
            col = _rank_color(rank, min(total_alive, 25))
            pygame.draw.rect(self.screen, col, rect, border_radius=6)
            pygame.draw.rect(self.screen, (255, 255, 255), rect, 2 if rank == 0 else 1, border_radius=6)

        self.screen.blit(panel_bg, (18, 16))
        pygame.draw.rect(self.screen, (140, 120, 220), (18, 16, 390, 148), 2, border_radius=10)
        lines = [
            f"NEAT AI LAB  |  Gen {self.generation}",
            f"Alive: {len(alive)} / {len(dinos)}   Score: {score}",
            f"Best Fitness: {self.best_fitness:.1f}   Speed: {speed:.1f}",
            "S: Skip Gen  |  R: Reset  |  ESC: Menu",
        ]
        for i, line in enumerate(lines):
            font = self.font_hud if i == 0 else self.font_small
            col = (255, 215, 90) if i == 0 else TEXT_COL
            surf = font.render(line, True, col)
            self.screen.blit(surf, (32, 28 + i * 31))


def run_neat_visual(screen: pygame.Surface, config_path: str, generations: int = 50):
    """Chạy NEAT Visual Training an toàn. Nhấn ESC sẽ dừng gọn và trả về (winner, config)."""
    config = neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        config_path,
    )

    while True:
        trainer = NeatVisualTrainer(screen, config)
        population = neat.Population(config)
        try:
            winner = population.run(trainer.eval_genomes_visual, generations)
            if winner:
                export_neat_genome_to_json(winner, config)
            return winner, config, trainer.user_quit_app
        except _AbortTraining:
            if trainer.reset_requested:
                continue
            if trainer.winner_genome is not None:
                export_neat_genome_to_json(trainer.winner_genome, config)
            return trainer.winner_genome, config, trainer.user_quit_app
