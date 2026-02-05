from __future__ import annotations

# ✅ open_clip 없이도 항상 쓸 수 있는 것만 기본 export
from hw_ai.federated.video_offline import OfflineVideoInferConfig, infer_video_offline  # noqa

__all__ = [
    "OfflineVideoInferConfig",
    "infer_video_offline",
]

# 아래는 환경(의존성) 갖춰졌을 때만 노출
try:
    from hw_ai.federated.offline_from_jsonl import infer_video_offline_from_jsonl  # noqa

    __all__ += [
        "infer_video_offline_from_jsonl",
    ]
except Exception:
    pass

try:
    from hw_ai.federated.video_realtime import RealtimeVideoInferConfig, infer_video_realtime  # noqa
    from hw_ai.federated.runtime import InferContext  # noqa

    __all__ += [
        "RealtimeVideoInferConfig",
        "infer_video_realtime",
        "InferContext",
    ]
except Exception:
    pass
