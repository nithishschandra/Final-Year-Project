from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.auth import ORMModel


class ChartFilter(BaseModel):
    column: str
    operator: str = Field(default="eq", pattern="^(eq|neq|gt|gte|lt|lte|contains|in)$")
    value: Any


class ChartConfig(BaseModel):
    x_column: str | None = None
    y_column: str | None = None
    y_columns: list[str] = Field(default_factory=list)
    group_by: str | None = None
    aggregation: str = Field(
        default="sum", pattern="^(sum|avg|mean|count|min|max|median|none)$"
    )
    sort_order: str = Field(default="desc", pattern="^(asc|desc|none)$")
    limit: int = Field(default=30, ge=1, le=500)
    bins: int = Field(default=12, ge=3, le=50)
    filters: list[ChartFilter] = Field(default_factory=list)
    x_label: str | None = None
    y_label: str | None = None
    color_palette: list[str] = Field(default_factory=list)


class VisualizationCreateRequest(BaseModel):
    workspace_id: UUID | None = None
    dataset_id: UUID
    title: str = Field(min_length=2, max_length=160)
    description: str = ""
    chart_type: str = Field(
        pattern="^(bar|line|pie|doughnut|scatter|histogram|heatmap|area|box|kpi|geo)$"
    )
    config: ChartConfig
    is_recommended: bool = False


class VisualizationRenderRequest(BaseModel):
    dataset_id: UUID
    chart_type: str = Field(
        pattern="^(bar|line|pie|doughnut|scatter|histogram|heatmap|area|box|kpi|geo)$"
    )
    config: ChartConfig


class VisualizationSummary(ORMModel):
    id: UUID
    workspace_id: UUID
    dataset_id: UUID
    title: str
    description: str
    chart_type: str
    config: dict[str, Any]
    is_recommended: bool
    created_at: datetime
    updated_at: datetime


class ChartRecommendation(BaseModel):
    title: str
    chart_type: str
    reason: str
    score: float
    config: ChartConfig
    preview_data: dict[str, Any] = Field(default_factory=dict)


class WidgetCreatePayload(BaseModel):
    dataset_id: UUID | None = None
    visualization_id: UUID | None = None
    widget_type: str = Field(default="chart", pattern="^(kpi|chart|text|table)$")
    title: str = Field(min_length=1, max_length=160)
    chart_type: str = "bar"
    config: dict[str, Any] = Field(default_factory=dict)
    grid_x: int = Field(default=0, ge=0, le=12)
    grid_y: int = Field(default=0, ge=0)
    grid_w: int = Field(default=6, ge=1, le=12)
    grid_h: int = Field(default=4, ge=1, le=20)
    sort_order: int = 0


class DashboardCreateRequest(BaseModel):
    workspace_id: UUID | None = None
    dataset_id: UUID | None = None
    title: str = Field(min_length=2, max_length=160)
    description: str = ""
    summary: str = ""
    widgets: list[WidgetCreatePayload] = Field(default_factory=list)


class DashboardAutoGenerateRequest(BaseModel):
    workspace_id: UUID | None = None
    dataset_id: UUID
    title: str | None = None


class DashboardLayoutUpdateItem(BaseModel):
    id: UUID
    grid_x: int = Field(ge=0, le=12)
    grid_y: int = Field(ge=0)
    grid_w: int = Field(ge=1, le=12)
    grid_h: int = Field(ge=1, le=20)
    title: str | None = None
    config: dict[str, Any] | None = None


class DashboardUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = None
    summary: str | None = None
    global_filters: dict[str, Any] | None = None
    widgets: list[DashboardLayoutUpdateItem] | None = None


class DashboardWidgetSummary(ORMModel):
    id: UUID
    dashboard_id: UUID
    visualization_id: UUID | None
    dataset_id: UUID | None
    widget_type: str
    title: str
    chart_type: str
    config: dict[str, Any]
    grid_x: int
    grid_y: int
    grid_w: int
    grid_h: int
    sort_order: int


class DashboardSummary(ORMModel):
    id: UUID
    workspace_id: UUID
    dataset_id: UUID | None
    title: str
    description: str
    summary: str
    is_auto_generated: bool
    global_filters: dict[str, Any]
    layout_config: dict[str, Any]
    widgets: list[DashboardWidgetSummary] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class NLQueryRequest(BaseModel):
    workspace_id: UUID | None = None
    dataset_id: UUID
    question: str = Field(min_length=2, max_length=1000)


class NLQueryResponse(BaseModel):
    id: UUID
    dataset_id: UUID
    question: str
    intent: str
    provider_used: str
    query_plan: dict[str, Any]
    answer_summary: str
    result_payload: dict[str, Any]
    chart_spec: dict[str, Any]
    created_at: datetime


class MLTrainRequest(BaseModel):
    workspace_id: UUID | None = None
    dataset_id: UUID
    task_type: str = Field(
        pattern="^(regression|classification|clustering|anomaly_detection|forecasting)$"
    )
    algorithm: str = "auto"
    target_column: str = ""
    feature_columns: list[str] = Field(default_factory=list)
    date_column: str = ""
    n_clusters: int = Field(default=3, ge=2, le=10)
    forecast_periods: int = Field(default=6, ge=2, le=36)
    contamination: float = Field(default=0.05, ge=0.01, le=0.35)


class MLPredictInputRequest(BaseModel):
    features: dict[str, Any]


class ModelRunSummary(ORMModel):
    id: UUID
    workspace_id: UUID
    dataset_id: UUID
    task_type: str
    algorithm: str
    target_column: str
    feature_columns: list[str]
    status: str
    primary_metric_name: str
    primary_metric_value: float | None
    metrics: dict[str, Any]
    predictions_preview: list[dict[str, Any]]
    chart_data: dict[str, Any]
    summary: str
    created_at: datetime


class ReportGenerateRequest(BaseModel):
    workspace_id: UUID | None = None
    dataset_id: UUID | None = None
    dashboard_id: UUID | None = None
    title: str = Field(min_length=2, max_length=180)
    report_format: str = Field(pattern="^(pdf|xlsx)$")
    report_type: str = Field(
        default="executive", pattern="^(executive|profiling|dashboard|dataset)$"
    )


class ReportSummary(ORMModel):
    id: UUID
    workspace_id: UUID
    dataset_id: UUID | None
    dashboard_id: UUID | None
    title: str
    report_format: str
    report_type: str
    file_size_bytes: int
    executive_summary: str
    report_metadata: dict[str, Any]
    created_at: datetime
