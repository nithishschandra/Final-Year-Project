"""create core cogniviz tables

Revision ID: 0002_cogniviz_core_schema
Revises: 0001_baseline
Create Date: 2026-12-12 00:00:00

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_cogniviz_core_schema"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONB_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _timestamps() -> tuple[sa.Column, sa.Column]:
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("permissions", JSONB_TYPE, nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("name", name="uq_roles_name"),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("roles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("job_title", sa.String(length=120), nullable=False, server_default="Data Analyst"),
        sa.Column("organization", sa.String(length=120), nullable=False, server_default="Cogniviz Workspace"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_timestamps(),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role_id", "users", ["role_id"])

    op.create_table(
        "user_preferences",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("theme", sa.String(length=32), nullable=False, server_default="obsidian-dark"),
        sa.Column("accent_color", sa.String(length=32), nullable=False, server_default="#6d8cff"),
        sa.Column("default_chart_library", sa.String(length=32), nullable=False, server_default="echarts"),
        sa.Column("llm_provider", sa.String(length=50), nullable=False, server_default="none"),
        sa.Column("llm_model", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("llm_base_url", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("encrypted_llm_api_key", sa.Text(), nullable=False, server_default=""),
        sa.Column("ui_settings", JSONB_TYPE, nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("user_id", name="uq_user_preferences_user_id"),
    )
    op.create_index("ix_user_preferences_user_id", "user_preferences", ["user_id"], unique=True)

    op.create_table(
        "workspaces",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "owner_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("settings", JSONB_TYPE, nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("slug", name="uq_workspaces_slug"),
    )
    op.create_index("ix_workspaces_slug", "workspaces", ["slug"], unique=True)
    op.create_index("ix_workspaces_owner_id", "workspaces", ["owner_id"])

    op.create_table(
        "workspace_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role_name", sa.String(length=50), nullable=False, server_default="owner"),
        *_timestamps(),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),
    )
    op.create_index("ix_workspace_members_workspace_id", "workspace_members", ["workspace_id"])
    op.create_index("ix_workspace_members_user_id", "workspace_members", ["user_id"])
    op.create_index("ix_workspace_members_ws_user", "workspace_members", ["workspace_id", "user_id"])

    op.create_table(
        "data_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("host", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("port", sa.Integer(), nullable=True),
        sa.Column("database_name", sa.String(length=140), nullable=False, server_default=""),
        sa.Column("username", sa.String(length=140), nullable=False, server_default=""),
        sa.Column("encrypted_credentials", sa.Text(), nullable=False, server_default=""),
        sa.Column("base_url", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("config", JSONB_TYPE, nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="configured"),
        sa.Column("last_tested_at", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("last_error", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
    )
    op.create_index("ix_data_sources_workspace_id", "data_sources", ["workspace_id"])
    op.create_index("ix_data_sources_created_by", "data_sources", ["created_by"])
    op.create_index("ix_data_sources_source_type", "data_sources", ["source_type"])

    op.create_table(
        "datasets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "data_source_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("data_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("source_format", sa.String(length=32), nullable=False, server_default="csv"),
        sa.Column("original_filename", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("column_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("columns_metadata", JSONB_TYPE, nullable=False),
        sa.Column("profile_summary", JSONB_TYPE, nullable=False),
        sa.Column("quality_score", sa.Float(), nullable=True),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        *_timestamps(),
    )
    op.create_index("ix_datasets_workspace_id", "datasets", ["workspace_id"])
    op.create_index("ix_datasets_created_by", "datasets", ["created_by"])
    op.create_index("ix_datasets_data_source_id", "datasets", ["data_source_id"])
    op.create_index("ix_datasets_ws_created", "datasets", ["workspace_id", "created_at"])

    op.create_table(
        "dataset_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("column_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("columns_metadata", JSONB_TYPE, nullable=False),
        sa.Column("transformation_steps", JSONB_TYPE, nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=False, server_default=""),
        *_timestamps(),
        sa.UniqueConstraint("dataset_id", "version_number", name="uq_dataset_version_num"),
    )
    op.create_index("ix_dataset_versions_dataset_id", "dataset_versions", ["dataset_id"])

    op.create_table(
        "visualizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("chart_type", sa.String(length=40), nullable=False),
        sa.Column("config", JSONB_TYPE, nullable=False),
        sa.Column("is_recommended", sa.Boolean(), nullable=False, server_default=sa.false()),
        *_timestamps(),
    )
    op.create_index("ix_visualizations_workspace_id", "visualizations", ["workspace_id"])
    op.create_index("ix_visualizations_dataset_id", "visualizations", ["dataset_id"])
    op.create_index("ix_visualizations_created_by", "visualizations", ["created_by"])

    op.create_table(
        "dashboards",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("is_auto_generated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("global_filters", JSONB_TYPE, nullable=False),
        sa.Column("layout_config", JSONB_TYPE, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_dashboards_workspace_id", "dashboards", ["workspace_id"])
    op.create_index("ix_dashboards_dataset_id", "dashboards", ["dataset_id"])
    op.create_index("ix_dashboards_created_by", "dashboards", ["created_by"])
    op.create_index("ix_dashboards_ws_created", "dashboards", ["workspace_id", "created_at"])

    op.create_table(
        "dashboard_widgets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "dashboard_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("dashboards.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "visualization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("visualizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("widget_type", sa.String(length=40), nullable=False, server_default="chart"),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("chart_type", sa.String(length=40), nullable=False, server_default="bar"),
        sa.Column("config", JSONB_TYPE, nullable=False),
        sa.Column("grid_x", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("grid_y", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("grid_w", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("grid_h", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
    )
    op.create_index("ix_dashboard_widgets_dashboard_id", "dashboard_widgets", ["dashboard_id"])
    op.create_index("ix_dashboard_widgets_visualization_id", "dashboard_widgets", ["visualization_id"])
    op.create_index("ix_dashboard_widgets_dataset_id", "dashboard_widgets", ["dataset_id"])

    op.create_table(
        "reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "dashboard_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("dashboards.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("report_format", sa.String(length=16), nullable=False),
        sa.Column("report_type", sa.String(length=40), nullable=False, server_default="executive"),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("executive_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("report_metadata", JSONB_TYPE, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_reports_workspace_id", "reports", ["workspace_id"])
    op.create_index("ix_reports_dataset_id", "reports", ["dataset_id"])
    op.create_index("ix_reports_dashboard_id", "reports", ["dashboard_id"])
    op.create_index("ix_reports_created_by", "reports", ["created_by"])

    op.create_table(
        "analytics_queries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(length=64), nullable=False, server_default="summary"),
        sa.Column("provider_used", sa.String(length=40), nullable=False, server_default="deterministic"),
        sa.Column("query_plan", JSONB_TYPE, nullable=False),
        sa.Column("answer_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("result_payload", JSONB_TYPE, nullable=False),
        sa.Column("chart_spec", JSONB_TYPE, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_analytics_queries_workspace_id", "analytics_queries", ["workspace_id"])
    op.create_index("ix_analytics_queries_dataset_id", "analytics_queries", ["dataset_id"])
    op.create_index("ix_analytics_queries_user_id", "analytics_queries", ["user_id"])
    op.create_index("ix_analytics_queries_ws_created", "analytics_queries", ["workspace_id", "created_at"])

    op.create_table(
        "analytics_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("entity_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("details", JSONB_TYPE, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_analytics_history_workspace_id", "analytics_history", ["workspace_id"])
    op.create_index("ix_analytics_history_user_id", "analytics_history", ["user_id"])
    op.create_index("ix_analytics_history_action_type", "analytics_history", ["action_type"])
    op.create_index("ix_analytics_history_ws_created", "analytics_history", ["workspace_id", "created_at"])

    op.create_table(
        "model_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "dataset_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("task_type", sa.String(length=40), nullable=False),
        sa.Column("algorithm", sa.String(length=80), nullable=False),
        sa.Column("target_column", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("feature_columns", JSONB_TYPE, nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="completed"),
        sa.Column("primary_metric_name", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("primary_metric_value", sa.Float(), nullable=True),
        sa.Column("metrics", JSONB_TYPE, nullable=False),
        sa.Column("predictions_preview", JSONB_TYPE, nullable=False),
        sa.Column("chart_data", JSONB_TYPE, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("artifact_path", sa.String(length=500), nullable=False, server_default=""),
        *_timestamps(),
    )
    op.create_index("ix_model_runs_workspace_id", "model_runs", ["workspace_id"])
    op.create_index("ix_model_runs_dataset_id", "model_runs", ["dataset_id"])
    op.create_index("ix_model_runs_created_by", "model_runs", ["created_by"])
    op.create_index("ix_model_runs_ws_created", "model_runs", ["workspace_id", "created_at"])


def downgrade() -> None:
    op.drop_table("model_runs")
    op.drop_table("analytics_history")
    op.drop_table("analytics_queries")
    op.drop_table("reports")
    op.drop_table("dashboard_widgets")
    op.drop_table("dashboards")
    op.drop_table("visualizations")
    op.drop_table("dataset_versions")
    op.drop_table("datasets")
    op.drop_table("data_sources")
    op.drop_table("workspace_members")
    op.drop_table("workspaces")
    op.drop_table("user_preferences")
    op.drop_table("users")
    op.drop_table("roles")
