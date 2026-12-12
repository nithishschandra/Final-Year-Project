import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_default_workspace, get_workspace_for_user
from app.database.session import get_db
from app.engines.nl_analytics_engine import execute_nl_analytics
from app.models.analytics import AnalyticsQuery
from app.models.auth import User, UserPreference
from app.models.data import Dataset
from app.schemas.bi import NLQueryRequest, NLQueryResponse
from app.services.dataset_service import load_dataset_dataframe
from app.services.workspace_service import log_activity

router = APIRouter(prefix="/analytics", tags=["Natural Language Analytics"])


@router.post("/query", response_model=NLQueryResponse, status_code=status.HTTP_201_CREATED)
def run_nl_query(
    payload: NLQueryRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> NLQueryResponse:
    ds = db.get(Dataset, payload.dataset_id)
    if ds is None or ds.is_archived:
        raise HTTPException(status_code=404, detail="Dataset not found")
    ws = get_workspace_for_user(payload.workspace_id or ds.workspace_id, current_user, db)
    prefs = db.query(UserPreference).filter(UserPreference.user_id == current_user.id).first()

    df = load_dataset_dataframe(ds)
    res = execute_nl_analytics(
        df=df,
        question=payload.question,
        dataset_name=ds.name,
        columns_meta=ds.columns_metadata,
        prefs=prefs,
    )

    record = AnalyticsQuery(
        workspace_id=ws.id,
        dataset_id=ds.id,
        user_id=current_user.id,
        question=payload.question.strip(),
        intent=res["intent"],
        provider_used=res["provider_used"],
        query_plan=res["query_plan"],
        answer_summary=res["answer_summary"],
        result_payload=res["result_payload"],
        chart_spec=res["chart_spec"],
    )
    db.add(record)
    db.flush()
    log_activity(
        db,
        ws.id,
        current_user.id,
        "nl_query_executed",
        f"Asked: '{payload.question[:80]}'",
        "analytics_query",
        str(record.id),
    )
    db.commit()
    db.refresh(record)
    return NLQueryResponse.model_validate(record, from_attributes=True)


@router.get("/history", response_model=list[NLQueryResponse])
def list_nl_history(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    workspace_id: uuid.UUID | None = None,
    dataset_id: uuid.UUID | None = None,
) -> list[NLQueryResponse]:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db)
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    query = db.query(AnalyticsQuery).filter(AnalyticsQuery.workspace_id == ws.id)
    if dataset_id:
        query = query.filter(AnalyticsQuery.dataset_id == dataset_id)
    items = query.order_by(AnalyticsQuery.created_at.desc()).limit(40).all()
    return [NLQueryResponse.model_validate(item, from_attributes=True) for item in items]
