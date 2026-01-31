"""
Compatibility shim for legacy imports:
    from story6_1_federated_io.src.fed_io import ...
New implementation lives in: hw_ai.federated
"""

from hw_ai.federated.video_realtime import RealtimeVideoInferConfig, infer_video_realtime  # noqa
from hw_ai.federated.video_offline import OfflineVideoInferConfig, infer_video_offline  # noqa
from hw_ai.federated.offline_from_jsonl import infer_video_offline_from_jsonl  # noqa
from hw_ai.federated.runtime import InferContext  # noqa

__all__ = [
    "RealtimeVideoInferConfig",
    "infer_video_realtime",
    "OfflineVideoInferConfig",
    "infer_video_offline",
    "infer_video_offline_from_jsonl",
    "InferContext",
]
