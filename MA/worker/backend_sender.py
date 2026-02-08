import json
import logging
import time
import requests
from MA.config import settings  # 설정 불러오기

# --- 로깅 설정 (중앙에서 관리되므로 getLogger만 사용) ---
logger = logging.getLogger(__name__)
# 디버그 레벨 로깅을 원할 경우 아래 주석 해제
# logger.setLevel(logging.DEBUG)


def send_to_backend(
    *, 
    auth_token: str | None,
    metadata: dict, 
    event_uid: str, 
    siglip_score: float, 
    img_binary: bytes, 
    clip_binary: bytes | None,
    feature_vector: list | None,
    ingest_ts_ms: int | None
) -> bool:
    """
    [MODIFIED] 분석 결과를 백엔드 서버로 전송하는 함수.
    - Authorization: Bearer 헤더 사용
    - auth_token 누락 시 전송 실패 처리
    """
    if not auth_token:
        logger.error(f"[Task:{event_uid}] Backend send failed: auth_token is missing.")
        return False

    # 1. JSON 페이로드 구성
    payload = {
        "event_uid": event_uid,
        "cctv_id": metadata.get("cctv_id"),
        "event_id": metadata.get("event_id"),
        "search_id": metadata.get("search_id"), 
        # "search_id": "search-1770271434926",
        "priority": metadata.get("priority"),
        "siglip_score": siglip_score, 
        "feature_vector":feature_vector,
    }
    # Optional metadata
    if metadata.get("edge_score") is not None:
        payload["edge_score"] = metadata.get("edge_score")
    if ingest_ts_ms is not None:
        payload["ingest_ts_ms"] = ingest_ts_ms
    for key in ["clip_start_time", "clip_end_time", "duration_sec"]:
        if key in metadata:
            payload[key] = metadata[key]
    
    # 2. 파일 파트 구성
    files = {"thumbnail_image": ("image.jpg", img_binary, "image/jpeg")}
    if clip_binary:
        files["clip_video"] = ("clip.mp4", clip_binary, "video/mp4")
        
    # 3. 헤더 구성
    headers = {"Authorization": f"Bearer {auth_token}"}

    # 4. 백엔드 요청 (재시도 로직 포함)
    max_retries = 3
    backoff_factor = 1.0
    
    backend_base_url = getattr(settings, "BACKEND_URL", "http://localhost:8000")
    callback_endpoint = getattr(settings, "BACKEND_CALLBACK_ENDPOINT", "/api/v1/search/callback")
    target_url = f"{backend_base_url.rstrip('/')}{callback_endpoint}"

    logger.debug(f"[Task:{event_uid}] Backend send payload: {payload}")
    logger.debug(f"[Task:{event_uid}] Sending to backend '{target_url}'. Payload:\n{json.dumps(payload, indent=2)}")
    logger.debug(f"[Task:{event_uid}] img_binary size: {len(img_binary)} bytes")
    if clip_binary:
        logger.debug(f"[Task:{event_uid}] clip_binary size: {len(clip_binary)} bytes")

    for attempt in range(max_retries):
        try:
            logger.debug(f"[Task:{event_uid}] Starting requests.post attempt {attempt + 1}/{max_retries}...")
            resp = requests.post(
                target_url,
                data={"data": json.dumps(payload)},
                files=files,
                headers=headers,
                timeout=float(getattr(settings, "BACKEND_TIMEOUT_SEC", 10)),
            )
            logger.debug(f"[Task:{event_uid}] requests.post attempt {attempt + 1} finished with status code {resp.status_code}.")
            
            if 200 <= resp.status_code < 300:
                logger.info(f"[Task:{event_uid}] Backend send success (HTTP {resp.status_code})")
                return True
            else:
                logger.warning(f"[Task:{event_uid}] Backend send non-2xx on attempt {attempt + 1}/{max_retries}: HTTP {resp.status_code}, {resp.text}")

        except requests.RequestException as e:
            logger.error(f"[Task:{event_uid}] Backend send failed on attempt {attempt + 1}/{max_retries}: {e}")

        if attempt < max_retries - 1:
            sleep_time = backoff_factor * (2 ** attempt)
            logger.info(f"[Task:{event_uid}] Retrying in {sleep_time:.2f} seconds...")
            time.sleep(sleep_time)
    
    logger.error(f"[Task:{event_uid}] Backend send failed after {max_retries} attempts.")
    return False
