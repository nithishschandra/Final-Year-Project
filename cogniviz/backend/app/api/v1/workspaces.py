import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_default_workspace, get_workspace_for_user
from app.database.session import get_db
from app.models.auth import User
from app.models.workspace import WorkspaceMember
from app.schemas.workspace import (
    WorkspaceCreateRequest,
    WorkspaceMemberAddRequest,
    WorkspaceMemberSummary,
    WorkspaceOverviewResponse,
    WorkspaceSummary,
    WorkspaceUpdateRequest,
)
from app.services.workspace_service import (
    add_workspace_member,
    create_workspace,
    get_workspace_overview,
    list_user_workspaces,
    log_activity,
)

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


@router.get("", response_model=list[WorkspaceSummary])
def list_workspaces(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[WorkspaceSummary]:
    return [WorkspaceSummary.model_validate(w) for w in list_user_workspaces(db, current_user)]


@router.post("", response_model=WorkspaceSummary, status_code=status.HTTP_201_CREATED)
def create_new_workspace(
    payload: WorkspaceCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceSummary:
    ws = create_workspace(db, current_user, payload.name, payload.description)
    return WorkspaceSummary.model_validate(ws)


@router.get("/overview", response_model=WorkspaceOverviewResponse)
def default_overview(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    workspace_id: uuid.UUID | None = None,
) -> dict:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db)
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    return get_workspace_overview(db, ws)


@router.get("/{workspace_id}/overview", response_model=WorkspaceOverviewResponse)
def workspace_overview(
    workspace_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    ws = get_workspace_for_user(workspace_id, current_user, db)
    return get_workspace_overview(db, ws)


@router.put("/{workspace_id}", response_model=WorkspaceSummary)
def update_workspace(
    workspace_id: uuid.UUID,
    payload: WorkspaceUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceSummary:
    ws = get_workspace_for_user(workspace_id, current_user, db, required_roles={"owner", "admin"})
    if payload.name is not None:
        ws.name = payload.name.strip()
    if payload.description is not None:
        ws.description = payload.description.strip()
    if payload.settings is not None:
        merged = dict(ws.settings or {})
        merged.update(payload.settings)
        ws.settings = merged
    log_activity(db, ws.id, current_user.id, "workspace_updated", f"Updated workspace '{ws.name}'", "workspace", str(ws.id))
    db.commit()
    db.refresh(ws)
    return WorkspaceSummary.model_validate(ws)


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberSummary])
def list_members(
    workspace_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[WorkspaceMemberSummary]:
    ws = get_workspace_for_user(workspace_id, current_user, db)
    members = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == ws.id).all()
    results = []
    for m in members:
        results.append(
            WorkspaceMemberSummary(
                id=m.id,
                user_id=m.user_id,
                role_name=m.role_name,
                user_email=m.user.email if m.user else "",
                user_name=m.user.full_name if m.user else "",
                created_at=m.created_at,
            )
        )
    return results


@router.post("/{workspace_id}/members", response_model=WorkspaceMemberSummary)
def add_member(
    workspace_id: uuid.UUID,
    payload: WorkspaceMemberAddRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceMemberSummary:
    ws = get_workspace_for_user(workspace_id, current_user, db, required_roles={"owner", "admin"})
    m = add_workspace_member(db, ws, current_user, payload.email, payload.role_name)
    return WorkspaceMemberSummary(
        id=m.id,
        user_id=m.user_id,
        role_name=m.role_name,
        user_email=m.user.email if m.user else "",
        user_name=m.user.full_name if m.user else "",
        created_at=m.created_at,
    )
