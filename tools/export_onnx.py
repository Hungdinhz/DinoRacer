"""
Export Trained Stable-Baselines3 PPO Policy Actor to ONNX (`assets/models/bot_{easy,normal,hard}.onnx`)
and verify numerical agreement against `onnxruntime`.

Usage:
    python tools/export_onnx.py --checkpoint models_ppo/stage2_final.zip --out assets/models/bot_hard.onnx
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ai.observation import OBS_DIM


def main() -> None:
    parser = argparse.ArgumentParser(description="Export SB3 PPO policy actor to ONNX")
    parser.add_argument("--checkpoint", required=True, help="Path to SB3 .zip checkpoint")
    parser.add_argument("--out", default="assets/models/bot_hard.onnx", help="Output .onnx path")
    parser.add_argument("--opset", type=int, default=17)
    args = parser.parse_args()

    try:
        import numpy as np
        import onnxruntime as ort
        import torch
        import torch.nn as nn
        from stable_baselines3 import PPO
    except ImportError as exc:
        print(f"Missing export dependencies ({exc}). Install with: pip install -r requirements-ai.txt")
        sys.exit(1)

    model = PPO.load(args.checkpoint, device="cpu")
    policy = model.policy
    policy.eval()

    class _ActorLogitsWrapper(nn.Module):
        def __init__(self, sb3_policy):
            super().__init__()
            self.features_extractor = sb3_policy.features_extractor
            self.mlp_extractor = sb3_policy.mlp_extractor
            self.action_net = sb3_policy.action_net

        def forward(self, obs: torch.Tensor) -> torch.Tensor:
            feats = self.features_extractor(obs)
            latent_pi = self.mlp_extractor.forward_actor(feats)
            return self.action_net(latent_pi)

    wrapper = _ActorLogitsWrapper(policy)
    wrapper.eval()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    dummy = torch.zeros((1, OBS_DIM), dtype=torch.float32)

    torch.onnx.export(
        wrapper,
        dummy,
        str(out_path),
        opset_version=args.opset,
        input_names=["obs"],
        output_names=["action_logits"],
        dynamic_axes={"obs": {0: "batch"}, "action_logits": {0: "batch"}},
    )

    # Verify numerical agreement with onnxruntime
    with torch.no_grad():
        sample = torch.randn((4, OBS_DIM), dtype=torch.float32).clamp(-1.0, 1.0)
        torch_out = wrapper(sample).numpy()
    sess = ort.InferenceSession(str(out_path), providers=["CPUExecutionProvider"])
    ort_out = sess.run(None, {"obs": sample.numpy()})[0]
    max_diff = float(np.max(np.abs(torch_out - ort_out)))
    print(f"Exported ONNX: {out_path} | max_abs_diff={max_diff:.6f}")
    assert max_diff < 1e-4, f"ONNX output mismatch too large: {max_diff}"


if __name__ == "__main__":
    main()
