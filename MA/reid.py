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
            # 1. torchreid 모델 빌드 (num_classes=4101로 직접 지정)
            self.model = torchreid.models.build_model(
                name='osnet_x1_0',
                num_classes=4101,  # 로드하려는 가중치에 맞춰 4101로 설정
                loss='softmax',
                pretrained=False # 우리의 가중치를 로드할 것이므로 False
            )
            self.model.to(self.device)
            self.model.eval() # 추론 모드 설정

            # 2. 모델 가중치 로드
            checkpoint = torch.load(weights_path, map_location=self.device, weights_only=False)
            
            if 'state_dict' in checkpoint:
                state_dict = checkpoint['state_dict']
            else:
                state_dict = checkpoint

            # 체크포인트 키 정리 (예: 'model.' 접두사 제거)
            new_state_dict = {}
            for k, v in state_dict.items():
                if k.startswith('model.'): # 'model.' 접두사 제거
                    new_state_dict[k[6:]] = v
                else:
                    new_state_dict[k] = v

            # ReID 모델의 경우 classifier 레이어가 다를 수 있으므로 매칭되지 않는 키는 무시
            # num_classes를 맞췄으므로 strict=True도 시도해 볼 수 있지만, 안전을 위해 False
            self.model.load_state_dict(new_state_dict, strict=False)
            
            print("✅ [ReID] 모델 로딩 완료.")
        except Exception as e:
            print(f"❌ [ReID] 모델 로딩 실패: {e}")
            raise e

    def extract_vector(self, image_input):
        """
        이미지(Numpy)를 받아 정규화된 특징 벡터(Bytes)를 반환
        """
        try:
            # 이미지 포맷 변환 (Numpy -> PIL -> Tensor)
            if isinstance(image_input, bytes):
                nparr = np.frombuffer(image_input, np.uint8)
                image_numpy = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                image = Image.fromarray(cv2.cvtColor(image_numpy, cv2.COLOR_BGR2RGB))
            elif isinstance(image_input, np.ndarray):
                image = Image.fromarray(cv2.cvtColor(image_input, cv2.COLOR_BGR2RGB))
            else:
                image = image_input

            # torchreid의 기본 transform 사용
            transform = torchreid.data.transforms.build_transforms(
                height=256, # Explicitly pass height
                width=128,  # Explicitly pass width
                norm_mean=[0.485, 0.456, 0.406], # ImageNet mean
                norm_std=[0.229, 0.224, 0.225],  # ImageNet std
                is_train=False
            )[1]
            image_tensor = transform(image).unsqueeze(0).to(self.device) # 배치 차원 추가

            # 추론
            with torch.no_grad():
                features = self.model(image_tensor)
            
                # [여기가 확인 포인트!]
                print(f"🔍 [ReID Dimension Check] features shape: {features.shape}")
                
            # L2 정규화 (유사도 검색 정확도 향상을 위해 필수)
            features = features.cpu().numpy()
            norms = np.linalg.norm(features, axis=1, keepdims=True)
            features = features / norms
            
            # Numpy Array -> Bytes 직렬화 (Redis 저장을 위해)
            # float32 형태로 변환 후 바이트로 변환
            vector_bytes = features[0].astype('float32').tolist()   # tobytes() 벡터는 tolist를 기반으로 받아서 tolist로 저장하도록 구성되어 있기 때문에 리스트로 보내는게 맞다고 함.
            return vector_bytes

        except Exception as e:
            print(f"❌ [ReID Error] 벡터 추출 중 오류: {e}")
            return None
        
