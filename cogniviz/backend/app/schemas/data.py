from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.auth import ORMModel


class DataSourceCreateRequest(BaseModel):
    workspace_id: UUID | None = None
    name: str = Field(min_length=2, max_length=140)
    source_type: str = Field(
        pattern="^(csv|excel|postgresql|mysql|mssql|rest_api)$"
    )
    host: str = ""
    port: int | None = None
    database_name: str = ""
    username: str = ""
    password: str = ""
    base_url: str = ""
    api_key: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class DataSourceTestResponse(BaseModel):
    success: bool
    status: str
    message: str
    latency_ms: float | None = None
    sample_tables: list[str] = Field(default_factory=list)


class DataSourceImportRequest(BaseModel):
    dataset_name: str = Field(min_length=2, max_length=160)
    table_or_endpoint: str = ""
    query: str = ""
    limit: int = Field(default=5000, ge=1, le=50000)


class DataSourceSummary(ORMModel):
    id: UUID
    workspace_id: UUID
    name: str
    source_type: str
    host: str
    port: int | None
    database_name: str
    username: str
    base_url: str
    config: dict[str, Any]
    status: str
    last_tested_at: str
    last_error: str
    created_at: datetime
    updated_at: datetime


class DatasetVersionSummary(ORMModel):
    id: UUID
    dataset_id: UUID
    version_number: int
    row_count: int
    column_count: int
    columns_metadata: list[dict[str, Any]]
    transformation_steps: list[dict[str, Any]]
    notes: str
    created_at: datetime


class DatasetSummary(ORMModel):
    id: UUID
    workspace_id: UUID
    data_source_id: UUID | None
    name: str
    description: str
    source_format: str
    original_filename: str
    file_size_bytes: int
    row_count: int
    column_count: int
    current_version: int
    columns_metadata: list[dict[str, Any]]
    quality_score: float | None
    created_at: datetime
    updated_at: datetime


class DatasetPreviewResponse(BaseModel):
    dataset: DatasetSummary
    columns: list[dict[str, Any]]
    rows: list[dict[str, Any]]
    total_rows: int
    offset: int
    limit: int


class TransformStep(BaseModel):
    operation: str = Field(
        pattern="^(fill_missing|drop_missing|drop_duplicates|rename_column|cast_type|filter_rows|sort_rows|normalize|encode|drop_column|calculated_column)$"
    )
    params: dict[str, Any] = Field(default_factory=dict)


class DataPrepareRequest(BaseModel):
    steps: list[TransformStep] = Field(min_length=1, max_length=20)
    notes: str = "Data preparation transformation"
    preview_limit: int = Field(default=50, ge=1, le=200)


class DataPreparePreviewResponse(BaseModel):
    before_shape: dict[str, int]
    after_shape: dict[str, int]
    columns: list[dict[str, Any]]
    preview_rows: list[dict[str, Any]]
    applied_steps_summary: list[str]
