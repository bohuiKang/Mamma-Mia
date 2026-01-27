from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from database import get_session
from models import SearchSession, User
from schemas import SearchRequest, SearchHistoryRead
from dependencies import get_current_user
import uuid
import json
from typing import List

router = APIRouter()

@router.post("/")
def create_search(

    request: SearchRequest,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):

    # This is a dummy implementation as requested to "restore" functionality.
    # In a real app, this would trigger AI models or background tasks.
    search_id = str(uuid.uuid4())
    
    new_session = SearchSession(
        search_id=search_id,
        user_id=current_user.id,
        prompt=request.raw_text,
        filters=json.dumps({
            "start_time": request.start_time,
            "end_time": request.end_time,
            "cctv_ids": request.cctv_ids
        }),
        status="active"
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    
    return {"search_id": search_id, "status": "started"}

@router.get("/history", response_model=List[SearchHistoryRead])
def get_search_history(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    statement = select(SearchSession).where(SearchSession.user_id == current_user.id).order_by(SearchSession.created_at.desc())
    history = db.exec(statement).all()
    return history
