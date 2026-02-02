# market1501 데이터셋으로 동일인물 판단 진행 

import os
import torch
import torchreid
import numpy as np
from PIL import Image
from tqdm import tqdm

# 1. 경로 설정
DATA_PATH = r"C:/Users/SSAFY/Desktop/14th/S14P11B101/data/market1501/Market-1501-v15.09.15" # 실제 경로에 맞춰 수정
GALLERY_DIR = os.path.join(DATA_PATH, "bounding_box_test")
WEIGHTS_PATH = r"C:/Users/SSAFY/Desktop/14th/S14P11B101/MA/reid/weights/osnet_x1_0_msmt17_combineall_256x128_amsgrad_ep150_stp60_lr0.0015_b64_fb10_softmax_labelsmooth_flip_jitter.pth"

# 2. 모델 로드 (지난번 성공한 방식 사용)
extractor = torchreid.utils.FeatureExtractor(
    model_name='osnet_x1_0',
    model_path=WEIGHTS_PATH,
    device='cuda' if torch.cuda.is_available() else 'cpu'
)

def get_person_id(filename):
    """파일명에서 고유 ID 추출 (예: '0001_c1s1...' -> '0001')"""
    return filename.split('_')[0]

# 3. 갤러리(DB) 인덱싱 (최초 1회 실행 후 벡터 저장 추천)
def build_gallery_index(directory):
    img_names = [f for f in os.listdir(directory) if f.endswith('.jpg')]
    vectors = []
    
    print(f"갤러리 인덱싱 시작: {len(img_names)}개 이미지")
    for name in tqdm(img_names):
        path = os.path.join(directory, name)
        with torch.no_grad():
            feat = extractor(path).cpu().numpy().flatten()
            # 정규화
            feat = feat / np.linalg.norm(feat)
        vectors.append(feat)
        
    return img_names, np.array(vectors)

# 갤러리 인덱스 생성
gallery_names, gallery_vectors = build_gallery_index(GALLERY_DIR)

# 4. 동일 인물 검색 함수
def search_same_person(query_img_path, top_k=5):
    # 쿼리 이미지 특징 추출
    with torch.no_grad():
        query_feat = extractor(query_img_path).cpu().numpy().flatten()
        query_feat = query_feat / np.linalg.norm(query_feat)
    
    # 코사인 유사도 계산
    similarities = np.dot(gallery_vectors, query_feat)
    
    # 유사도 높은 순으로 정렬
    indices = np.argsort(similarities)[::-1]
    
    query_id = get_person_id(os.path.basename(query_img_path))
    print(f"\n[검색 쿼리] ID: {query_id} | 경로: {query_img_path}")
    print("-" * 50)
    
    for i in range(top_k):
        idx = indices[i]
        match_name = gallery_names[idx]
        match_id = get_person_id(match_name)
        score = similarities[idx]
        
        result_status = "정답 (HIT)" if query_id == match_id else "오답 (MISS)"
        print(f"Rank {i+1} | 유사도: {score:.4f} | ID: {match_id} | {result_status}")

# 5. 실행 테스트 (query 폴더의 아무 이미지나 선택)
query_image = os.path.join(DATA_PATH, "query", "0006_c3s3_075694_00.jpg") # 실제 있는 파일명으로 변경
search_same_person(query_image, top_k=5)