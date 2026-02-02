import torch
import cv2
import numpy as np
from PIL import Image
from transformers import pipeline

class SigLIPFilter:
    def __init__(self, model_path, device_id=0):
        """
        SigLIP 모델을 초기화합니다.
        model_path: 로컬 모델 경로
        device_id: GPU ID (0, 1, ...), CPU는 -1
        """
        print(f"🔄 [SigLIP] 모델 로딩 중... ({model_path})")
        try:
            self.classifier = pipeline(
                task="zero-shot-image-classification",
                model=model_path,
                device=device_id,
                dtype=torch.float16  # GPU 메모리 절약
            )
            print("✅ [SigLIP] 모델 로딩 완료.")
        except Exception as e:
            print(f"❌ [SigLIP] 모델 로딩 실패: {e}")
            raise e

    def predict(self, image_input, prompt_text):        
        """
        Crop된 이미지(Numpy)와 텍스트를 받아 유사도 점수(0.0~1.0) 반환
        """
        try:
            # 1. 이미지 포맷 변환 (Bytes -> Numpy -> PIL)
            if isinstance(image_input, bytes):
                nparr = np.frombuffer(image_input, np.uint8)
                image_numpy = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if image_numpy is None:
                    print("❌ [SigLIP] 이미지 디코딩 실패")
                    return 0.0
                image = Image.fromarray(cv2.cvtColor(image_numpy, cv2.COLOR_BGR2RGB))
            elif isinstance(image_input, np.ndarray):
                image = Image.fromarray(cv2.cvtColor(image_input, cv2.COLOR_BGR2RGB))
            else:
                image = image_input

            # 2. 추론 실행
            candidate_labels = [prompt_text, "others"]
            results = self.classifier(image, candidate_labels=candidate_labels)
            
            for res in results:
                if res['label'] == prompt_text:
                    return res['score']
            return 0.0
            
        except Exception as e:
            print(f"❌ [SigLIP Error] 예측 중 오류: {e}")
            return 0.0