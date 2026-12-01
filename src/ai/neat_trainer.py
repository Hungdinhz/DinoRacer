"""
NEAT Trainer - Điều phối huấn luyện NEAT (headless & visual) cho PC AI Lab.
Hợp nhất logic train headless và trực quan hóa thế hệ; xuất trực tiếp ra JSON an toàn.
`neat-python` được import trễ (lazy import) để không ảnh hưởng runtime Web/Mobile.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pygame

from config.settings import (
    DINO_X,
    FPS,
    GROUND_Y,
    INITIAL_SCORE,
    MIN_OBSTACLE_SPAWN_DISTANCE,
    OBSTACLE_SPEED_MAX,
    OBSTACLE_SPEED_MIN,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SPEED_INCREASE_AMOUNT,
    SPEED_INCREASE_INTERVAL,
)
from src.ai.inference import (
    AIOpponent,
    clear_ai_model_cache,
    extract_ai_features,
    load_neat_json_network,
)
from src.core.display import get_display_manager, present_frame
from src.core.paths import get_resource_path, get_user_file
from src.core.utils import get_cached_font, get_gradient_bg, get_overlay_surface
from src.entities.dino import Dino
from src.entities.obstacle import create_obstacle

SKY_TOP = (24, 24, 54)
SKY_BOT = (72, 46, 98)
GROUND_COL = (46, 38, 66)
GROUND_LN = (95, 75, 130)
TEXT_COL = (230, 230, 255)


def get_config_path() -> str:
    return str(get_resource_path("config", "neat_config.txt"))


def get_neat_json_user_path() -> Path:
    return get_user_file("models", "neat_best.json")


def export_neat_genome_to_json(genome, config, out_path: Path | None = None) -> bool:
    """Chuyển trực tiếp NEAT genome sang JSON an toàn và xóa cache runtime để dùng ngay."""
    import neat

    if out_path is None:
        out_path = get_neat_json_user_path()
    try:
        ref_net = neat.nn.FeedForwardNetwork.create(genome, config)
        node_evals = []
        for node_id, act_fn, agg_fn, bias, response, links in ref_net.node_evals:
            ng = genome.nodes.get(node_id)
            act_name = (
                str(ng.activation)
                if ng is not None
                else getattr(act_fn, "__name__", "tanh").replace("_activation", "")
            )
            agg_name = (
                str(ng.aggregation)
                if ng is not None
                else getattr(agg_fn, "__name__", "sum").replace("_aggregation", "")
            )
            node_evals.append(
                {
                    "node": int(node_id),
                    "activation": act_name,
                    "aggregation": agg_name,
                    "bias": float(bias),
                    "response": float(response),
                    "links": [[int(src), float(w)] for src, w in links],
                }
            )
        spec = {
            "format": "dinoracer_neat_v1",
            "input_nodes": [int(k) for k in ref_net.input_nodes],
            "output_nodes": [int(k) for k in ref_net.output_nodes],
            "node_evals": node_evals,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2)
        clear_ai_model_cache()
        return True
    except Exception:
        return False


def save_genome(genome, config=None) -> bool:
    """Lưu NEAT genome sang JSON an toàn."""
    if config is None:
        try:
            import neat

            config = neat.Config(
                neat.DefaultGenome,
                neat.DefaultReproduction,
                neat.DefaultSpeciesSet,
                neat.DefaultStagnation,
                get_config_path(),
            )
        except Exception:
            return False
    return export_neat_genome_to_json(genome, config)


def load_genome():
    """Trả về (PureNeatNetwork, None) từ JSON an toàn."""
    return load_neat_json_network(), None


def eval_genome(genome, config) -> float:
    """Đánh giá 1 genome ở chế độ headless (không giao diện, tắt âm thanh)."""
    import neat

    net = neat.nn.FeedForwardNetwork.create(genome, config)
    dino = Dino(silent=True)
    obstacles = []
    score = INITIAL_SCORE
    game_speed = OBSTACLE_SPEED_MIN
    last_obstacle_x = SCREEN_WIDTH
    frames_survived = 0

    for i in range(3600):
        frames_survived = i
        inputs = extract_ai_features(dino, obstacles, game_speed, ground_y=GROUND_Y)
        output = net.activate(inputs)
        jump = output[0] if len(output) > 0 else 0.0
        duck = output[1] if len(output) > 1 else 0.0
        if jump > 0.5:
            dino.jump()
        dino.set_duck(duck > 0.5)
        dino.update(jump_held=False, dt=1.0 / 60.0)

        if not obstacles or last_obstacle_x <= SCREEN_WIDTH - MIN_OBSTACLE_SPAWN_DISTANCE:
            obs = create_obstacle(SCREEN_WIDTH + 50, min(game_speed, OBSTACLE_SPEED_MAX), silent=True)
            obstacles.append(obs)
            last_obstacle_x = obs.x

        for obs in obstacles:
            obs.update(dt=1.0 / 60.0)
            if obs.x + obs.width < dino.x and not obs.passed:
                obs.passed = True
                score += 1

        obstacles = [o for o in obstacles if not o.is_off_screen()]
        if obstacles:
            last_obstacle_x = max(o.x for o in obstacles)

        game_speed = min(
            OBSTACLE_SPEED_MIN + (score // SPEED_INCREASE_INTERVAL) * SPEED_INCREASE_AMOUNT,
            OBSTACLE_SPEED_MAX,
        )

        dino_rect = dino.get_rect().inflate(-6, -6)
        for obs in obstacles:
            if dino_rect.colliderect(obs.get_rect().inflate(-4, -4)):
                speed_bonus = (game_speed - OBSTACLE_SPEED_MIN) / max(
                    1e-6, OBSTACLE_SPEED_MAX - OBSTACLE_SPEED_MIN
                )
                return float(frames_survived) * 0.2 + score * 10.0 * (1.0 + speed_bonus)

    speed_bonus = (game_speed - OBSTACLE_SPEED_MIN) / max(
        1e-6, OBSTACLE_SPEED_MAX - OBSTACLE_SPEED_MIN
    )
    return float(frames_survived) * 0.2 + score * 10.0 * (1.0 + speed_bonus)


def eval_genomes(genomes, config) -> None:
    for _, genome in genomes:
        genome.fitness = eval_genome(genome, config)


def run_neat_training(generations: int = 20):
    """Chạy NEAT training không giao diện (PC AI Lab)."""
    import neat

    config = neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        get_config_path(),
    )
    population = neat.Population(config)
    population.add_reporter(neat.StdOutReporter(True))
    winner = population.run(eval_genomes, generations)
    if winner:
        export_neat_genome_to_json(winner, config)
    return winner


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
        import neat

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

    def _draw(
        self, bg_surf, panel_bg, dinos, alive, fitnesses, obstacles, score, speed, ground_off
    ) -> None:
        self.screen.blit(bg_surf, (0, 0))
        pygame.draw.rect(self.screen, GROUND_COL, (0, GROUND_Y, SCREEN_WIDTH, SCREEN_HEIGHT - GROUND_Y))
        pygame.draw.line(self.screen, GROUND_LN, (0, GROUND_Y), (SCREEN_WIDTH, GROUND_Y), 3)
        for gx in range(-int(ground_off), SCREEN_WIDTH, 64):
            pygame.draw.line(self.screen, (68, 54, 96), (gx, GROUND_Y + 18), (gx + 28, GROUND_Y + 18), 2)

        for obs in obstacles:
            obs.draw(self.screen)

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


def run_neat_visual(screen: pygame.Surface, config_path: str | None = None, generations: int = 50):
    """Chạy NEAT Visual Training an toàn. Nhấn ESC sẽ dừng gọn và trả về (winner, config, user_quit)."""
    import neat

    cfg_path = config_path or get_config_path()
    config = neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        cfg_path,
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


class HybridAI:
    """Lớp tương thích bọc AIOpponent (không phụ thuộc pickle/sklearn)."""

    def __init__(self, difficulty: str = "medium") -> None:
        self._opponent = AIOpponent(ai_type="hybrid", difficulty=difficulty)

    def predict(self, inputs: Any) -> tuple[int, int]:
        j, d = self._opponent._raw_scores(inputs)
        jump = 1 if j >= 0.5 else 0
        duck = 1 if d >= 0.5 else 0
        if jump and duck:
            duck = 0
        return (jump, duck)


def get_hybrid_ai(difficulty: str = "medium") -> AIOpponent:
    return AIOpponent(ai_type="hybrid", difficulty=difficulty)
