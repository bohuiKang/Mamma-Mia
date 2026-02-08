from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc
from ORM_model import init_db, get_session, GradientPool

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from contextlib import asynccontextmanager
from FL_trainer import train

import base64
import requests
import os
from datetime import datetime

import uvicorn

    
# ----------------------------스케줄러----------------------------------

EDGE_DEVICES = [
    {"id": "edge_02", "ip": "edge2.mammamias.work"},
    # {"id": "edge_01", "ip": "edge1.mammamias.work"}
]

def trigger_edge_training():
    """1단계: 모든 엣지에게 훈련 시작 명령 전송"""
    print("[Scheduler] Starting Federated Learning on edges...")
    for edge in EDGE_DEVICES:
        try:
            url = f"http://{edge['ip']}/train"
            # 비동기로 훈련 시작 신호만 보냄
            requests.post(url, json={"mode": "fl_train"})
        except Exception as e:
            print(f"❌ Failed to trigger {edge['id']}: {e}")

def aggregate_and_push_model():
    """2단계: 취합된 그라디언트로 모델 업데이트 후 엣지로 배포"""
    print("🔄 [Scheduler] Aggregating gradients and pushing new model...")
    
    model_path = "./global_models/updated_model.pt"

    train()
    # 모델 업데이트 로직 (FL Aggregation)이 끝났다고 가정
    if os.path.exists(model_path):
        with open(model_path, 'rb') as f:
            files = {'model_file': f}
            data = {'version': 'v1.0.0'}
            for edge in EDGE_DEVICES:
                try:
                    url = f"http://{edge['ip']}/update_model"
                    response = requests.post(url, files=files, data=data, timeout=30)
                    print(f"Pushed to {edge['id']}: {response.status_code}")
                except Exception as e:
                    print(f"Failed to push to {edge['id']}: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # [Startup] 앱이 시작될 때 실행될 로직
    scheduler = BackgroundScheduler()
    
    # 작업 추가
    scheduler.add_job(trigger_edge_training, CronTrigger(hour=15, minute=31), id="train_job")
    scheduler.add_job(trigger_edge_training, CronTrigger(hour=15, minute=32), id="train_job2")
    scheduler.add_job(trigger_edge_training, CronTrigger(hour=15, minute=33), id="train_job3")
    scheduler.add_job(aggregate_and_push_model, CronTrigger(hour=15, minute=38), id="push_job")
    
    scheduler.start()
    yield  # --- 여기서 앱이 실행됨 ---

    # [Shutdown] 앱이 종료될 때 실행될 로직
    scheduler.shutdown()

# -----------------------------앱 정의-------------------------------
app = FastAPI(lifespan=lifespan)
init_db() # 테이블 자동 생성


@app.post("/collect-grads")
async def collect_grads(data: dict, db: Session = Depends(get_session)):
    try:
        # Base64 문자열을 바이너리로 복원
        grad_bytes = base64.b64decode(data['grads'])
        
        new_grad = GradientPool(
            base_version=data['base_version'],
            base_created_at=datetime.fromisoformat(data['base_created_at']),
            n_samples=data['n_samples'],
            grad_binary=grad_bytes
        )
        
        db.add(new_grad)
        db.commit()
        return {"status": "success", "message": "Gradient stored"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)