"""
AI Inference - Bộ suy luận AI 100% Python thuần (không dùng pickle, scikit-learn, numpy hay neat-python).
Hỗ trợ chạy mượt trên Desktop (.exe nhẹ), Web (Pygbag WASM) và Mobile.
Đọc trực tiếp trọng số JSON an toàn trong assets/models/.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any, Sequence

from config.settings import GROUND_Y, OBSTACLE_SPEED_MIN, OBSTACLE_SPEED_MAX
from src.paths import get_resource_path, get_user_file


def extract_ai_features(dino, obstacles, game_speed: float, ground_y: float | None = None) -> list[float]:
    """
    Trích xuất 8 đặc trưng chuẩn hóa thống nhất cho mọi chế độ AI (NEAT, Supervised, Hybrid, DataCollector):
    [dist1, type1, dist2, speed_norm, height_norm, is_jumping, is_ducking, bias]
    """
    if ground_y is None:
        ground_y = getattr(dino, "ground_y", GROUND_Y)

    nearest = None
    second_nearest = None
    min_dist = float("inf")
    second_dist = float("inf")

    for obs in obstacles:
        if obs.x + getattr(obs, "width", 0) > dino.x:
            dist = max(0.0, obs.x - dino.x)
            if dist < min_dist:
                second_dist = min_dist
                second_nearest = nearest
                min_dist = dist
                nearest = obs
            elif dist < second_dist:
                second_dist = dist
                second_nearest = obs

    speed_denom = max(1e-6, OBSTACLE_SPEED_MAX - OBSTACLE_SPEED_MIN)
    speed_norm = max(0.0, min(1.0, (game_speed - OBSTACLE_SPEED_MIN) / speed_denom))
    height_norm = max(0.0, min(1.0, (ground_y - dino.y) / 100.0))
    is_jumping = 1.0 if dino.is_jumping else 0.0
    is_ducking = 1.0 if dino.is_ducking else 0.0

    if nearest is None:
        return [1.0, 0.5, 1.0, speed_norm, height_norm, is_jumping, is_ducking, 0.5]

    from src.obstacle import Bird

    dist1 = max(0.0, min(min_dist / 500.0, 1.0))
    if isinstance(nearest, Bird):
        bird_dist_from_ground = ground_y - nearest.y
        height_ratio = max(0.0, min(bird_dist_from_ground / 130.0, 1.0))
        type1 = 0.3 + height_ratio * 0.7
    else:
        type1 = 0.0

    dist2 = max(0.0, min(second_dist / 500.0, 1.0)) if second_nearest is not None else 1.0
    return [dist1, type1, dist2, speed_norm, height_norm, is_jumping, is_ducking, 0.5]


def _activate_fn(name: str, x: float) -> float:
    if name == "tanh":
        # neat-python uses tanh(2.5 * z) by default
        return math.tanh(max(-60.0, min(60.0, 2.5 * x)))
    if name == "sigmoid":
        z = max(-60.0, min(60.0, 5.0 * x))
        return 1.0 / (1.0 + math.exp(-z))
    if name == "relu":
        return x if x > 0.0 else 0.0
    if name == "clamped":
        return max(-1.0, min(1.0, x))
    return x


def _aggregate_fn(name: str, values: list[float]) -> float:
    if not values:
        return 0.0
    if name == "product":
        prod = 1.0
        for v in values:
            prod *= v
        return prod
    return sum(values)


class PureNeatNetwork:
    """Bộ suy luận mạng FeedForward NEAT viết bằng Python thuần từ JSON."""

    def __init__(self, spec: dict[str, Any]) -> None:
        self.input_nodes: list[int] = list(spec["input_nodes"])
        self.output_nodes: list[int] = list(spec["output_nodes"])
        self.node_evals: list[dict[str, Any]] = list(spec["node_evals"])

    @classmethod
    def from_json_file(cls, path: Path) -> "PureNeatNetwork | None":
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return cls(data)
        except (OSError, json.JSONDecodeError, KeyError, TypeError):
            return None

    def activate(self, inputs: Sequence[float]) -> list[float]:
        values: dict[int, float] = {}
        for idx, node_id in enumerate(self.input_nodes):
            values[node_id] = float(inputs[idx]) if idx < len(inputs) else 0.0

        for node in self.node_evals:
            node_id = node["node"]
            agg_vals = [values.get(src, 0.0) * w for src, w in node["links"]]
            s = _aggregate_fn(node.get("aggregation", "sum"), agg_vals)
            z = float(node.get("bias", 0.0)) + float(node.get("response", 1.0)) * s
            values[node_id] = _activate_fn(node.get("activation", "tanh"), z)

        return [values.get(out_id, 0.0) for out_id in self.output_nodes]


class PureMLPClassifier:
    """Bộ suy luận StandardScaler + MLPClassifier viết bằng Python thuần từ JSON."""

    def __init__(self, spec: dict[str, Any]) -> None:
        self.n_features: int = int(spec["n_features"])
        self.feature_indices: list[int] = list(spec.get("feature_indices", list(range(self.n_features))))
        self.mean: list[float] = [float(x) for x in spec["scaler_mean"]]
        self.scale: list[float] = [float(x) if abs(float(x)) > 1e-12 else 1.0 for x in spec["scaler_scale"]]
        self.coefs: list[list[list[float]]] = spec["coefs"]
        self.intercepts: list[list[float]] = spec["intercepts"]
        self.activation: str = spec.get("activation", "relu")
        self.out_activation: str = spec.get("out_activation", "logistic")

    def predict_proba_positive(self, full_inputs: Sequence[float]) -> float:
        x = [
            (float(full_inputs[i]) - self.mean[k]) / self.scale[k]
            for k, i in enumerate(self.feature_indices)
        ]

        n_layers = len(self.coefs)
        for layer_idx in range(n_layers):
            w = self.coefs[layer_idx]
            b = self.intercepts[layer_idx]
            out_dim = len(b)
            nxt = [0.0] * out_dim
            for j in range(out_dim):
                acc = float(b[j])
                for i, xi in enumerate(x):
                    acc += xi * float(w[i][j])
                nxt[j] = acc
            if layer_idx < n_layers - 1:
                if self.activation == "relu":
                    x = [v if v > 0.0 else 0.0 for v in nxt]
                elif self.activation == "tanh":
                    x = [math.tanh(max(-60.0, min(60.0, v))) for v in nxt]
                else:
                    x = [1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, v)))) for v in nxt]
            else:
                x = nxt

        if len(x) == 1:
            z = max(-60.0, min(60.0, x[0]))
            return 1.0 / (1.0 + math.exp(-z))
        # Softmax for 2+ classes -> return class 1 prob
        m = max(x)
        exps = [math.exp(max(-60.0, v - m)) for v in x]
        total = sum(exps) or 1.0
        return exps[1] / total


def _resolve_model_path(filename: str) -> Path:
    """Ưu tiên model người dùng mới train trong User Data Dir, fallback về model đóng gói sẵn."""
    user_model = get_user_file("models", filename)
    if user_model.exists():
        return user_model
    return get_resource_path("assets", "models", filename)


_CACHED_NEAT: PureNeatNetwork | None = None
_CACHED_SUPERVISED: tuple[PureMLPClassifier | None, PureMLPClassifier | None] | None = None


def clear_ai_model_cache() -> None:
    global _CACHED_NEAT, _CACHED_SUPERVISED
    _CACHED_NEAT = None
    _CACHED_SUPERVISED = None


def load_neat_json_network() -> PureNeatNetwork | None:
    global _CACHED_NEAT
    if _CACHED_NEAT is None:
        _CACHED_NEAT = PureNeatNetwork.from_json_file(_resolve_model_path("neat_best.json"))
    return _CACHED_NEAT


def load_supervised_json_models() -> tuple[PureMLPClassifier | None, PureMLPClassifier | None]:
    global _CACHED_SUPERVISED
    if _CACHED_SUPERVISED is None:
        path = _resolve_model_path("supervised_mlp.json")
        jump_m = duck_m = None
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if "jump" in data:
                    jump_m = PureMLPClassifier(data["jump"])
                if "duck" in data:
                    duck_m = PureMLPClassifier(data["duck"])
            except (OSError, json.JSONDecodeError, KeyError, TypeError):
                jump_m = duck_m = None
        _CACHED_SUPERVISED = (jump_m, duck_m)
    return _CACHED_SUPERVISED


class AIOpponent:
    """
    Đối thủ AI thống nhất cho chế độ PVE (hỗ trợ 'neat', 'supervised', 'hybrid').
    Không dùng pickle / scikit-learn; áp dụng độ khó AI thực tế (easy/medium/hard).
    """

    def __init__(self, ai_type: str = "hybrid", difficulty: str = "medium") -> None:
        self.ai_type = ai_type if ai_type in ("neat", "supervised", "hybrid") else "hybrid"
        self.difficulty = difficulty if difficulty in ("easy", "medium", "hard") else "medium"
        self.neat_net = load_neat_json_network()
        self.jump_mlp, self.duck_mlp = load_supervised_json_models()
        self._rng = random.Random()
        self._decision_cooldown = 0.0
        self._last_action: tuple[int, int] = (0, 0)

        # Thông số độ khó thực tế:
        # easy: phản xạ chậm hơn và đôi khi sai sót nhẹ để người mới chơi thắng được
        # medium: cân bằng tốt
        # hard: phản xạ tức thì & quyết đoán
        if self.difficulty == "easy":
            self._reaction_interval = 0.085
            self._mistake_prob = 0.08
            self._threshold = 0.56
        elif self.difficulty == "hard":
            self._reaction_interval = 0.0
            self._mistake_prob = 0.0
            self._threshold = 0.48
        else:
            self._reaction_interval = 0.035
            self._mistake_prob = 0.025
            self._threshold = 0.52

    def _raw_scores(self, inputs: Sequence[float]) -> tuple[float, float]:
        neat_j = neat_d = 0.0
        has_neat = self.neat_net is not None
        if has_neat:
            out = self.neat_net.activate(inputs)
            # NEAT tanh outputs in [-1, 1] -> map to [0, 1] for blending
            neat_j = (out[0] + 1.0) * 0.5 if len(out) > 0 else 0.0
            neat_d = (out[1] + 1.0) * 0.5 if len(out) > 1 else 0.0

        sup_j = sup_d = 0.0
        has_sup = self.jump_mlp is not None and self.duck_mlp is not None
        if has_sup:
            sup_j = self.jump_mlp.predict_proba_positive(inputs)
            sup_d = self.duck_mlp.predict_proba_positive(inputs)

        if self.ai_type == "neat" and has_neat:
            # neat original threshold > 0.5 corresponds to raw_tanh > 0.5 -> (0.5+1)/2 = 0.75,
            # use direct neat tanh activation for exact fidelity:
            out = self.neat_net.activate(inputs)
            return (1.0 if out[0] > 0.5 else 0.0), (1.0 if (len(out) > 1 and out[1] > 0.5) else 0.0)

        if self.ai_type == "supervised" and has_sup:
            return sup_j, sup_d

        if self.ai_type == "hybrid":
            if has_neat and has_sup:
                return 0.35 * neat_j + 0.65 * sup_j, 0.35 * neat_d + 0.65 * sup_d
            if has_sup:
                return sup_j, sup_d
            if has_neat:
                return neat_j, neat_d

        # Fallback heuristic nếu không có file model nào
        dist1, type1, _, speed_norm, _, is_jumping, _, _ = inputs
        is_bird = type1 >= 0.3 and type1 != 0.5
        jump_trigger = 0.30 + 0.16 * speed_norm
        if is_bird:
            return (0.0, 1.0) if (dist1 < 0.45 and is_jumping < 0.5) else (0.0, 0.0)
        return (1.0, 0.0) if (dist1 < jump_trigger and is_jumping < 0.5) else (0.0, 0.0)

    def predict(self, dino, obstacles, game_speed: float, ground_y: float | None = None, dt: float = 1 / 60) -> tuple[int, int]:
        """Trả về (jump, duck) dạng (0|1, 0|1) có tính đến độ khó AI."""
        self._decision_cooldown -= dt
        if self._decision_cooldown > 0.0:
            return self._last_action
        self._decision_cooldown = self._reaction_interval

        inputs = extract_ai_features(dino, obstacles, game_speed, ground_y=ground_y)
        j_score, d_score = self._raw_scores(inputs)

        # Hỗ trợ thông minh tối thiểu cho chế độ Hybrid (tránh nhảy đâm vào chim bay cao)
        dist1, type1 = inputs[0], inputs[1]
        is_bird = 0.3 <= type1 <= 1.0 and type1 != 0.5
        if self.ai_type == "hybrid" and is_bird and dist1 < 0.45:
            j_score = 0.0
            if inputs[5] < 0.5 and dist1 < 0.36:
                d_score = max(d_score, 0.85)

        jump = 1 if j_score >= self._threshold else 0
        duck = 1 if d_score >= self._threshold else 0

        # Ở độ khó Easy/Medium, thỉnh thoảng phản ứng hơi chậm khi cần nhảy
        if (jump or duck) and self._mistake_prob > 0.0 and self._rng.random() < self._mistake_prob:
            jump, duck = 0, 0

        if jump and duck:
            duck = 0

        self._last_action = (jump, duck)
        return self._last_action
