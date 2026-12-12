from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    job_title: str = Field(default="Data Analyst", max_length=120)
    organization: str = Field(default="Cogniviz Workspace", max_length=120)
    workspace_name: str | None = Field(default=None, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    job_title: str | None = Field(default=None, max_length=120)
    organization: str | None = Field(default=None, max_length=120)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class RoleSummary(ORMModel):
    id: UUID
    name: str
    description: str


class UserSummary(ORMModel):
    id: UUID
    email: EmailStr
    full_name: str
    job_title: str
    organization: str
    is_active: bool
    role: RoleSummary | None = None
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary
    default_workspace_id: UUID


class PreferenceResponse(ORMModel):
    id: UUID
    user_id: UUID
    theme: str
    accent_color: str
    default_chart_library: str
    llm_provider: str
    llm_model: str
    llm_base_url: str
    has_llm_api_key: bool = False
    ui_settings: dict[str, Any] = Field(default_factory=dict)


class PreferenceUpdateRequest(BaseModel):
    theme: str | None = Field(default=None, max_length=32)
    accent_color: str | None = Field(default=None, max_length=32)
    default_chart_library: str | None = Field(default=None, max_length=32)
    llm_provider: str | None = Field(default=None, max_length=50)
    llm_model: str | None = Field(default=None, max_length=120)
    llm_base_url: str | None = Field(default=None, max_length=255)
    llm_api_key: str | None = None
    ui_settings: dict[str, Any] | None = None
