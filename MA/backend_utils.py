import requests
from typing import Optional
from MA.config import settings
import json

def send_completion_signal(search_id: str, cctv_id: str, auth_token: Optional[str] = None):
    """
    [MODIFIED] 특정 CCTV의 탐색이 완료되었음을 백엔드에 알리는 함수.
    auth_token이 없으면 요청을 보내지 않습니다.
    """
    if not auth_token:
        print(f"     ❌ Error sending completion signal: auth_token is missing for search {search_id}, cctv {cctv_id}.")
        return

    try:
        backend_base_url = getattr(settings, "BACKEND_URL", "http://localhost:8000")
        complete_endpoint = getattr(settings, "BACKEND_COMPLETE_ENDPOINT", "/api/v1/search/callback/complete")
        target_url = f"{backend_base_url.rstrip('/')}{complete_endpoint}"

        payload = {
            "search_id": search_id,
            "cctv_id": cctv_id,
        }

        # 전송 직전 로그 출력
        print(f"DEBUG PAYLOAD: {json.dumps(payload)}") 

        headers = {
            "Authorization": f"Bearer {auth_token}",
            "Content-Type": "application/json",        
        }

        print(f"  -> Sending completion signal for {cctv_id} in search {search_id} to {target_url}")

        headers["Content-Type"] = "application/json" # Ensure Content-Type is explicit
        resp = requests.post(target_url, data=json.dumps(payload), timeout=5, headers=headers) # Send raw JSON string in 'data'

        if 200 <= resp.status_code < 300:
            print(f"     ✅ Completion signal sent successfully.")
        else:
            print(f"     ⚠️ Completion signal failed with status {resp.status_code}: {resp.text}")
            
    except requests.RequestException as e:
        print(f"     ❌ Error sending completion signal: {e}")
