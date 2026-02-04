import json
import requests
from ..config import settings  # 설정 불러오기


def send_to_backend(
    *, 
    metadata: dict, 
    event_uid: str, 
    siglip_score: float, 
    img_binary: bytes, 
    clip_binary: bytes | None,
    feature_vector: bytes | None,
    ingest_ts_ms: int | None
) -> bool:
    """
    [NEW] 분석 결과를 백엔드 서버로 전송하는 함수.
    ReID 특징 벡터를 multipart/form-data에 추가하여 전송합니다.

    반환:
      - True: 전송 성공 (ACK)
      - False: 전송 실패 (재시도)
    """
    # 메타데이터 구성
    payload = {
        "event_uid": event_uid,
        "cctv_id": metadata.get("cctv_id"),
        "search_id": metadata.get("search_id"),
        "priority": metadata.get("priority"),
        "siglip_score": siglip_score,
    }
    # Optional metadata
    if ingest_ts_ms is not None:
        payload["ingest_ts_ms"] = ingest_ts_ms
    for key in ["clip_start_time", "clip_end_time", "duration_sec"]:
        if key in metadata:
            payload[key] = metadata[key]

    # 파일 및 벡터 데이터 구성
    files = {"web_image_path": ("image.jpg", img_binary, "image/jpeg")}
    if clip_binary:
        files["web_clip_path"] = ("clip.mp4", clip_binary, "video/mp4")
    if feature_vector:
        files["feature_vector"] = ("feature_vector.bin", feature_vector, "application/octet-stream")

    try:
        resp = requests.post(
            getattr(settings, "BACKEND_URL", "http://localhost:8000/api/v1/events"), # 예시 URL
            data={"payload": json.dumps(payload)},
            files=files,
            timeout=float(getattr(settings, "BACKEND_TIMEOUT_SEC", 10)),
        )
        
        if 200 <= resp.status_code < 300:
            print(f"   ✅ Backend send success: {resp.status_code}")
            return True
        else:
            print(f"   ⚠️ Backend send non-2xx: HTTP {resp.status_code}, {resp.text}")
            return False

    except requests.RequestException as e:
        print(f"   ⚠️ Backend send failed: {e}")
        return False

