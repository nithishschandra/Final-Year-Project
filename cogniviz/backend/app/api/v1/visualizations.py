import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_default_workspace, get_workspace_for_user
from app.database.session import get_db
from app.engines.visualization_engine import build_chart_data, recommend_charts
from app.models.auth import User
from app.models.bi import Visualization
from app.models.data import Dataset
from app.schemas.bi import (
    ChartRecommendation,
    VisualizationCreateRequest,
    VisualizationRenderRequest,
    VisualizationSummary,
)
from app.services.dataset_service import load_dataset_dataframe
from app.services.workspace_service import log_activity

router = APIRouter(prefix="/visualizations", tags=["Visualizations"])


@router.get("", response_model=list[VisualizationSummary])
def list_visualizations(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    workspace_id: uuid.UUID | None = None,
) -> list[VisualizationSummary]:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db)
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    items = (
        db.query(Visualization)
        .filter(Visualization.workspace_id == ws.id)
        .order_by(Visualization.updated_at.desc())
        .all()
    )
    return [VisualizationSummary.model_validate(v) for v in items]


@router.post("/render")
def render_chart(
    payload: VisualizationRenderRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    ds = db.get(Dataset, payload.dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    get_workspace_for_user(ds.workspace_id, current_user, db)
    df = load_dataset_dataframe(ds)
    return build_chart_data(df, payload.chart_type, payload.config)


@router.get("/recommend/{dataset_id}", response_model=list[ChartRecommendation])
def get_recommendations(
    dataset_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ChartRecommendation]:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    get_workspace_for_user(ds.workspace_id, current_user, db)
    df = load_dataset_dataframe(ds)
    return recommend_charts(df, ds.columns_metadata)


@router.post("", response_model=VisualizationSummary, status_code=status.HTTP_201_CREATED)
def create_visualization(
    payload: VisualizationCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> VisualizationSummary:
    ds = db.get(Dataset, payload.dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    ws = get_workspace_for_user(
        payload.workspace_id or ds.workspace_id,
        current_user,
        db,
        required_roles={"owner", "admin", "analyst"},
    )
    viz = Visualization(
        workspace_id=ws.id,
        dataset_id=ds.id,
        created_by=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        chart_type=payload.chart_type,
        config=payload.config.model_dump(),
        is_recommended=payload.is_recommended,
    )
    db.add(viz)
    db.flush()
    log_activity(
        db,
        ws.id,
        current_user.id,
        "visualization_created",
        f"Saved {viz.chart_type} chart '{viz.title}'",
        "visualization",
        str(viz.id),
    )
    db.commit()
    db.refresh(viz)
    return VisualizationSummary.model_validate(viz)


@router.delete("/{viz_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_visualization(
    viz_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    viz = db.get(Visualization, viz_id)
    if viz is None:
        raise HTTPException(status_code=404, detail="Visualization not found")
    get_workspace_for_user(viz.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    db.delete(viz)
    db.commit()
