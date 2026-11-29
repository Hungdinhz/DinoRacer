"""
Export Models Tool - Chuyển đổi các file model .pkl (NEAT & Scikit-Learn MLP) sang JSON an toàn
để bản game phát hành chạy suy luận AI bằng Python thuần (không cần pickle / scikit-learn / neat-python).
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT_DIR = ROOT / "assets" / "models"


def export_neat_genome(genome_path: Path, config_path: Path, out_path: Path) -> bool:
    import neat
    from neat.graphs import feed_forward_layers

    if not genome_path.exists():
        print(f"[SKIP] NEAT genome not found: {genome_path}")
        return False

    with open(genome_path, "rb") as f:
        genome = pickle.load(f)

    config = neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        str(config_path),
    )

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

    # Verify numerical equivalence against neat.nn.FeedForwardNetwork
    from src.ai_inference import PureNeatNetwork
    pure_net = PureNeatNetwork(spec)
    max_diff = 0.0
    import random
    rng = random.Random(42)
    for _ in range(100):
        vec = [rng.random() for _ in range(len(ref_net.input_nodes))]
        r1 = ref_net.activate(vec)
        r2 = pure_net.activate(vec)
        for a, b in zip(r1, r2):
            max_diff = max(max_diff, abs(a - b))
    print(f"[OK] Exported NEAT -> {out_path} (max_diff vs neat-python = {max_diff:.2e})")
    return True


class _StubObject:
    """Stub nhận state của sklearn StandardScaler / MLPClassifier mà không cần cài scikit-learn."""
    def __init__(self, *args, **kwargs):
        pass

    def __setstate__(self, state):
        if isinstance(state, dict):
            self.__dict__.update(state)


class _SklearnStubUnpickler(pickle.Unpickler):
    def find_class(self, module: str, name: str) -> Any:
        if module.startswith("sklearn"):
            return _StubObject
        return super().find_class(module, name)


def _extract_mlp_bundle(pkl_path: Path) -> dict[str, Any]:
    with open(pkl_path, "rb") as f:
        data = _SklearnStubUnpickler(f).load()
    model = data["model"]
    scaler = data["scaler"]

    n_features = int(getattr(scaler, "n_features_in_", len(scaler.mean_)))
    # Legacy 6-feature mapping vs full 8-feature mapping
    if n_features == 6:
        feature_indices = [0, 1, 3, 4, 5, 6]
    else:
        feature_indices = list(range(n_features))

    return {
        "n_features": n_features,
        "feature_indices": feature_indices,
        "scaler_mean": [float(v) for v in scaler.mean_.tolist()],
        "scaler_scale": [float(v) for v in scaler.scale_.tolist()],
        "coefs": [[[float(v) for v in row] for row in mat.tolist()] for mat in model.coefs_],
        "intercepts": [[float(v) for v in vec.tolist()] for vec in model.intercepts_],
        "activation": str(getattr(model, "activation", "relu")),
        "out_activation": str(getattr(model, "out_activation_", "logistic")),
    }


def export_supervised_models(jump_pkl: Path, duck_pkl: Path, out_path: Path) -> bool:
    if not jump_pkl.exists() or not duck_pkl.exists():
        print(f"[SKIP] Supervised pkls not found: {jump_pkl}, {duck_pkl}")
        return False

    bundle = {
        "format": "dinoracer_mlp_v1",
        "jump": _extract_mlp_bundle(jump_pkl),
        "duck": _extract_mlp_bundle(duck_pkl),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(bundle, f)

    from src.ai_inference import PureMLPClassifier
    jm = PureMLPClassifier(bundle["jump"])
    dm = PureMLPClassifier(bundle["duck"])
    sample_in = [0.2, 0.0, 0.8, 0.2, 0.0, 0.0, 0.0, 0.5]
    jp = jm.predict_proba_positive(sample_in)
    dp = dm.predict_proba_positive(sample_in)
    print(f"[OK] Exported Supervised MLP -> {out_path} (size={out_path.stat().st_size} bytes, sample jump={jp:.3f}, duck={dp:.3f})")
    return True


def main() -> None:
    neat_src = ROOT / "models" / "best_model.pkl"
    if not neat_src.exists():
        neat_src = ROOT / "best_genome.pkl"
    export_neat_genome(
        neat_src,
        ROOT / "config" / "neat-config.txt",
        OUT_DIR / "neat_best.json",
    )
    export_supervised_models(
        ROOT / "jump_model.pkl",
        ROOT / "duck_model.pkl",
        OUT_DIR / "supervised_mlp.json",
    )


if __name__ == "__main__":
    main()
