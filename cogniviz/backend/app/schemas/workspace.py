from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.auth import ORMModel


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)


class WorkspaceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    settings: dict[str, Any] | None = None


class WorkspaceMemberAddRequest(BaseModel):
    email: str
    role_name: str = Field(default="analyst", pattern="^(owner|admin|analyst|viewer)$")


class WorkspaceMemberSummary(ORMModel):
    id: UUID
    user_id: UUID
    role_name: str
    user_email: str = ""
    user_name: str = ""
    created_at: datetime


class WorkspaceSummary(ORMModel):
    id: UUID
    name: str
    slug: str
    description: str
    owner_id: UUID
    settings: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ActivityItem(ORMModel):
    id: UUID
    action_type: str
    entity_type: str
    entity_id: str
    description: str
    details: dict[str, Any]
    created_at: datetime


class WorkspaceOverviewResponse(BaseModel):
    workspace: WorkspaceSummary
    stats: dict[str, int]
    recent_datasets: list[dict[str, Any]]
    recent_dashboards: list[dict[str, Any]]
    recent_reports: list[dict[str, Any]]
    data_sources: list[dict[str, Any]]
    activity_history: list[ActivityItem]
