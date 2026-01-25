'''배치(Batch) 추출, 결과 캐싱(Caching), FAISS(고속 검색) 포함'''

import os
import torch
import torchreid
import numpy as np
import faiss
from tqdm import tqdm
from PIL import Image

class FastReIDEngine:
    def __init__(self, weights_path, gallery_dir, cache_dir="./cache"):
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.gallery_dir = gallery_dir
        self.cache_dir = cache_dir
        
        # 1. 모델 로드 (MSMT17 전용 가중치)
        self.extractor = torchreid.utils.FeatureExtractor(
            model_name='osnet_x1_0',
            model_path=weights_path,
            device=self.device
        )
        
        # 캐시 폴더 생성
        os.makedirs(self.cache_dir, exist_ok=True)
        
        self.vector_cache_path = os.path.join(self.cache_dir, "gallery_vectors.npy")
        self.name_cache_path = os.path.join(self.cache_dir, "gallery_names.npy")
        
        self.gallery_names = []
        self.gallery_vectors = None
        self.index = None

    def build_index(self, batch_size=64):
        """갤러리 이미지를 배치로 처리하고 FAISS 인덱스를 생성합니다."""
        
        # 캐시가 있으면 로드
        if os.path.exists(self.vector_cache_path) and os.path.exists(self.name_cache_path):
            print("📦 캐시된 데이터를 로드합니다...")
            self.gallery_vectors = np.load(self.vector_cache_path)
            self.gallery_names = np.load(self.name_cache_path).tolist()
        else:
            print("🔍 새롭게 특징을 추출합니다 (최초 1회)...")
            img_paths = [os.path.join(self.gallery_dir, f) for f in os.listdir(self.gallery_dir) if f.endswith('.jpg')]
            self.gallery_names = [os.path.basename(p) for p in img_paths]
            
            all_vectors = []
            # 배치 단위로 처리하여 GPU 효율 극대화
            for i in tqdm(range(0, len(img_paths), batch_size)):
                batch_paths = img_paths[i:i+batch_size]
                with torch.no_grad():
                    features = self.extractor(batch_paths).cpu().numpy()
                    # L2 정규화 (코사인 유사도 계산을 위함)
                    norms = np.linalg.norm(features, axis=1, keepdims=True)
                    features = features / norms
                    all_vectors.append(features)
            
            self.gallery_vectors = np.vstack(all_vectors).astype('float32')
            
            # 파일로 저장
            np.save(self.vector_cache_path, self.gallery_vectors)
            np.save(self.name_cache_path, np.array(self.gallery_names))

        # 2. FAISS 인덱스 구축 (내적 연산 기반)
        dimension = self.gallery_vectors.shape[1]
        self.index = faiss.IndexFlatIP(dimension) 
        self.index.add(self.gallery_vectors)
        print(f"✅ 인덱싱 완료: {self.index.ntotal}개의 이미지")

    def search(self, query_path, top_k=5):
        """FAISS를 사용하여 0.001초 만에 검색을 수행합니다."""
        if self.index is None:
            raise Exception("인덱스가 구축되지 않았습니다. build_index()를 먼저 실행하세요.")

        # 쿼리 이미지 특징 추출
        with torch.no_grad():
            query_feat = self.extractor(query_path).cpu().numpy()
            query_feat = query_feat / np.linalg.norm(query_feat)
        
        # FAISS 검색
        distances, indices = self.index.search(query_feat.astype('float32'), top_k)
        
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            results.append({
                "filename": self.gallery_names[idx],
                "similarity": float(dist)
            })
        return results

# --- 실행 예시 ---
WEIGHTS = r"C:/Users/SSAFY/Desktop/14th/S14P11B101/MA/reid/weights/osnet_x1_0_msmt17_combineall_256x128_amsgrad_ep150_stp60_lr0.0015_b64_fb10_softmax_labelsmooth_flip_jitter.pth" # 실제 경로
GALLERY = r"C:/Users/SSAFY/Desktop/14th/S14P11B101/data/market1501/Market-1501-v15.09.15/bounding_box_test"

engine = FastReIDEngine(WEIGHTS, GALLERY)
engine.build_index(batch_size=64) # 처음 실행 시에만 추출 진행

# 검색 테스트
test_query = r"C:/Users/SSAFY/Desktop/14th/S14P11B101/data/market1501/Market-1501-v15.09.15/query/0006_c3s3_075694_00.jpg"
# 0001_c1s1_001051_00.jpg
top_results = engine.search(test_query, top_k=5)

for i, res in enumerate(top_results):
    print(f"Rank {i+1} | {res['filename']} | 유사도: {res['similarity']:.4f}")