import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_default_workspace, get_workspace_for_user
from app.database.session import get_db
from app.engines.reporting_engine import generate_report_file
from app.models.auth import User
from app.models.bi import Dashboard, Report
from app.models.data import Dataset
from app.schemas.bi import ReportGenerateRequest, ReportSummary

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=list[ReportSummary])
def list_reports(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    workspace_id: uuid.UUID | None = None,
) -> list[ReportSummary]:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db)
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    items = (
        db.query(Report)
        .filter(Report.workspace_id == ws.id)
        .order_by(Report.created_at.desc())
        .all()
    )
    return [ReportSummary.model_validate(r) for r in items]


@router.post("/generate", response_model=ReportSummary, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportGenerateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReportSummary:
    ds = db.get(Dataset, payload.dataset_id) if payload.dataset_id else None
    dash = db.get(Dashboard, payload.dashboard_id) if payload.dashboard_id else None
    if payload.dataset_id and ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    if payload.dashboard_id and dash is None:
        raise HTTPException(status_code=404, detail="Dashboard not found")

    target_ws_id = payload.workspace_id or (ds.workspace_id if ds else dash.workspace_id if dash else None)
    ws = (
        get_workspace_for_user(target_ws_id, current_user, db, required_roles={"owner", "admin", "analyst"})
        if target_ws_id
        else get_default_workspace(current_user, db)
    )

    if ds is None and dash and dash.dataset_id:
        ds = db.get(Dataset, dash.dataset_id)

    report = generate_report_file(
        db=db,
        workspace=ws,
        user=current_user,
        title=payload.title,
        report_format=payload.report_format,
        report_type=payload.report_type,
        dataset=ds,
        dashboard=dash,
    )
    return ReportSummary.model_validate(report)


@router.get("/{report_id}/download")
def download_report(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    get_workspace_for_user(report.workspace_id, current_user, db)
    path = Path(report.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file missing from storage")
    media_type = (
        "application/pdf"
        if report.report_format == "pdf"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    safe_name = report.title.replace(" ", "_")
    return FileResponse(
        path=str(path),
        filename=f"{safe_name}.{report.report_format}",
        media_type=media_type,
    )


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    get_workspace_for_user(report.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    Path(report.file_path).unlink(missing_ok=True)
    db.delete(report)
    db.commit()
