from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import hash_password, verify_password
from app.database.session import get_db
from app.models.auth import User
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    PreferenceResponse,
    PreferenceUpdateRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserSummary,
)
from app.services.auth_service import (
    get_or_create_preferences,
    login_user,
    register_user,
    serialize_preferences,
    update_preferences,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Annotated[Session, Depends(get_db)]) -> AuthResponse:
    return register_user(db, payload)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> AuthResponse:
    return login_user(db, payload)


@router.post("/logout")
def logout(current_user: Annotated[User, Depends(get_current_user)]) -> dict[str, str]:
    return {"status": "ok", "message": f"Signed out {current_user.email}"}


@router.get("/me", response_model=UserSummary)
def get_me(current_user: Annotated[User, Depends(get_current_user)]) -> UserSummary:
    return UserSummary.model_validate(current_user)


@router.put("/profile", response_model=UserSummary)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> UserSummary:
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.job_title is not None:
        current_user.job_title = payload.job_title.strip()
    if payload.organization is not None:
        current_user.organization = payload.organization.strip()
    db.commit()
    db.refresh(current_user)
    return UserSummary.model_validate(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"status": "ok", "message": "Password updated successfully"}


@router.get("/preferences", response_model=PreferenceResponse)
def get_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    prefs = get_or_create_preferences(db, current_user)
    return serialize_preferences(prefs)


@router.put("/preferences", response_model=PreferenceResponse)
def save_preferences(
    payload: PreferenceUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    prefs = update_preferences(db, current_user, payload)
    return serialize_preferences(prefs)
