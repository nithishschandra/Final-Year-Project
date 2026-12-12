import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_default_workspace, get_workspace_for_user
from app.database.session import get_db
from app.ml.predictive_engine import (
    predict_from_saved_model,
    run_anomaly_detection,
    run_classification,
    run_clustering,
    run_forecasting,
    run_regression,
)
from app.models.analytics import ModelRun
from app.models.auth import User
from app.models.data import Dataset
from app.schemas.bi import MLPredictInputRequest, MLTrainRequest, ModelRunSummary
from app.services.dataset_service import load_dataset_dataframe
from app.services.workspace_service import log_activity

router = APIRouter(prefix="/ml", tags=["Predictive Analytics"])


@router.get("/runs", response_model=list[ModelRunSummary])
def list_model_runs(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    workspace_id: uuid.UUID | None = None,
) -> list[ModelRunSummary]:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db)
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    runs = (
        db.query(ModelRun)
        .filter(ModelRun.workspace_id == ws.id)
        .order_by(ModelRun.created_at.desc())
        .limit(40)
        .all()
    )
    return [ModelRunSummary.model_validate(r) for r in runs]


@router.post("/train", response_model=ModelRunSummary, status_code=status.HTTP_201_CREATED)
def train_model(
    payload: MLTrainRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ModelRunSummary:
    ds = db.get(Dataset, payload.dataset_id)
    if ds is None or ds.is_archived:
        raise HTTPException(status_code=404, detail="Dataset not found")
    ws = get_workspace_for_user(
        payload.workspace_id or ds.workspace_id,
        current_user,
        db,
        required_roles={"owner", "admin", "analyst"},
    )
    df = load_dataset_dataframe(ds)
    run_id = uuid.uuid4()

    if payload.task_type == "regression":
        res = run_regression(
            df, payload.target_column, payload.feature_columns, payload.algorithm, ws.id, run_id
        )
    elif payload.task_type == "classification":
        res = run_classification(
            df, payload.target_column, payload.feature_columns, payload.algorithm, ws.id, run_id
        )
    elif payload.task_type == "clustering":
        res = run_clustering(df, payload.feature_columns, payload.n_clusters)
    elif payload.task_type == "anomaly_detection":
        res = run_anomaly_detection(df, payload.feature_columns, payload.contamination)
    else:
        res = run_forecasting(
            df, payload.target_column, payload.date_column, payload.forecast_periods
        )

    run = ModelRun(
        id=run_id,
        workspace_id=ws.id,
        dataset_id=ds.id,
        created_by=current_user.id,
        task_type=res["task_type"],
        algorithm=res["algorithm"],
        target_column=res["target_column"],
        feature_columns=res["feature_columns"],
        status="completed",
        primary_metric_name=res["primary_metric_name"],
        primary_metric_value=res["primary_metric_value"],
        metrics=res["metrics"],
        predictions_preview=res["predictions_preview"],
        chart_data=res["chart_data"],
        summary=res["summary"],
        artifact_path=res["artifact_path"],
    )
    db.add(run)
    log_activity(
        db,
        ws.id,
        current_user.id,
        "ml_model_trained",
        f"Ran {run.task_type} ({run.algorithm}) on '{ds.name}'",
        "model_run",
        str(run.id),
    )
    db.commit()
    db.refresh(run)
    return ModelRunSummary.model_validate(run)


@router.post("/runs/{run_id}/predict")
def predict_single(
    run_id: uuid.UUID,
    payload: MLPredictInputRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    run = db.get(ModelRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Model run not found")
    get_workspace_for_user(run.workspace_id, current_user, db)
    if not run.artifact_path:
        raise HTTPException(
            status_code=400,
            detail="Interactive single-row prediction is available for regression and classification models",
        )
    return predict_from_saved_model(run.artifact_path, payload.features)


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model_run(
    run_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    run = db.get(ModelRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Model run not found")
    get_workspace_for_user(run.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    if run.artifact_path:
        Path(run.artifact_path).unlink(missing_ok=True)
    db.delete(run)
    db.commit()
