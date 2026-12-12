import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, ForeignKey, Index, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base_mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.workspace import WorkspaceMember

JSONType = JSON().with_variant(JSONB(), "postgresql")


class Role(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    permissions: Mapped[dict[str, Any]] = mapped_column(
        JSONType, default=dict, nullable=False
    )

    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("roles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    job_title: Mapped[str] = mapped_column(String(120), default="Data Analyst", nullable=False)
    organization: Mapped[str] = mapped_column(String(120), default="Cogniviz Workspace", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    role: Mapped[Role | None] = relationship(back_populates="users")
    preferences: Mapped["UserPreference | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    workspace_memberships: Mapped[list["WorkspaceMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_preferences"
    __table_args__ = (Index("ix_user_preferences_user_id", "user_id", unique=True),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    theme: Mapped[str] = mapped_column(String(32), default="obsidian-dark", nullable=False)
    accent_color: Mapped[str] = mapped_column(String(32), default="#6d8cff", nullable=False)
    default_chart_library: Mapped[str] = mapped_column(
        String(32), default="echarts", nullable=False
    )
    llm_provider: Mapped[str] = mapped_column(String(50), default="none", nullable=False)
    llm_model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    llm_base_url: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    encrypted_llm_api_key: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ui_settings: Mapped[dict[str, Any]] = mapped_column(
        JSONType, default=dict, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="preferences")
