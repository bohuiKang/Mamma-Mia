import numpy as np
import cv2  # 이미지 처리를 위해 추가

def crop_image_from_bytes(image_bytes: bytes, bbox_list):
    """JPEG bytes + bbox[x1,y1,x2,y2] -> cropped(np.ndarray BGR)

    - bbox_list: list[4] (x1,y1,x2,y2), 값은 float/str도 허용
    - 반환: cropped(BGR ndarray) or None
    """
    try:
        nparr = np.frombuffer(image_bytes, np.uint8)
        full_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if full_image is None:
            print("   ❌ [Crop] image decode failed")
            return None

        if not isinstance(bbox_list, list) or len(bbox_list) != 4:
            print(f"   ❌ [Crop] invalid bbox format: {bbox_list!r}")
            return None

        # 2) bbox 파싱: b"[x1,y1,x2,y2]" -> list[int]
        x1, y1, x2, y2 = bbox_list
        x1, y1, x2, y2 = int(float(x1)), int(float(y1)), int(float(x2)), int(float(y2))

        # 3) 좌표 유효성 검사 & 클리핑
        h, w = full_image.shape[:2]
        x1 = max(0, min(w, x1))
        x2 = max(0, min(w, x2))
        y1 = max(0, min(h, y1))
        y2 = max(0, min(h, y2))
        if x1 >= x2 or y1 >= y2:
            print(f"   ❌ [Crop] invalid clipped bbox: {(x1, y1, x2, y2)}")
            return None

        # 4) Crop
        cropped = full_image[y1:y2, x1:x2]
        if cropped.size == 0:
            print("   ❌ [Crop] empty crop")
            return None
        return cropped
    
    except Exception as e:
        print(f"   ❌ [Crop Error] {e}")
        return None
