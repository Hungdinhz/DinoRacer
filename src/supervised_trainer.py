"""
Supervised Trainer - Huấn luyện mạng nơ-ron có giám sát cho PC AI Lab.
Xử lý chuẩn 8 đặc trưng đồng nhất, dùng đúng scaler riêng cho jump và duck,
hỗ trợ sklearn (nếu có) hoặc fallback MLP viết bằng NumPy thuần, và xuất trực tiếp ra JSON an toàn.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.ai_inference import clear_ai_model_cache, load_supervised_json_models
from src.data_collector import get_collector
from src.paths import get_user_file


def _normalize_feature_vector(vec: list[float]) -> list[float] | None:
    """Chuẩn hóa cả mẫu 6 đặc trưng cũ lẫn 8 đặc trưng mới về đúng 8 đặc trưng."""
    if not isinstance(vec, (list, tuple)):
        return None
    if len(vec) == 8:
        return [float(x) for x in vec]
    if len(vec) == 6:
        # [dist1, type1, speed, height, is_jumping, is_ducking] -> chèn dist2=1.0, bias=0.5
        return [float(vec[0]), float(vec[1]), 1.0, float(vec[2]), float(vec[3]), float(vec[4]), float(vec[5]), 0.5]
    return None


def load_training_data():
    """Đọc dữ liệu training từ local JSONL và chuẩn hóa hình dạng đồng nhất (N, 8)."""
    import numpy as np

    samples = get_collector().load_data()
    X, y_jump, y_duck = [], [], []
    for sample in samples:
        vec = _normalize_feature_vector(sample.get("inputs", []))
        out = sample.get("outputs", {})
        if vec is None or not isinstance(out, dict):
            continue
        X.append(vec)
        y_jump.append(1 if out.get("jump", 0) else 0)
        y_duck.append(1 if out.get("duck", 0) else 0)

    if not X:
        return None, None, None
    return np.asarray(X, dtype=np.float64), np.asarray(y_jump, dtype=np.int32), np.asarray(y_duck, dtype=np.int32)


def _train_binary_mlp_numpy(X, y, hidden=(32, 16), epochs: int = 120, lr: float = 0.015) -> dict[str, Any]:
    """Fallback huấn luyện MLP 2 lớp ẩn (ReLU + Sigmoid BCE) bằng NumPy thuần khi không cài scikit-learn."""
    import numpy as np

    rng = np.random.default_rng(42)
    mean = X.mean(axis=0)
    scale = X.std(axis=0)
    scale = np.where(scale < 1e-8, 1.0, scale)
    Xs = (X - mean) / scale

    dims = [Xs.shape[1], *hidden, 1]
    weights = [rng.normal(0.0, np.sqrt(2.0 / dims[i]), size=(dims[i], dims[i + 1])) for i in range(len(dims) - 1)]
    biases = [np.zeros(dims[i + 1], dtype=np.float64) for i in range(len(dims) - 1)]

    y_col = y.reshape(-1, 1).astype(np.float64)
    n = len(Xs)
    batch = min(64, max(8, n // 4))

    for _ in range(epochs):
        perm = rng.permutation(n)
        for start in range(0, n, batch):
            idx = perm[start : start + batch]
            xb = Xs[idx]
            yb = y_col[idx]

            # Forward
            acts = [xb]
            pre_acts = []
            h = xb
            for li in range(len(weights)):
                z = h @ weights[li] + biases[li]
                pre_acts.append(z)
                if li < len(weights) - 1:
                    h = np.maximum(0.0, z)
                else:
                    h = 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))
                acts.append(h)

            # Backward (BCE with sigmoid -> dZ = (p - y) / m)
            dz = (acts[-1] - yb) / len(xb)
            for li in range(len(weights) - 1, -1, -1):
                dw = acts[li].T @ dz + 1e-4 * weights[li]
                db = dz.sum(axis=0)
                if li > 0:
                    dh = dz @ weights[li].T
                    dz = dh * (pre_acts[li - 1] > 0.0)
                weights[li] -= lr * dw
                biases[li] -= lr * db

    return {
        "n_features": int(X.shape[1]),
        "feature_indices": list(range(int(X.shape[1]))),
        "scaler_mean": [float(v) for v in mean.tolist()],
        "scaler_scale": [float(v) for v in scale.tolist()],
        "coefs": [[[float(v) for v in row] for row in w.tolist()] for w in weights],
        "intercepts": [[float(v) for v in b.tolist()] for b in biases],
        "activation": "relu",
        "out_activation": "logistic",
    }


def _train_binary_mlp(X, y) -> dict[str, Any]:
    """Dùng sklearn nếu cài sẵn & đủ 2 lớp; ngược lại dùng bộ NumPy thuần."""
    import numpy as np

    unique_classes = np.unique(y)
    if len(unique_classes) < 2 or len(X) < 30:
        return _train_binary_mlp_numpy(X, y)

    try:
        from sklearn.neural_network import MLPClassifier
        from sklearn.preprocessing import StandardScaler

        scaler = StandardScaler()
        Xs = scaler.fit_transform(X)
        model = MLPClassifier(
            hidden_layer_sizes=(64, 32, 16),
            activation="relu",
            max_iter=300,
            random_state=42,
            early_stopping=len(X) >= 100,
            validation_fraction=0.1,
        )
        model.fit(Xs, y)
        return {
            "n_features": int(X.shape[1]),
            "feature_indices": list(range(int(X.shape[1]))),
            "scaler_mean": [float(v) for v in scaler.mean_.tolist()],
            "scaler_scale": [float(v) for v in scaler.scale_.tolist()],
            "coefs": [[[float(v) for v in row] for row in mat.tolist()] for mat in model.coefs_],
            "intercepts": [[float(v) for v in vec.tolist()] for vec in model.intercepts_],
            "activation": str(model.activation),
            "out_activation": str(model.out_activation_),
        }
    except Exception:
        return _train_binary_mlp_numpy(X, y)


def train_supervised() -> tuple[bool, str]:
    """Huấn luyện mô hình Jump & Duck và xuất trực tiếp sang JSON an toàn trong User Data Dir."""
    X, y_jump, y_duck = load_training_data()
    if X is None or len(X) < 20:
        return False, "Chưa đủ dữ liệu (cần ít nhất 20 mẫu từ chế độ PVE/PVP)."

    jump_spec = _train_binary_mlp(X, y_jump)
    duck_spec = _train_binary_mlp(X, y_duck)

    out_path: Path = get_user_file("models", "supervised_mlp.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"format": "dinoracer_mlp_v1", "jump": jump_spec, "duck": duck_spec}, f)

    clear_ai_model_cache()
    return True, f"Huấn luyện thành công trên {len(X)} mẫu và đã lưu model!"


def get_data_stats() -> dict[str, Any]:
    return get_collector().get_data_stats()


def load_models():
    """Tương thích caller cũ: trả về (jump_mlp, duck_mlp) từ JSON an toàn."""
    return load_supervised_json_models()
