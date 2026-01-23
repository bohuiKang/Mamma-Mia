from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc
from ORM import SessionLocal, init_db, ModelStorage, GradientPool
import base64

app = FastAPI()
init_db() # 테이블 자동 생성

# DB 세션 의존성 주입
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.post("/collect-grads")
async def collect_grads(data: dict, db: Session = Depends(get_db)):
    try:
        # Base64 문자열을 바이너리로 복원
        grad_bytes = base64.b64decode(data['grads'])
        
        new_grad = GradientPool(
            base_version=data['base_version'],
            base_created_at=data['base_created_at'], # ISO 포맷 문자열 처리 필요
            n_samples=data['n_samples'],
            grad_binary=grad_bytes
        )
        
        db.add(new_grad)
        db.commit()
        return {"status": "success", "message": "Gradient stored"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))