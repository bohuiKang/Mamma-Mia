import json
import numpy as np
import cv2  # 이미지 처리를 위해 추가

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
