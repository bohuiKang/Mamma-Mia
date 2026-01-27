from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from database import get_session
from models import User, AuditLog, SearchSession
from schemas import SearchRequest, SearchResponse, SearchPayload, SearchResultItem
from dependencies import get_current_user 
import time
from datetime import datetime, timedelta
import random
from typing import List

router = APIRouter()
# Search endpoints

# --- Mock MainAI & Hardware Interaction ---
async def mock_forward_to_external_systems(payload: SearchPayload) -> list[SearchResultItem]:
    """
    Simulates sending the raw text and and metadata to MainAI and Hardware terminals.
    """
    end_time_str = payload.end_time.isoformat() if payload.end_time else "REAL-TIME"
    
    # Simulate processing delay
    time.sleep(random.uniform(0.1, 0.4))
    
    results = []
    # Simplified mock results
    num_results = random.randint(2, 4)
    for i in range(num_results):
        results.append(SearchResultItem(
            id=f"res_{payload.index}_{i}",
            terminal_id=random.choice(payload.cctv_ids) if payload.cctv_ids else f"TERMINAL-00{random.randint(1, 3)}",
            timestamp=datetime.now() - timedelta(minutes=random.randint(1, 120)),
            image_url=f"https://picsum.photos/seed/{payload.index}{i}/400/300",
            score=0.99 - (i * 0.04),
            metadata={"location": "Search Area", "cam_id": f"C-{i+1}"}
        ))
    return results

@router.get("/history", response_model=List[SearchSession])
def get_search_history(
    limit: int = 10,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve search history from the database involved by the current user.
    """
    statement = select(SearchSession).where(SearchSession.user_id == current_user.id).order_by(SearchSession.created_at.desc()).limit(limit)
    sessions = db.exec(statement).all()
    return sessions

@router.get("/history/{search_id}", response_model=SearchSession)
def get_single_search_session(
    search_id: str,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve a single search session by its search_id.
    """
    statement = select(SearchSession).where(SearchSession.search_id == search_id)
    session = db.exec(statement).first()
    if not session:
        raise HTTPException(status_code=404, detail="Search session not found")

    return session

@router.post("/", response_model=SearchResponse)
async def perform_search(
    request: SearchRequest,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    start_time_exec = time.time()
    
    # Block 1: Create and Persist Search Session (Independent Transaction)
    try:
        import uuid
        temp_search_id = f"TEMP-{uuid.uuid4()}"

        search_filters = {
            "start_time": request.start_time.isoformat(),
            "end_time": request.end_time.isoformat() if request.end_time else None,
            "cctv_ids": request.cctv_ids
        }

        new_session = SearchSession(
            search_id=temp_search_id,
            user_id=current_user.id, # Assign the current user ID
            prompt=request.raw_text,
            filters=search_filters,
            status="PENDING" # Start as PENDING
        )
        db.add(new_session)
        db.commit()
        db.refresh(new_session)
        
        # Update with final ID
        final_search_id = f"SES-{new_session.id}"
        new_session.search_id = final_search_id
        db.add(new_session)
        db.commit()
        db.refresh(new_session)
        
    except Exception as e:
        print(f"[ERROR] Failed to create search session: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    # Block 2: External Systems & Finalize (If this fails, session remains but marked as failed or pending)
    try:
        # Prepare Payload
        payload = SearchPayload(
            index=new_session.id,
            raw_text=request.raw_text,
            start_time=request.start_time,
            end_time=request.end_time,
            cctv_ids=request.cctv_ids
        )
        
        # Forward to MainAI and Hardware
        results = await mock_forward_to_external_systems(payload)
        
        execution_time = (time.time() - start_time_exec) * 1000
        
        # Update Session Status to COMPLETED
        new_session.status = "COMPLETED"
        db.add(new_session)
        
        # Create Audit Log
        audit = AuditLog(
            user_id=current_user.id,
            user_name=current_user.username,
            role=current_user.roles,
            action=f"NLP Search (ID: {new_session.id}, Prompt: '{request.raw_text}')",
            action_type="SEARCH",
            resource="search_session",
            resource_id=str(new_session.id),
            status="SUCCESS",
            details=f"Forwarded to AI/HW. Range: {request.start_time.isoformat()} to {request.end_time.isoformat() if request.end_time else 'Real-time'}"
        )
        db.add(audit)
        db.commit()
        
        return SearchResponse(
            payload=payload,
            results=results,
            total_count=len(results),
            execution_time_ms=execution_time
        )
        
    except Exception as e:
        # Mark session as FAILED if possible
        print(f"[ERROR] External search failed: {str(e)}")
        try:
            new_session.status = "FAILED"
            db.add(new_session)
            db.commit()
        except:
            pass # Ignore DB errors during error handling
            
        raise HTTPException(status_code=500, detail=f"Search execution failed: {str(e)}")
