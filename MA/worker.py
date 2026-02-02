# AI 모델 추론 전담 (SigLIP + OSNet) 

import redis
import os
import shutil
import json
import time
import random  # 실제 AI 모델 대체용

# ==========================================
# 1. 설정 (서버 코드와 동일해야 함)
# ==========================================

REDIS_HOST = "localhost"
REDIS_PORT = 6379
REDIS_DB = 0

# 유사도 기준 점수 (0.0 ~ 1.0)
SIMILARITY_THRESHOLD = 0.8  

# 데이터 보존 기간 (초 단위) - 유사도 높을 시
KEEP_TTL = 7 * 24 * 60 * 60  # 7일

# Redis 연결
rd = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

# ==========================================
# 2. AI 모델 시뮬레이션 함수
# ==========================================
def run_ai_inference(image_path: str, metadata: dict) -> float:
    """
    [여기에 실제 AI 모델 추론 코드를 작성하세요]
    현재는 테스트를 위해 0.5 ~ 1.0 사이의 랜덤 점수를 반환합니다.
    """
    print(f"   [AI Processing] Loading image: {image_path}")
    
    # 예: 모델 로드 및 추론...
    # img = cv2.imread(image_path)
    # score = model.predict(img)
    
    # 시뮬레이션: 2초 대기 후 랜덤 점수 리턴
    time.sleep(2) 
    mock_score = round(random.uniform(0.4, 0.9), 4) # 파일 생성 후 삭제 과정 확인을 위해 범위 변경
    return mock_score

# ==========================================
# 3. 데이터 정리(삭제) 함수
# ==========================================
def cleanup_data(event_uid: str, redis_key: str, file_dir: str):
    """RAM 디스크의 파일 폴더와 Redis 키를 삭제합니다."""
    try:
        # 1. 파일 시스템 삭제 (폴더 통째로 삭제)
        if os.path.exists(file_dir):
            shutil.rmtree(file_dir) # 폴더 내 이미지, 영상 모두 삭제
            print(f"   [Delete] File folder removed: {file_dir}")
        else:
            print(f"   [Warning] File folder not found: {file_dir}")

        # 2. Redis Key 삭제
        rd.delete(redis_key)
        print(f"   [Delete] Redis key removed: {redis_key}")

    except Exception as e:
        print(f"   [Error] Failed to cleanup {event_uid}: {e}")

# ==========================================
# 4. 메인 워커 루프
# ==========================================
def start_worker():
    print("🚀 AI Worker Started... Waiting for tasks.")
    
    while True:
        try:
            # 1. Redis 큐에서 작업 가져오기 (Blocking Pop)
            # 우선순위: queue:realtime 먼저 확인하고, 없으면 queue:past 확인
            # timeout=5: 5초 동안 데이터 없으면 None 반환 (무한 대기로 인한 멈춤 방지)
            task = rd.brpop(["queue:realtime", "queue:past"], timeout=5)
            
            if task:
                queue_name, event_uid = task
                print(f"\n✅ Task received from [{queue_name}]: {event_uid}")
                
                # 2. Redis에서 메타데이터 및 경로 조회
                redis_key = f"task:{event_uid}"
                task_data = rd.hgetall(redis_key)
                
                if not task_data:
                    print("   [Error] Data not found in Redis (Maybe expired?). Skipping.")
                    continue
                
                # 데이터 파싱
                img_path = task_data.get("img_path")
                meta_json = task_data.get("metadata")
                metadata = json.loads(meta_json) if meta_json else {}
                
                # 경로에 있는 폴더 경로 추출 (삭제 시 사용)
                # img_path 예: .../temp_ram_disk/{event_uid}/image.jpg
                # 즉, 폴더명은 cctv_id와 event_id가 합쳐진 'CCTV01_EVT001' 같은 형태가 됨
                file_dir = os.path.dirname(img_path)

                # 3. AI 추론 실행
                score = run_ai_inference(img_path, metadata)
                print(f"   [Result] Similarity Score: {score}")

                # 4. 결과에 따른 분기 처리
                if score >= SIMILARITY_THRESHOLD:
                    # [CASE A] 중요 데이터 (유사도 높음) -> 보존
                    print("   🎉 MATCH FOUND! Keeping data.")
                    
                    # Redis 업데이트: 점수 기록 및 상태 변경
                    rd.hset(redis_key, mapping={
                        "similarity_score": score,
                        "status": "matched"
                    })
                    
                    # 중요: TTL(수명)을 7일로 연장
                    rd.expire(redis_key, KEEP_TTL)
                    print(f"   [Info] TTL extended to {KEEP_TTL} seconds.")
                    
                else:
                    # [CASE B] 일반 데이터 (유사도 낮음) -> 즉시 삭제
                    print("   🗑️ No match. Deleting data.")
                    cleanup_data(event_uid, redis_key, file_dir)

            else:
                # 타임아웃 동안 작업이 없었음 (Loop 계속)
                pass

        except KeyboardInterrupt:
            print("\n🛑 Worker stopped by user.")
            break
        except Exception as e:
            print(f"⚠️ Unexpected Error in worker loop: {e}")
            time.sleep(1) # 에러 발생 시 1초 대기 후 재시도

if __name__ == "__main__":
    start_worker()