from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from database import get_session
from models import AuditLog
from dependencies import role_required
from typing import List

router = APIRouter()

@router.get("/", response_model=List[AuditLog])
def get_audit_logs(
    db: Session = Depends(get_session),
    current_user = Depends(role_required(["admin"]))
):
    statement = select(AuditLog).order_by(AuditLog.created_at.desc())
    logs = db.exec(statement).all()
    return logs
