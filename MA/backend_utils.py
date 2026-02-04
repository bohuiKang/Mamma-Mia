import requests
import os

# 이 URL은 임시이며, 실제 백엔드 엔드포인트로 교체해야 합니다.
# os.getenv를 사용하여 환경 변수에서 URL을 읽어오는 것이 좋습니다.
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
TARGET_ENDPOINT = "/api/v1/ai/complete" # TODO: 최종 엔드포인트 확인 필요

def send_completion_signal(search_id: str, cctv_id: str):
    """
    특정 CCTV의 탐색이 완료되었음을 백엔드에 알리는 함수.
    Fire-and-forget 방식으로 호출되며, 실패 시 간단한 로그만 남깁니다.
    """
    try:
        payload = {
            "search_id": search_id,
            "cctv_id": cctv_id,
        }
        target_url = f"{BACKEND_URL}{TARGET_ENDPOINT}"
        
        print(f"  -> Sending completion signal for {cctv_id} in search {search_id} to {target_url}")
        
        resp = requests.post(target_url, json=payload, timeout=5)
        
        if 200 <= resp.status_code < 300:
            print(f"     ✅ Completion signal sent successfully.")
        else:
            print(f"     ⚠️ Completion signal failed with status {resp.status_code}: {resp.text}")
            
    except requests.RequestException as e:
        print(f"     ❌ Error sending completion signal: {e}")

