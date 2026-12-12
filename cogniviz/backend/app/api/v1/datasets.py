import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_default_workspace, get_workspace_for_user
from app.database.session import get_db
from app.engines.insights_engine import generate_dataset_insights
from app.engines.preparation_engine import apply_preparation_steps, preview_preparation
from app.engines.profiling_engine import profile_dataframe
from app.models.auth import User
from app.models.data import Dataset, DatasetVersion
from app.schemas.data import (
    DataPreparePreviewResponse,
    DataPrepareRequest,
    DatasetPreviewResponse,
    DatasetSummary,
    DatasetVersionSummary,
)
from app.services.dataset_service import (
    create_dataset_version_from_df,
    delete_dataset,
    ingest_uploaded_file,
    load_dataset_dataframe,
    preview_dataset,
)
from app.services.workspace_service import log_activity

router = APIRouter(prefix="/datasets", tags=["Datasets"])


def _get_dataset_for_user(dataset_id: uuid.UUID, user: User, db: Session) -> Dataset:
    ds = db.get(Dataset, dataset_id)
    if ds is None or ds.is_archived:
        raise HTTPException(status_code=404, detail="Dataset not found")
    get_workspace_for_user(ds.workspace_id, user, db)
    return ds


@router.get("", response_model=list[DatasetSummary])
def list_datasets(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    workspace_id: uuid.UUID | None = None,
) -> list[DatasetSummary]:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db)
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    items = (
        db.query(Dataset)
        .filter(Dataset.workspace_id == ws.id, Dataset.is_archived.is_(False))
        .order_by(Dataset.updated_at.desc())
        .all()
    )
    return [DatasetSummary.model_validate(d) for d in items]


@router.post("/upload", response_model=DatasetSummary, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    description: str = Form(default=""),
    workspace_id: uuid.UUID | None = Form(default=None),
) -> DatasetSummary:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    ds = await ingest_uploaded_file(db, ws, current_user, file, name=name, description=description)
    return DatasetSummary.model_validate(ds)


@router.get("/{dataset_id}", response_model=DatasetSummary)
def get_dataset(
    dataset_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DatasetSummary:
    ds = _get_dataset_for_user(dataset_id, current_user, db)
    return DatasetSummary.model_validate(ds)


@router.get("/{dataset_id}/preview", response_model=DatasetPreviewResponse)
def get_dataset_preview(
    dataset_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=500),
    search: str = Query(default=""),
    sort_by: str = Query(default=""),
    sort_dir: str = Query(default="asc"),
    version: int | None = Query(default=None),
) -> dict[str, Any]:
    ds = _get_dataset_for_user(dataset_id, current_user, db)
    ver_obj = None
    if version is not None:
        ver_obj = (
            db.query(DatasetVersion)
            .filter(DatasetVersion.dataset_id == ds.id, DatasetVersion.version_number == version)
            .first()
        )
        if ver_obj is None:
            raise HTTPException(status_code=404, detail=f"Version {version} not found")
    return preview_dataset(
        ds, offset=offset, limit=limit, search=search, sort_by=sort_by, sort_dir=sort_dir, version=ver_obj
    )


@router.get("/{dataset_id}/versions", response_model=list[DatasetVersionSummary])
def list_versions(
    dataset_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[DatasetVersionSummary]:
    ds = _get_dataset_for_user(dataset_id, current_user, db)
    return [DatasetVersionSummary.model_validate(v) for v in ds.versions]


@router.post("/{dataset_id}/profile")
def run_profiling(
    dataset_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    force: bool = Query(default=False),
) -> dict[str, Any]:
    ds = _get_dataset_for_user(dataset_id, current_user, db)
    if ds.profile_summary and not force:
        return ds.profile_summary
    df = load_dataset_dataframe(ds)
    profile = profile_dataframe(df)
    ds.profile_summary = profile
    ds.quality_score = profile["overview"]["quality_score"]
    log_activity(
        db,
        ds.workspace_id,
        current_user.id,
        "dataset_profiled",
        f"Profiled '{ds.name}' (Quality Score: {ds.quality_score}%)",
        "dataset",
        str(ds.id),
    )
    db.commit()
    return profile


@router.post("/{dataset_id}/prepare/preview", response_model=DataPreparePreviewResponse)
def prepare_preview(
    dataset_id: uuid.UUID,
    payload: DataPrepareRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    ds = _get_dataset_for_user(dataset_id, current_user, db)
    df = load_dataset_dataframe(ds)
    return preview_preparation(df, payload.steps, preview_limit=payload.preview_limit)


@router.post("/{dataset_id}/prepare/apply", response_model=DatasetSummary)
def prepare_apply(
    dataset_id: uuid.UUID,
    payload: DataPrepareRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DatasetSummary:
    ds = _get_dataset_for_user(dataset_id, current_user, db)
    get_workspace_for_user(ds.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    df = load_dataset_dataframe(ds)
    transformed, _ = apply_preparation_steps(df, payload.steps)
    updated = create_dataset_version_from_df(
        db=db,
        dataset=ds,
        user=current_user,
        df=transformed,
        transformation_steps=[s.model_dump() for s in payload.steps],
        notes=payload.notes,
    )
    return DatasetSummary.model_validate(updated)


@router.get("/{dataset_id}/insights")
def get_insights(
    dataset_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    ds = _get_dataset_for_user(dataset_id, current_user, db)
    df = load_dataset_dataframe(ds)
    return generate_dataset_insights(df, ds.name)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_dataset(
    dataset_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    ds = _get_dataset_for_user(dataset_id, current_user, db)
    get_workspace_for_user(ds.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    delete_dataset(db, ds, current_user)
