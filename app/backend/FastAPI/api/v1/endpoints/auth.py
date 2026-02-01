from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select
from datetime import timedelta

from database import get_session
from models import User, AuditLog
from schemas import LoginRequest, Token, UserRead, UserCreate
from security import verify_password, create_access_token, get_password_hash
from security import ACCESS_TOKEN_EXPIRE_MINUTES # Assuming it's exported or available

router = APIRouter()

@router.post("/login", response_model=Token)
def login(request: LoginRequest, db: Session = Depends(get_session)):
    user = db.exec(select(User).where(User.username == request.username)).first()
    
    if not user or not verify_password(request.password, user.password_hash):
        # Record failed login attempt
        audit_log = AuditLog(
            user_name=request.username,
            action_type="LOGIN",
            resource="AUTH",
            resource_id="LOGIN_FAILED",
            details=f"Invalid login attempt for user: {request.username}"
        )
        db.add(audit_log)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "roles": user.roles}, 
        expires_delta=access_token_expires
    )
    
    audit_entry = AuditLog(
        user_id=user.id,
        user_name=user.username,
        action_type="LOGIN",
        resource="AUTH",
        resource_id="LOGIN_SUCCESS",
        details=f"User logged in: {user.username}"
    )
    db.add(audit_entry)
    db.commit()

    return {
        "access_token": access_token, 
        "token_type": "bearer",
        "user": user
    }

