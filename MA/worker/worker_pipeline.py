import time

from config import settings
from .redis_client import rd as _rd, rd_bin as _rd_bin
from .image_utils import crop_image_from_bytes
from .backend_sender import send_to_backend
from .redis_policy import save_feature_vector


def process_one_message(
        siglip, 
        reid, 
        stream_name: str, 
        stream_realtime: str, 
        msg_id: str, 
        msg_data: dict,
        *,
        rd=_rd,
        rd_bin=_rd_bin,
):
    """
    원본 worker.py의 메시지 1건 처리 로직을 함수로 분리한 것.
    (주석은 원본 위치의 의미를 유지하면서 함께 이동)

    반환:
      - True: 정상 처리(또는 skip) 완료
      - False: 처리 중 예외 등으로 루프에서 재시도 성격이 필요한 경우

    테스트 용이성을 위해 rd/rd_bin을 선택적으로 주입 가능하게 변경
    - 기본값은 전역 클라이언트를 사용합니다(기존 동작 유지).
    """
    try:
        # - realtime stream이면 1
        # - past stream이면 2
        priority_code = 1 if stream_name == stream_realtime else 2
        event_uid = msg_data.get("event_uid")
        redis_img_key = msg_data.get("redis_image_path")

        if not event_uid or not redis_img_key:
            print("   ⚠️ missing event_uid or redis_image_path in stream msg")
            return True

        print(f"\n✅ Task Received: {event_uid} (stream={stream_name})")

        # 3) 바이너리 Hash 조회
        binary_data = rd_bin.hgetall(redis_img_key)
        if not binary_data:
            print("   ⚠️ Binary data missing.")
            return True

        img_binary = binary_data.get(b'image_data')
        bbox_bytes = binary_data.get(b'bbox')  # 엣지에서 저장한 BBox 정보
        clip_binary = binary_data.get(b'clip_data')

        if not img_binary or not bbox_bytes:
            print("   ⚠️ Image or BBox missing.")
            return True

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
            return True

        english_query = rd.hget(f"search:{search_id}", "english_query")
        if not english_query:
            print(f"   ⚠️ Query not found for search_id: {search_id}")
            return True

        # 5) Crop: full image + bbox -> cropped ndarray(BGR)
        cropped_img = crop_image_from_bytes(img_binary, bbox_bytes)
        if cropped_img is None:
            print("   ❌ Cropping failed.")
            return True

        # 6) SigLIP 분석 (crop 이미지 사용)
        score = siglip.predict(cropped_img, english_query)
        if score < float(settings.SIGLIP_THRESHOLD):
            print(f"   ❌ 점수 미달 ({score:.4f}). Skip.")
            return True

        # 7) ReID 벡터 추출 (crop 이미지 사용)
        print(f"   ✅ 매칭 성공 ({score:.4f}). 벡터 추출...")
        vector_bytes = reid.extract_vector(cropped_img)
        if vector_bytes:
            # 바이너리 hash에 feature_vector 저장
            save_feature_vector(redis_img_key, vector_bytes, ttl_sec=7 * 24 * 60 * 60)

        reid_result = []  # TODO: 실제 DB 비교/매칭 결과 채우기

        # 8) 백엔드 전송 (원본 full image 전송 유지)
        send_to_backend(metadata, event_uid, score, img_binary, clip_binary, reid_result)
        return True

    except Exception as e:
        print(f"⚠️ Process Error: {e}")
        time.sleep(0.2)
        return False
