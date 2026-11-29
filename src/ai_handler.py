"""
AI Handler - Điều phối NEAT Training (AI Lab PC) và cung cấp lớp tương thích cho PVE.
Runtime gameplay sử dụng hoàn toàn src.ai_inference (JSON thuần Python, không pickle/sklearn).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config.settings import (
    SCREEN_WIDTH,
    GROUND_Y,
    INITIAL_SCORE,
    SPEED_INCREASE_INTERVAL,
    SPEED_INCREASE_AMOUNT,
    MIN_OBSTACLE_SPAWN_DISTANCE,
    OBSTACLE_SPEED_MIN,
    OBSTACLE_SPEED_MAX,
)
from src.ai_inference import (
    AIOpponent,
    PureNeatNetwork,
    clear_ai_model_cache,
    extract_ai_features,
    load_neat_json_network,
)
from src.paths import get_resource_path, get_user_file


def get_config_path() -> str:
    return str(get_resource_path("config", "neat-config.txt"))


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
            act_name = str(ng.activation) if ng is not None else getattr(act_fn, "__name__", "tanh").replace("_activation", "")
            agg_name = str(ng.aggregation) if ng is not None else getattr(agg_fn, "__name__", "sum").replace("_aggregation", "")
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
    """Lưu NEAT genome sang JSON an toàn (không dùng pickle)."""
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
    """Trả về (PureNeatNetwork, None) từ JSON an toàn (tương thích caller cũ)."""
    return load_neat_json_network(), None


def _get_inputs_from_lane(lane) -> list[float]:
    return extract_ai_features(lane.dino, lane.obstacles, lane.game_speed, ground_y=lane.dino.ground_y)


def _get_inputs(dino, obstacles, game_speed: float, ground_y: float | None = None) -> list[float]:
    return extract_ai_features(dino, obstacles, game_speed, ground_y=ground_y)


def eval_genome(genome, config) -> float:
    """Đánh giá 1 genome ở chế độ không giao diện (tắt âm thanh)."""
    import neat
    from src.dino import Dino
    from src.obstacle import create_obstacle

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
                speed_bonus = (game_speed - OBSTACLE_SPEED_MIN) / max(1e-6, OBSTACLE_SPEED_MAX - OBSTACLE_SPEED_MIN)
                return float(frames_survived) * 0.2 + score * 10.0 * (1.0 + speed_bonus)

    speed_bonus = (game_speed - OBSTACLE_SPEED_MIN) / max(1e-6, OBSTACLE_SPEED_MAX - OBSTACLE_SPEED_MIN)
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
