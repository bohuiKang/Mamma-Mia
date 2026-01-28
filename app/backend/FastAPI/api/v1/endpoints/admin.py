from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from typing import List
import secrets
import string

from database import get_session
from models import User, AuditLog
from schemas import UserRead, UserCreate, UserUpdate, PasswordResetResponse, UserReadList
from dependencies import role_required, get_current_user
from security import get_password_hash

router = APIRouter()

@router.get("/users", response_model=UserReadList)
async def get_users(
    db: Session = Depends(get_session),
    _ = Depends(role_required(["admin"]))
):
    users = db.exec(select(User)).all()
    return {"items": users, "total": len(users)}

@router.post("/users", response_model=UserRead)
async def create_user(
    user_in: UserCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _ = Depends(role_required(["admin"]))
):
    existing = db.exec(select(User).where(User.username == user_in.username)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")
    
    # Password generation if not provided
    password = user_in.password
    if not password:
        password = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(12))
    
    new_user = User(
        username=user_in.username,
        password_hash=get_password_hash(password),
        roles=",".join(user_in.roles),
        is_active=user_in.is_active
    )
    db.add(new_user)
    db.flush()
    
    # Log the action
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="CREATE",
        resource="USER",
        resource_id=new_user.username,
        details=f"Created user: {new_user.username} with roles: {new_user.roles}"
    )
    db.add(audit)
    db.commit()
    db.refresh(new_user)
    
    # If password was generated, we might want to return it once? 
    # But UserRead doesn't have it. CreateUserDialog handles it 
    # by showing a success message usually. 
    # Here we just return the user object.
    return new_user

@router.patch("/users/{user_id}", response_model=UserRead)
async def update_user(
    user_id: int,
    user_in: UserUpdate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _ = Depends(role_required(["admin"]))
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user_in.roles is not None:
        user.roles = ",".join(user_in.roles)
    
    if user_in.is_active is not None:
        user.is_active = user_in.is_active
        
    db.add(user)
    
    # Log action
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="UPDATE",
        resource="USER",
        resource_id=user.username,
        details=f"Updated user: {user.username}. Roles: {user.roles}, Active: {user.is_active}"
    )
    db.add(audit)
    db.commit()
    db.refresh(user)
    return user

@router.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _ = Depends(role_required(["admin"]))
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.username == "admin":
        raise HTTPException(status_code=400, detail="Cannot delete main admin account")
    
    username = user.username
    db.delete(user)
    
    # Log action
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="DELETE",
        resource="USER",
        resource_id=username,
        details=f"Deleted user: {username}"
    )
    db.add(audit)
    db.commit()
    return {"message": "User deleted successfully"}

@router.post("/users/{user_id}/reset-password", response_model=PasswordResetResponse)
async def reset_password(
    user_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
    _ = Depends(role_required(["admin"]))
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    new_password = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(12))
    user.password_hash = get_password_hash(new_password)
    db.add(user)
    
    # Log action
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="UPDATE",
        resource="USER",
        resource_id=user.username,
        details=f"Reset password for user: {user.username}"
    )
    db.add(audit)
    db.commit()
    
    return {"new_password": new_password}

