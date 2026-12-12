import re
import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.analytics import AnalyticsHistory
from app.models.auth import User
from app.models.bi import Dashboard, Report
from app.models.data import DataSource, Dataset
from app.models.workspace import Workspace, WorkspaceMember


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def log_activity(
    db: Session,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    action_type: str,
    description: str,
    entity_type: str = "",
    entity_id: str = "",
    details: dict[str, Any] | None = None,
) -> AnalyticsHistory:
    entry = AnalyticsHistory(
        workspace_id=workspace_id,
        user_id=user_id,
        action_type=action_type,
        entity_type=entity_type,
        entity_id=entity_id,
        description=description,
        details=details or {},
    )
    db.add(entry)
    return entry


def create_workspace(
    db: Session, user: User, name: str, description: str = ""
) -> Workspace:
    workspace = Workspace(
        name=name.strip(),
        slug=_slugify(name),
        description=description.strip(),
        owner_id=user.id,
        settings={"default_chart_library": "echarts"},
    )
    db.add(workspace)
    db.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=user.id,
        role_name="owner",
    )
    db.add(member)
    log_activity(
        db,
        workspace.id,
        user.id,
        "workspace_created",
        f"Created workspace '{workspace.name}'",
        entity_type="workspace",
        entity_id=str(workspace.id),
    )
    db.commit()
    db.refresh(workspace)
    return workspace


def list_user_workspaces(db: Session, user: User) -> list[Workspace]:
    member_ws_ids = (
        db.query(WorkspaceMember.workspace_id)
        .filter(WorkspaceMember.user_id == user.id)
        .all()
    )
    ids = {row[0] for row in member_ws_ids}
    return (
        db.query(Workspace)
        .filter((Workspace.owner_id == user.id) | (Workspace.id.in_(ids)))
        .order_by(Workspace.created_at.asc())
        .all()
    )


def add_workspace_member(
    db: Session, workspace: Workspace, actor: User, email: str, role_name: str
) -> WorkspaceMember:
    target = db.query(User).filter(User.email == email.lower().strip()).first()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No registered user found with email '{email}'",
        )
    existing = (
        db.query(WorkspaceMember)
        .filter(
            WorkspaceMember.workspace_id == workspace.id,
            WorkspaceMember.user_id == target.id,
        )
        .first()
    )
    if existing:
        existing.role_name = role_name
        member = existing
    else:
        member = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=target.id,
            role_name=role_name,
        )
        db.add(member)
    log_activity(
        db,
        workspace.id,
        actor.id,
        "member_added",
        f"Assigned {target.email} as {role_name}",
        entity_type="workspace_member",
        entity_id=str(target.id),
    )
    db.commit()
    db.refresh(member)
    return member


def get_workspace_overview(db: Session, workspace: Workspace) -> dict[str, Any]:
    datasets = (
        db.query(Dataset)
        .filter(Dataset.workspace_id == workspace.id, Dataset.is_archived.is_(False))
        .order_by(Dataset.updated_at.desc())
        .limit(6)
        .all()
    )
    dashboards = (
        db.query(Dashboard)
        .filter(Dashboard.workspace_id == workspace.id)
        .order_by(Dashboard.updated_at.desc())
        .limit(6)
        .all()
    )
    reports = (
        db.query(Report)
        .filter(Report.workspace_id == workspace.id)
        .order_by(Report.created_at.desc())
        .limit(6)
        .all()
    )
    data_sources = (
        db.query(DataSource)
        .filter(DataSource.workspace_id == workspace.id)
        .order_by(DataSource.updated_at.desc())
        .limit(10)
        .all()
    )
    activity = (
        db.query(AnalyticsHistory)
        .filter(AnalyticsHistory.workspace_id == workspace.id)
        .order_by(AnalyticsHistory.created_at.desc())
        .limit(15)
        .all()
    )

    stats = {
        "datasets": db.query(Dataset)
        .filter(Dataset.workspace_id == workspace.id, Dataset.is_archived.is_(False))
        .count(),
        "dashboards": db.query(Dashboard)
        .filter(Dashboard.workspace_id == workspace.id)
        .count(),
        "reports": db.query(Report)
        .filter(Report.workspace_id == workspace.id)
        .count(),
        "data_sources": db.query(DataSource)
        .filter(DataSource.workspace_id == workspace.id)
        .count(),
    }

    return {
        "workspace": workspace,
        "stats": stats,
        "recent_datasets": [
            {
                "id": str(d.id),
                "name": d.name,
                "row_count": d.row_count,
                "column_count": d.column_count,
                "source_format": d.source_format,
                "quality_score": d.quality_score,
                "updated_at": d.updated_at.isoformat(),
            }
            for d in datasets
        ],
        "recent_dashboards": [
            {
                "id": str(db_item.id),
                "title": db_item.title,
                "is_auto_generated": db_item.is_auto_generated,
                "widget_count": len(db_item.widgets),
                "updated_at": db_item.updated_at.isoformat(),
            }
            for db_item in dashboards
        ],
        "recent_reports": [
            {
                "id": str(r.id),
                "title": r.title,
                "report_format": r.report_format,
                "report_type": r.report_type,
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ],
        "data_sources": [
            {
                "id": str(s.id),
                "name": s.name,
                "source_type": s.source_type,
                "status": s.status,
                "last_tested_at": s.last_tested_at,
            }
            for s in data_sources
        ],
        "activity_history": activity,
    }
