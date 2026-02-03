import numpy as np
import cv2  # 이미지 처리를 위해 추가

def crop_image_from_bytes(image_bytes: bytes, bbox_list):
    """JPEG bytes + bbox[x1,y1,x2,y2] -> cropped(np.ndarray BGR)

    - bbox_list: list[4] (x1,y1,x2,y2), 값은 float/str도 허용
    - 반환: cropped(BGR ndarray) or None

    ✅ [CHANGED] 운영 로그 강화:
    - 이미지 크기(w,h), 원본 bbox(raw), 클리핑 후 bbox(clipped), 실패 사유를 함께 출력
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

        # ✅ [CHANGED] 원본 bbox(raw) 값 보존 (로그용)
        raw = bbox_list
       
        x1, y1, x2, y2 = bbox_list
        x1, y1, x2, y2 = int(float(x1)), int(float(y1)), int(float(x2)), int(float(y2))

        # 좌표 유효성 검사 & 클리핑
        h, w = full_image.shape[:2]
        x1 = max(0, min(w, x1))
        x2 = max(0, min(w, x2))
        y1 = max(0, min(h, y1))
        y2 = max(0, min(h, y2))
        if x1 >= x2 or y1 >= y2:
            # ✅ [CHANGED] 원본/클리핑/크기 로그를 남김
            print(f"   ❌ [Crop] invalid bbox after clip | img(w,h)=({w},{h}) raw={raw} clipped={(cx1,cy1,cx2,cy2)}")
            return None

        # Crop
        cropped = full_image[y1:y2, x1:x2]
        if cropped.size == 0:
            # ✅ [CHANGED] 원본/클리핑/크기 로그를 남김
            print(f"   ❌ [Crop] empty crop | img(w,h)=({w},{h}) raw={raw} clipped={(cx1,cy1,cx2,cy2)}")
            return None
        return cropped
    
    except Exception as e:
        print(f"   ❌ [Crop Error] {e}")
        return None
