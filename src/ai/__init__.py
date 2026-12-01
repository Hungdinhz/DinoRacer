"""
DinoRacer AI Package.

Runtime inference (`inference.py`) uses 100% pure Python (zero numpy/sklearn/neat/pickle)
so PyInstaller desktop builds and Pygbag WASM web builds remain lightweight and safe.
Training modules (`data_collector.py`, `supervised_trainer.py`, `neat_trainer.py`) are used
only inside the desktop PC AI Lab.
"""
from __future__ import annotations

from src.ai.inference import (
    AIOpponent,
    PureMLPClassifier,
    PureNeatNetwork,
    clear_ai_model_cache,
    extract_ai_features,
    load_neat_json_network,
    load_supervised_json_models,
)

__all__ = [
    "AIOpponent",
    "PureMLPClassifier",
    "PureNeatNetwork",
    "clear_ai_model_cache",
    "extract_ai_features",
    "load_neat_json_network",
    "load_supervised_json_models",
]
