import json
import requests
from config import settings  # 설정 불러오기

def send_to_backend(metadata, event_uid, score, img_binary, clip_binary=None, reid_result=None):
    """
    ✅ 요구사항: 백엔드 전송은 원본 full image(img_binary)를 보냄
    """
    # 메타데이터 구성
    payload = {
        "event_uid": event_uid,
        "cctv_id": metadata.get("cctv_id"),
        "search_id": metadata.get("search_id"),
        "priority": metadata.get("priority", 1),
        "clip_start_time": metadata.get("clip_start_time"),
        "clip_end_time": metadata.get("clip_end_time"),
        "duration_sec": metadata.get("duration_sec"),
        "siglip_score": str(score),
        "reid_result": json.dumps(reid_result) if reid_result else "[]"
    }

    # 파일 전송
    files = {
        "web_image_path": (f"{event_uid}.jpg", img_binary, "image/jpeg")
    }
    if clip_binary:
        files["web_clip_path"] = (f"{event_uid}.mp4", clip_binary, "video/mp4")

    try:
        response = requests.post(
            settings.BACKEND_URL, 
            data=payload, 
            files=files, 
            timeout=float(settings.BACKEND_TIMEOUT_SEC),
        )
        if response.status_code == 200:
            print(f"   📡 [Backend] 전송 성공: {event_uid}")
        else:
            print(f"   ⚠️ [Backend] 전송 실패 (Code: {response.status_code}): {response.text}")
    except Exception as e:
        print(f"   ⚠️ [Backend] 연결 에러: {e}")
