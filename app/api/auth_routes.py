import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.database import get_db
from app.models.sql_models import User
from app.models.schemas import UserLoginRequest, UserCreateRequest, UserResponse, TokenResponse
from app.auth.security import (
    verify_password,
    hash_password,
    create_access_token,
    get_current_user,
    require_role,
    seed_default_users
)

logger = logging.getLogger("clinical_discharge.api.auth")
router = APIRouter(prefix="/api/auth", tags=["Authentication & RBAC"])

@router.post("/login", response_model=TokenResponse)
def login(request: UserLoginRequest, db: Session = Depends(get_db)):
    """Authenticates clinical personnel and issues signed JWT bearer token."""
    # Ensure default users are seeded
    seed_default_users(db)

    stmt = select(User).where(User.username == request.username)
    user = db.execute(stmt).scalar_one_or_none()

    if not user or not verify_password(request.password, user.hashed_password):
        logger.warning(f"Failed login attempt for username: {request.username}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user account")

    access_token = create_access_token(data={"sub": user.username, "role": user.role, "name": user.full_name})
    logger.info(f"User {user.username} ({user.role}) successfully authenticated.")

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role,
            "doctor_license": user.doctor_license,
            "department": user.department,
            "is_active": user.is_active
        }
    }

@router.get("/me", response_model=UserResponse)
def get_current_user_profile(current_user: User = Depends(get_current_user)):
    """Returns the authenticated caller's profile and RBAC role."""
    return current_user

@router.get("/users", response_model=List[UserResponse])
def list_clinical_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["ADMINISTRATOR", "DOCTOR"]))
):
    """Lists registered clinical staff (accessible to Administrators and Doctors)."""
    seed_default_users(db)
    stmt = select(User).order_by(User.id)
    users = db.execute(stmt).scalars().all()
    return users

@router.post("/register", response_model=UserResponse)
def register_user(
    request: UserCreateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["ADMINISTRATOR"]))
):
    """Registers a new clinical user (Administrator only)."""
    stmt = select(User).where(User.username == request.username)
    existing = db.execute(stmt).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    new_user = User(
        username=request.username,
        hashed_password=hash_password(request.password),
        full_name=request.full_name,
        role=request.role.upper(),
        doctor_license=request.doctor_license,
        department=request.department,
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    logger.info(f"Admin {admin.username} created new user {new_user.username} with role {new_user.role}")
    return new_user
