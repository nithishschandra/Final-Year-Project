import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    encrypt_secret,
    hash_password,
    verify_password,
)
from app.models.auth import Role, User, UserPreference
from app.models.workspace import Workspace, WorkspaceMember
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    PreferenceUpdateRequest,
    RegisterRequest,
    UserSummary,
)
from app.services.workspace_service import _slugify, log_activity

DEFAULT_ROLES = [
    ("admin", "Full workspace and platform administration", {"all": True}),
    ("analyst", "Create datasets, visualizations, dashboards, ML models, and reports", {"read": True, "write": True}),
    ("viewer", "View dashboards and download reports", {"read": True, "write": False}),
]


def ensure_default_roles(db: Session) -> dict[str, Role]:
    existing = {r.name: r for r in db.query(Role).all()}
    for name, desc, perms in DEFAULT_ROLES:
        if name not in existing:
            role = Role(name=name, description=desc, permissions=perms)
            db.add(role)
            db.flush()
            existing[name] = role
    return existing


def register_user(db: Session, payload: RegisterRequest) -> AuthResponse:
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    roles = ensure_default_roles(db)
    # First registered user receives admin role; subsequent users default to analyst
    is_first_user = db.query(User).count() == 0
    assigned_role = roles["admin"] if is_first_user else roles["analyst"]

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=assigned_role.id,
        job_title=payload.job_title.strip() or "Data Analyst",
        organization=payload.organization.strip() or "Cogniviz Workspace",
    )
    db.add(user)
    db.flush()

    prefs = UserPreference(
        user_id=user.id,
        theme="obsidian-dark",
        accent_color="#6d8cff",
        default_chart_library="echarts",
        llm_provider="none",
        ui_settings={"compact_sidebar": False, "show_sql_preview": True},
    )
    db.add(prefs)

    ws_name = (payload.workspace_name or f"{user.full_name.split()[0]}'s Workspace").strip()
    workspace = Workspace(
        name=ws_name,
        slug=_slugify(ws_name),
        description="Default private analytics workspace",
        owner_id=user.id,
        settings={"default_chart_library": "echarts"},
    )
    db.add(workspace)
    db.flush()

    db.add(
        WorkspaceMember(
            workspace_id=workspace.id,
            user_id=user.id,
            role_name="owner",
        )
    )
    log_activity(
        db,
        workspace.id,
        user.id,
        "user_registered",
        f"Registered account and initialized workspace '{workspace.name}'",
        entity_type="workspace",
        entity_id=str(workspace.id),
    )

    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, extra_claims={"email": user.email})
    return AuthResponse(
        access_token=token,
        user=UserSummary.model_validate(user),
        default_workspace_id=workspace.id,
    )


def login_user(db: Session, payload: LoginRequest) -> AuthResponse:
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    membership = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.user_id == user.id)
        .order_by(WorkspaceMember.created_at.asc())
        .first()
    )
    if membership:
        default_ws_id = membership.workspace_id
    else:
        ws = Workspace(
            name=f"{user.full_name.split()[0]}'s Workspace",
            slug=_slugify(user.full_name),
            description="Private analytics workspace",
            owner_id=user.id,
            settings={},
        )
        db.add(ws)
        db.flush()
        db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role_name="owner"))
        default_ws_id = ws.id

    log_activity(
        db,
        default_ws_id,
        user.id,
        "user_login",
        f"Signed in ({user.email})",
        entity_type="user",
        entity_id=str(user.id),
    )
    db.commit()

    token = create_access_token(user.id, extra_claims={"email": user.email})
    return AuthResponse(
        access_token=token,
        user=UserSummary.model_validate(user),
        default_workspace_id=default_ws_id,
    )


def get_or_create_preferences(db: Session, user: User) -> UserPreference:
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if prefs is None:
        prefs = UserPreference(user_id=user.id, ui_settings={})
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


def update_preferences(
    db: Session, user: User, payload: PreferenceUpdateRequest
) -> UserPreference:
    prefs = get_or_create_preferences(db, user)
    if payload.theme is not None:
        prefs.theme = payload.theme
    if payload.accent_color is not None:
        prefs.accent_color = payload.accent_color
    if payload.default_chart_library is not None:
        prefs.default_chart_library = payload.default_chart_library
    if payload.llm_provider is not None:
        prefs.llm_provider = payload.llm_provider
    if payload.llm_model is not None:
        prefs.llm_model = payload.llm_model
    if payload.llm_base_url is not None:
        prefs.llm_base_url = payload.llm_base_url
    if payload.llm_api_key is not None:
        prefs.encrypted_llm_api_key = (
            encrypt_secret(payload.llm_api_key.strip()) if payload.llm_api_key.strip() else ""
        )
    if payload.ui_settings is not None:
        merged = dict(prefs.ui_settings or {})
        merged.update(payload.ui_settings)
        prefs.ui_settings = merged
    db.commit()
    db.refresh(prefs)
    return prefs


def serialize_preferences(prefs: UserPreference) -> dict:
    return {
        "id": prefs.id,
        "user_id": prefs.user_id,
        "theme": prefs.theme,
        "accent_color": prefs.accent_color,
        "default_chart_library": prefs.default_chart_library,
        "llm_provider": prefs.llm_provider,
        "llm_model": prefs.llm_model,
        "llm_base_url": prefs.llm_base_url,
        "has_llm_api_key": bool(prefs.encrypted_llm_api_key),
        "ui_settings": prefs.ui_settings or {},
    }
