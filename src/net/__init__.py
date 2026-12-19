"""DinoRacer Online Networking Package (v1 JSON WebSocket + Prediction + 100ms Interpolation)."""
from src.net.prediction import ClientPredictor, EntityInterpolator
from src.net.protocol import (
    CLIENT_MSG_TYPES,
    PROTOCOL_VERSION,
    SERVER_MSG_TYPES,
    decode_msg,
    encode_msg,
    validate_client_input,
)

__all__ = [
    "CLIENT_MSG_TYPES",
    "PROTOCOL_VERSION",
    "SERVER_MSG_TYPES",
    "ClientPredictor",
    "EntityInterpolator",
    "decode_msg",
    "encode_msg",
    "validate_client_input",
]
