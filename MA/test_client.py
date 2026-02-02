import requests
import json
import os

# 1. 테스트용 더미 파일 생성 (없으면 에러나므로)
if not os.path.exists("test_img.jpg"):
    with open("test_img.jpg", "wb") as f: f.write(b"dummy_image_data")
if not os.path.exists("test_vid.mp4"):
    with open("test_vid.mp4", "wb") as f: f.write(b"dummy_video_data")

url = "http://127.0.0.1:8000/upload-event"

# 2. 보낼 파일 준비
files = {
    'image': ('test_img.jpg', open('test_img.jpg', 'rb'), 'image/jpeg'),
    'video': ('test_vid.mp4', open('test_vid.mp4', 'rb'), 'video/mp4')
}

# 3. 메타데이터 준비 (JSON 문자열 변환 필수)
metadata = {
    "cctv_id": "CCTV_TEST_01",
    "event_id": "EVT_001",
    "timestamp": "2024-02-01 12:00:00",
    "is_realtime": True,  # True면 worker가 우선 처리함
    "description": "Test input"
}

data = {
    "metadata": json.dumps(metadata)
}

print("📡 Sending data to server...")
response = requests.post(url, files=files, data=data)

print(f"Status Code: {response.status_code}")
print(f"Response: {response.json()}")