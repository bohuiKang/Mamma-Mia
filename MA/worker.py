import redis
import json
import time
import requests
import numpy as np
import cv2  # 이미지 처리를 위해 추가
from siglip import SigLIPFilter
from reid import ReIDExtractor
from config import settings # 설정 불러오기

SIGLIP_THRESHOLD = 0.3 

# Redis 연결
# - rd: 스트림/문자열 조회용 (decode_responses=True => msg_data가 str dict)
# - rd_bin: 바이너리(HGETALL) 조회/저장용 (decode_responses=False => bytes dict)
rd = redis.Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT,
    db=settings.REDIS_DB, decode_responses=True
)
rd_bin = redis.Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT,
    db=settings.REDIS_DB, decode_responses=False
)

def crop_image_from_bytes(image_bytes: bytes, bbox_bytes: bytes):
    """
    ✅ 확정 전제 반영
    - bbox_bytes: JSON 형태의 [x1, y1, x2, y2] (bytes)
    - 좌표계: 원본 JPEG 기준 픽셀 좌표
    - bbox는 1개만 옴

    반환: cropped image (np.ndarray, BGR) 또는 None
    """
    try:
        # 1) 이미지 디코딩 (JPEG bytes -> BGR ndarray)
        nparr = np.frombuffer(image_bytes, np.uint8)
        full_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if full_image is None:
            print("   ❌ [Crop] image decode failed")
            return None

        # 2) bbox 파싱: b"[x1,y1,x2,y2]" -> list[int]
        #    bbox_bytes가 bytes이므로 json.loads는 str로 디코딩 필요
        bbox_str = bbox_bytes.decode('utf-8')
        bbox = json.loads(bbox_str)

        if (
            not isinstance(bbox, list)
            or len(bbox) != 4
        ):
            print(f"   ❌ [Crop] invalid bbox format: {bbox!r}")
            return None
        
        x1, y1, x2, y2 = bbox
        # 안전하게 int 변환
        x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)

        # 3) 좌표 유효성 검사 & 클리핑
        h, w = full_image.shape[:2]
        x1 = max(0, min(w, x1))
        x2 = max(0, min(w, x2))
        y1 = max(0, min(h, y1))
        y2 = max(0, min(h, y2))

        if x1 >= x2 or y1 >= y2:
            print(f"   ❌ [Crop] invalid clipped bbox: {(x1,y1,x2,y2)}")
            return None
        
        # 4) Crop
        cropped_img = full_image[y1:y2, x1:x2]
        if cropped_img.size == 0:
            print("   ❌ [Crop] empty crop")
            return None

        return cropped_img

    except Exception as e:
        print(f"   ❌ [Crop Error] {e}")
        return None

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
        response = requests.post(settings.BACKEND_URL, data=payload, files=files, timeout=5)
        if response.status_code == 200:
            print(f"   📡 [Backend] 전송 성공: {event_uid}")
        else:
            print(f"   ⚠️ [Backend] 전송 실패 (Code: {response.status_code}): {response.text}")
    except Exception as e:
        print(f"   ⚠️ [Backend] 연결 에러: {e}")

def start_worker():
    # 1) 모델 초기화 (프로세스 시작 시 1회)
    siglip = SigLIPFilter(settings.SIGLIP_MODEL_PATH, device_id=0)
    reid = ReIDExtractor(settings.REID_WEIGHTS_PATH)
    
    STREAM_REALTIME = "stream:task:realtime"
    STREAM_PAST = "stream:task:past"

    # Stream ID 초기화: "$"는 "지금부터 들어오는 신규 메시지만"
    last_ids = {"stream:task:realtime": "$", "stream:task:past": "$"}

    print("🚀 AI Worker Started (Stream Mode with JSON BBox Cropping)...")

    while True:
        try:
            # 2) Redis Stream 읽기 (우선순위: realtime -> past)
            # - realtime은 짧게 block해서 빠르게 반응
            # - realtime이 비어있으면 past를 더 길게 기다림
            streams = rd.xread({STREAM_REALTIME: last_ids[STREAM_REALTIME]}, count=1, block=100)

            if not streams:
                streams = rd.xread({STREAM_PAST: last_ids[STREAM_PAST]}, count=1, block=1000)

            if not streams:
                continue

            for stream_name, messages in streams:
                # 이번에 읽은 마지막 메시지 id로 갱신
                last_ids[stream_name] = messages[-1][0]

                for msg_id, msg_data in messages:
                    # - realtime stream이면 1
                    # - past stream이면 2       
                    priority_code = 1 if stream_name == STREAM_REALTIME else 2
                    event_uid = msg_data.get("event_uid")
                    redis_img_key = msg_data.get("redis_image_path")

                    if not event_uid or not redis_img_key:
                        print("   ⚠️ missing event_uid or redis_image_path in stream msg")
                        continue
                        
                    print(f"\n✅ Task Received: {event_uid} (stream={stream_name})")

                    # 3) 바이너리 Hash 조회
                    binary_data = rd_bin.hgetall(redis_img_key)
                    if not binary_data:
                        print("   ⚠️ Binary data missing.")
                        continue
                    
                    img_binary = binary_data.get(b'image_data')
                    bbox_bytes = binary_data.get(b'bbox') # 엣지에서 저장한 BBox 정보
                    clip_binary = binary_data.get(b'clip_data')

                    if not img_binary or not bbox_bytes:
                         print("   ⚠️ Image or BBox missing.")
                         continue

                    # 메타데이터 디코딩 (필요한 것만)
                    metadata = {
                        "cctv_id": binary_data.get(b"cctv_id", b"").decode("utf-8"),
                        "search_id": binary_data.get(b"search_id", b"").decode("utf-8"),
                        "clip_start_time": binary_data.get(b"clip_start_time", b"").decode("utf-8"),
                        "clip_end_time": binary_data.get(b"clip_end_time", b"").decode("utf-8"),
                        "duration_sec": binary_data.get(b"duration_sec", b"").decode("utf-8"),
                        "priority": priority_code,  # ✅ 여기서 확정
                    }

                    # 4) search_id로 english_query 조회
                    search_id = metadata["search_id"]
                    if not search_id:
                        print("   ⚠️ search_id missing in metadata")
                        continue

                    english_query = rd.hget(f"search:{search_id}", "english_query")

                    if not english_query:
                        print(f"   ⚠️ Query not found for search_id: {search_id}")
                        continue

                    # 5) Crop: full image + bbox -> cropped ndarray(BGR)
                    cropped_img = crop_image_from_bytes(img_binary, bbox_bytes)
                    
                    if cropped_img is None:
                        print("   ❌ Cropping failed.")
                        continue

                    # 6) SigLIP 분석 (crop 이미지 사용)
                    score = siglip.predict(cropped_img, english_query)
                    if score < SIGLIP_THRESHOLD:
                        print(f"   ❌ 점수 미달 ({score:.4f}). Skip.")
                        continue

                    # 7) ReID 벡터 추출 (crop 이미지 사용)
                    print(f"   ✅ 매칭 성공 ({score:.4f}). 벡터 추출...")
                    vector_bytes = reid.extract_vector(cropped_img)
                    if vector_bytes:
                        # 바이너리 hash에 feature_vector 저장
                        rd_bin.hset(redis_img_key, "feature_vector", vector_bytes)
                        rd.expire(redis_img_key, 7 * 24 * 60 * 60)

                    reid_result = []  # TODO: 실제 DB 비교/매칭 결과 채우기

                    # 8) 백엔드 전송 (원본 full image 전송 유지)
                    send_to_backend(metadata, event_uid, score, img_binary, clip_binary, reid_result)

        except Exception as e:
            print(f"⚠️ Worker Error: {e}")
            time.sleep(1)

if __name__ == "__main__":
    start_worker()