import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_default_workspace, get_workspace_for_user
from app.database.session import get_db
from app.models.auth import User
from app.models.data import DataSource
from app.schemas.data import (
    DataSourceCreateRequest,
    DataSourceImportRequest,
    DataSourceSummary,
    DataSourceTestResponse,
    DatasetSummary,
)
from app.services.data_source_service import (
    create_data_source,
    import_from_data_source,
    test_data_source_connection,
)
from app.services.workspace_service import log_activity

router = APIRouter(prefix="/data-sources", tags=["Data Sources"])


@router.get("", response_model=list[DataSourceSummary])
def list_data_sources(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    workspace_id: uuid.UUID | None = None,
) -> list[DataSourceSummary]:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db)
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    items = (
        db.query(DataSource)
        .filter(DataSource.workspace_id == ws.id)
        .order_by(DataSource.created_at.desc())
        .all()
    )
    return [DataSourceSummary.model_validate(item) for item in items]


@router.post("", response_model=DataSourceSummary, status_code=status.HTTP_201_CREATED)
def create_source(
    payload: DataSourceCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DataSourceSummary:
    ws = (
        get_workspace_for_user(payload.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
        if payload.workspace_id
        else get_default_workspace(current_user, db)
    )
    source = create_data_source(db, ws, current_user, payload)
    return DataSourceSummary.model_validate(source)


@router.post("/{source_id}/test", response_model=DataSourceTestResponse)
def test_source(
    source_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DataSourceTestResponse:
    source = db.get(DataSource, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Data source not found")
    get_workspace_for_user(source.workspace_id, current_user, db)
    return test_data_source_connection(db, source)


@router.post("/{source_id}/import", response_model=DatasetSummary, status_code=status.HTTP_201_CREATED)
def import_source(
    source_id: uuid.UUID,
    payload: DataSourceImportRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DatasetSummary:
    source = db.get(DataSource, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Data source not found")
    ws = get_workspace_for_user(source.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    dataset = import_from_data_source(db, ws, current_user, source, payload)
    return DatasetSummary.model_validate(dataset)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(
    source_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    source = db.get(DataSource, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Data source not found")
    ws = get_workspace_for_user(source.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    name = source.name
    db.delete(source)
    log_activity(db, ws.id, current_user.id, "data_source_deleted", f"Deleted data source '{name}'", "data_source", str(source_id))
    db.commit()
