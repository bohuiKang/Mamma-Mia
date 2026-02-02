import torch
import torchreid
import cv2
import numpy as np
from PIL import Image

class ReIDExtractor:
    def __init__(self, weights_path):
        """
        OSNet 모델을 초기화합니다.
        """
        print(f"🔄 [ReID] OSNet 모델 로딩 중... ({weights_path})")
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        
        try:
            # torchreid FeatureExtractor 초기화
            self.extractor = torchreid.utils.FeatureExtractor(
                model_name='osnet_x1_0',
                model_path=weights_path,
                device=self.device
            )
            print("✅ [ReID] 모델 로딩 완료.")
        except Exception as e:
            print(f"❌ [ReID] 모델 로딩 실패: {e}")
            raise e

    def extract_vector(self, image_input):
        """
        이미지(Numpy)를 받아 정규화된 특징 벡터(Bytes)를 반환
        """
        try:
            # 이미지 포맷 변환 (Bytes -> Numpy -> PIL)
            if isinstance(image_input, bytes):
                nparr = np.frombuffer(image_input, np.uint8)
                image_numpy = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                image = Image.fromarray(cv2.cvtColor(image_numpy, cv2.COLOR_BGR2RGB))
            elif isinstance(image_input, np.ndarray):
                image = Image.fromarray(cv2.cvtColor(image_input, cv2.COLOR_BGR2RGB))
            else:
                image = image_input

            # 추론 (리스트 형태로 전달해야 함)
            features = self.extractor([image]).cpu().numpy()
            
            # L2 정규화 (유사도 검색 정확도 향상을 위해 필수)
            norms = np.linalg.norm(features, axis=1, keepdims=True)
            features = features / norms
            
            # Numpy Array -> Bytes 직렬화 (Redis 저장을 위해)
            # float32 형태로 변환 후 바이트로 변환
            vector_bytes = features[0].astype('float32').tobytes()
            return vector_bytes

        except Exception as e:
            print(f"❌ [ReID Error] 벡터 추출 중 오류: {e}")
            return None