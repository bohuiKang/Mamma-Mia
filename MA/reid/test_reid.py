import torch
import torchreid
from PIL import Image
import numpy as np



# 1. 특징 추출기 설정 (OSNet-x1-0 모델 사용)
# 처음 실행 시 약 300MB의 Pre-trained 가중치를 자동으로 다운로드합니다.

# 'market1501' 혹은 'msmt17' 가중치를 사용합니다.
WEIGHTS_PATH = 'C:/Users/SSAFY/Desktop/14th/S14P11B101/MA/reid/weights/osnet_x1_0_msmt17_combineall_256x128_amsgrad_ep150_stp60_lr0.0015_b64_fb10_softmax_labelsmooth_flip_jitter.pth'
extractor = torchreid.utils.FeatureExtractor(
    model_name='osnet_x1_0',
    model_path=WEIGHTS_PATH,
    device='cuda' if torch.cuda.is_available() else 'cpu'
)

def get_similarity(img_path1, img_path2):
    # 2. 각 이미지에서 512차원 특징 벡터 추출
    with torch.no_grad():
        features = extractor([img_path1, img_path2])
    
    # 추출된 특징을 넘파이 배열로 변환
    f1 = features[0].cpu().numpy()
    f2 = features[1].cpu().numpy()

    # 3. 코사인 유사도 계산
    # 공식: (A · B) / (||A|| * ||B||)
    similarity = np.dot(f1, f2) / (np.linalg.norm(f1) * np.linalg.norm(f2))
    
    return similarity

# --- 테스트 실행 ---
# AI Hub에서 받은 같은 사람 사진(img_a, img_b)과 
# 다른 사람 사진(img_c)을 준비해서 경로를 넣어보세요.
image_a = "C:/Users/SSAFY/Desktop/14th/S14P11B101/MA/reid/img/IN_H02003_SN1_091756_193.png" 
image_b = "C:/Users/SSAFY/Desktop/14th/S14P11B101/MA/reid/img/IN_H02003_SN1_091756_2011.png"  # 동일인물 (다른 각도 - 측면)
image_c = "C:/Users/SSAFY/Desktop/14th/S14P11B101/MA/reid/img/IN_H12003_SN3_091756_227.png" # 동일인물(다른 복장)

print("--- Re-ID 모델 성능 테스트 ---")
try:
    score_same = get_similarity(image_a, image_b)
    print(f"[동일인물 테스트] 유사도: {score_same:.4f}")
    if score_same > 0.7:
        print("결과: 동일인물일 가능성이 매우 높습니다! (Pass)")
    else:
        print("결과: 유사도가 낮습니다. 모델 혹은 이미지를 확인하세요.")

    print("-" * 30)

    score_diff = get_similarity(image_a, image_c)
    print(f"[타인 비교 테스트] 유사도: {score_diff:.4f}")
    if score_diff < 0.5:
        print("결과: 다른 인물로 잘 구분하고 있습니다. (Pass)")
except Exception as e:
    print(f"오류 발생: {e}\n이미지 경로가 정확한지 확인해 주세요.")