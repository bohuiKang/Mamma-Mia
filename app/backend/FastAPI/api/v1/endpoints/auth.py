from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from database import get_session
from models import User, AuditLog
from schemas import LoginRequest, Token, UserRead, UserCreate
from security import verify_password, create_access_token, get_password_hash
from datetime import datetime

router = APIRouter()

@router.post("/login", response_model=Token)
def login(request: LoginRequest, db: Session = Depends(get_session)):
    user = db.exec(select(User).where(User.username == request.username)).first()
    
    if not user or not verify_password(request.password, user.password_hash):
        # Record failed login attempt
        audit_log = AuditLog(
            user_name=request.username,
            action="Login Attempt",
            action_type="LOGIN",
            status="FAILURE",
            details="Invalid username or password"
        )
        db.add(audit_log)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )

    access_token = create_access_token(data={"sub": user.username, "roles": user.roles})
    
    # Record successful login
    audit_log = AuditLog(
        user_id=user.id,
        user_name=user.username,
        role=user.roles,
        action="User Login",
        action_type="LOGIN",
        status="SUCCESS"
    )
    db.add(audit_log)
    db.commit()

    return {
        "access_token": access_token, 
        "token_type": "bearer",
        "user": user
    }

# Temporary register for testing
@router.post("/register", response_model=UserRead)
def register(user_data: UserCreate, db: Session = Depends(get_session)):
    existing_user = db.exec(select(User).where(User.username == user_data.username)).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    
    new_user = User(
        username=user_data.username,
        password_hash=get_password_hash(user_data.password),
        roles=user_data.roles
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user
