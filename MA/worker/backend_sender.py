import json
import requests
from ..config import settings  # 설정 불러오기
from .redis_policy import record_backend_attempt

def send_to_backend(*, metadata: dict, event_uid: str, siglip_score: float, img_binary: bytes, clip_binary: bytes | None, ingest_ts_ms: int | None) -> bool:
    """
    운영용 전송 함수 (4단계 ACK 정책 포함)

    반환:
      - True  : ACK 해도 됨
      - False : ACK 금지(pending 유지) -> 재시도
    """
    # 메타데이터 구성
    payload = {
        "event_uid": event_uid,
        "cctv_id": metadata.get("cctv_id"),
        "search_id": metadata.get("search_id"),
        "clip_start_time": metadata.get("clip_start_time"),
        "clip_end_time": metadata.get("clip_end_time"),
        "duration_sec": metadata.get("duration_sec"),
        "priority": metadata.get("priority"),
        "siglip_score": siglip_score,  # ✅ score -> siglip_score
    }
    if ingest_ts_ms is not None:
        payload["ingest_ts_ms"] = ingest_ts_ms

    # 파일 전송
    files = {"web_image_path": ("image.jpg", img_binary, "image/jpeg")}
    if clip_binary:
        files["web_clip_path"] = ("clip.mp4", clip_binary, "video/mp4")

    event_key = f"event:{event_uid}"
    retry_via_pending = bool(getattr(settings, "BACKEND_RETRY_VIA_PENDING", True))

    try:
        resp = requests.post(
            getattr(settings, "BACKEND_URL"),
            data={"payload": json.dumps(payload)},
            files=files,
            timeout=float(getattr(settings, "BACKEND_TIMEOUT_SEC", 5)),
        )
        if 200 <= resp.status_code < 300:
            print(f"   ✅ Backend response: {resp.status_code}")
            record_backend_attempt(event_key, ok=True)
            return True

        msg = f"HTTP {resp.status_code}"
        print(f"   ⚠️ Backend non-2xx: {msg}")
        record_backend_attempt(event_key, ok=False, err=msg)
        return (not retry_via_pending)

    except Exception as e:
        print(f"   ⚠️ Backend send failed: {e}")
        record_backend_attempt(event_key, ok=False, err=str(e))
        return (not retry_via_pending)
