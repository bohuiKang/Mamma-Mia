from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from typing import List

from database import get_session
from models import AuditLog
from schemas import AuditLogRead
from dependencies import role_required

router = APIRouter()

@router.get("/", response_model=List[AuditLogRead])
async def get_audit_logs(
    db: Session = Depends(get_session),
    # Admin role required for viewing logs
    _ = Depends(role_required(["admin"]))
):
    # Retrieve all logs, ordered by newest first
    statement = select(AuditLog).order_by(AuditLog.created_at.desc())
    return db.exec(statement).all()
