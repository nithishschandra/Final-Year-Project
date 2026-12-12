import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_default_workspace, get_workspace_for_user
from app.database.session import get_db
from app.engines.dashboard_generator import auto_generate_dashboard
from app.engines.reporting_engine import generate_report_file
from app.engines.visualization_engine import build_chart_data
from app.models.auth import User
from app.models.bi import Dashboard, DashboardWidget
from app.models.data import Dataset
from app.schemas.bi import (
    DashboardAutoGenerateRequest,
    DashboardCreateRequest,
    DashboardSummary,
    DashboardUpdateRequest,
    DashboardWidgetSummary,
    WidgetCreatePayload,
)
from app.services.dataset_service import load_dataset_dataframe
from app.services.workspace_service import log_activity

router = APIRouter(prefix="/dashboards", tags=["Dashboards"])


def _get_dashboard_for_user(dashboard_id: uuid.UUID, user: User, db: Session) -> Dashboard:
    dash = db.get(Dashboard, dashboard_id)
    if dash is None:
        raise HTTPException(status_code=404, detail="Dashboard not found")
    get_workspace_for_user(dash.workspace_id, user, db)
    return dash


@router.get("", response_model=list[DashboardSummary])
def list_dashboards(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    workspace_id: uuid.UUID | None = None,
) -> list[DashboardSummary]:
    ws = (
        get_workspace_for_user(workspace_id, current_user, db)
        if workspace_id
        else get_default_workspace(current_user, db)
    )
    items = (
        db.query(Dashboard)
        .filter(Dashboard.workspace_id == ws.id)
        .order_by(Dashboard.updated_at.desc())
        .all()
    )
    return [DashboardSummary.model_validate(d) for d in items]


@router.post("", response_model=DashboardSummary, status_code=status.HTTP_201_CREATED)
def create_dashboard(
    payload: DashboardCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummary:
    ws = (
        get_workspace_for_user(payload.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
        if payload.workspace_id
        else get_default_workspace(current_user, db)
    )
    dash = Dashboard(
        workspace_id=ws.id,
        dataset_id=payload.dataset_id,
        created_by=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        summary=payload.summary.strip(),
        is_auto_generated=False,
        global_filters={},
        layout_config={"cols": 12, "row_height": 68},
    )
    db.add(dash)
    db.flush()

    for idx, w in enumerate(payload.widgets):
        db.add(
            DashboardWidget(
                dashboard_id=dash.id,
                dataset_id=w.dataset_id or payload.dataset_id,
                visualization_id=w.visualization_id,
                widget_type=w.widget_type,
                title=w.title,
                chart_type=w.chart_type,
                config=w.config,
                grid_x=w.grid_x,
                grid_y=w.grid_y,
                grid_w=w.grid_w,
                grid_h=w.grid_h,
                sort_order=w.sort_order or idx,
            )
        )
    log_activity(db, ws.id, current_user.id, "dashboard_created", f"Created dashboard '{dash.title}'", "dashboard", str(dash.id))
    db.commit()
    db.refresh(dash)
    return DashboardSummary.model_validate(dash)


@router.post("/auto-generate", response_model=DashboardSummary, status_code=status.HTTP_201_CREATED)
def auto_generate(
    payload: DashboardAutoGenerateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummary:
    ds = db.get(Dataset, payload.dataset_id)
    if ds is None or ds.is_archived:
        raise HTTPException(status_code=404, detail="Dataset not found")
    get_workspace_for_user(
        payload.workspace_id or ds.workspace_id,
        current_user,
        db,
        required_roles={"owner", "admin", "analyst"},
    )
    dash = auto_generate_dashboard(db, ds, current_user, title=payload.title)
    return DashboardSummary.model_validate(dash)


@router.get("/{dashboard_id}", response_model=DashboardSummary)
def get_dashboard(
    dashboard_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummary:
    dash = _get_dashboard_for_user(dashboard_id, current_user, db)
    return DashboardSummary.model_validate(dash)


@router.post("/{dashboard_id}/render")
def render_dashboard_widgets(
    dashboard_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    dash = _get_dashboard_for_user(dashboard_id, current_user, db)
    effective_filters = filters if filters is not None else (dash.global_filters or {})

    # Cache loaded DataFrames per dataset_id within this request
    df_cache: dict[uuid.UUID, Any] = {}
    rendered_widgets: list[dict[str, Any]] = []
    available_filter_columns: list[dict[str, Any]] = []

    if dash.dataset_id:
        base_ds = db.get(Dataset, dash.dataset_id)
        if base_ds:
            base_df = load_dataset_dataframe(base_ds)
            df_cache[base_ds.id] = base_df
            for m in base_ds.columns_metadata or []:
                col_name = m["name"]
                if col_name not in base_df.columns:
                    continue
                if m["semantic_type"] == "datetime":
                    available_filter_columns.append({"name": col_name, "type": "datetime"})
                elif m["semantic_type"] in {"categorical", "geo", "boolean"} and m["unique_count"] <= 30:
                    vals = [str(v) for v in base_df[col_name].dropna().unique()[:30]]
                    available_filter_columns.append({"name": col_name, "type": "categorical", "options": vals})

    for w in dash.widgets:
        target_ds_id = w.dataset_id or dash.dataset_id
        data: dict[str, Any] = {"empty": True}
        if target_ds_id:
            if target_ds_id not in df_cache:
                ds = db.get(Dataset, target_ds_id)
                if ds:
                    df_cache[target_ds_id] = load_dataset_dataframe(ds)
            df = df_cache.get(target_ds_id)
            if df is not None:
                try:
                    data = build_chart_data(df, w.chart_type, w.config, effective_filters)
                except Exception as exc:
                    data = {"empty": True, "error": str(exc)}
        rendered_widgets.append(
            {
                "widget": DashboardWidgetSummary.model_validate(w).model_dump(mode="json"),
                "data": data,
            }
        )

    return {
        "dashboard": DashboardSummary.model_validate(dash).model_dump(mode="json"),
        "rendered_widgets": rendered_widgets,
        "available_filters": available_filter_columns,
    }


@router.put("/{dashboard_id}", response_model=DashboardSummary)
def update_dashboard(
    dashboard_id: uuid.UUID,
    payload: DashboardUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummary:
    dash = _get_dashboard_for_user(dashboard_id, current_user, db)
    get_workspace_for_user(dash.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    if payload.title is not None:
        dash.title = payload.title.strip()
    if payload.description is not None:
        dash.description = payload.description.strip()
    if payload.summary is not None:
        dash.summary = payload.summary.strip()
    if payload.global_filters is not None:
        dash.global_filters = payload.global_filters
    if payload.widgets is not None:
        widget_map = {w.id: w for w in dash.widgets}
        for item in payload.widgets:
            w = widget_map.get(item.id)
            if w:
                w.grid_x = item.grid_x
                w.grid_y = item.grid_y
                w.grid_w = item.grid_w
                w.grid_h = item.grid_h
                if item.title is not None:
                    w.title = item.title
                if item.config is not None:
                    w.config = item.config
    db.commit()
    db.refresh(dash)
    return DashboardSummary.model_validate(dash)


@router.post("/{dashboard_id}/widgets", response_model=DashboardSummary)
def add_widget(
    dashboard_id: uuid.UUID,
    payload: WidgetCreatePayload,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummary:
    dash = _get_dashboard_for_user(dashboard_id, current_user, db)
    get_workspace_for_user(dash.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    max_y = max((w.grid_y + w.grid_h for w in dash.widgets), default=0)
    widget = DashboardWidget(
        dashboard_id=dash.id,
        dataset_id=payload.dataset_id or dash.dataset_id,
        visualization_id=payload.visualization_id,
        widget_type=payload.widget_type,
        title=payload.title,
        chart_type=payload.chart_type,
        config=payload.config,
        grid_x=payload.grid_x,
        grid_y=payload.grid_y if payload.grid_y > 0 else max_y,
        grid_w=payload.grid_w,
        grid_h=payload.grid_h,
        sort_order=len(dash.widgets),
    )
    db.add(widget)
    db.commit()
    db.refresh(dash)
    return DashboardSummary.model_validate(dash)


@router.delete("/{dashboard_id}/widgets/{widget_id}", response_model=DashboardSummary)
def remove_widget(
    dashboard_id: uuid.UUID,
    widget_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummary:
    dash = _get_dashboard_for_user(dashboard_id, current_user, db)
    get_workspace_for_user(dash.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    widget = db.get(DashboardWidget, widget_id)
    if widget and widget.dashboard_id == dash.id:
        db.delete(widget)
        db.commit()
        db.refresh(dash)
    return DashboardSummary.model_validate(dash)


@router.post("/{dashboard_id}/duplicate", response_model=DashboardSummary, status_code=status.HTTP_201_CREATED)
def duplicate_dashboard(
    dashboard_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummary:
    src = _get_dashboard_for_user(dashboard_id, current_user, db)
    get_workspace_for_user(src.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    copy_dash = Dashboard(
        workspace_id=src.workspace_id,
        dataset_id=src.dataset_id,
        created_by=current_user.id,
        title=f"{src.title} (Copy)",
        description=src.description,
        summary=src.summary,
        is_auto_generated=src.is_auto_generated,
        global_filters=dict(src.global_filters or {}),
        layout_config=dict(src.layout_config or {}),
    )
    db.add(copy_dash)
    db.flush()
    for w in src.widgets:
        db.add(
            DashboardWidget(
                dashboard_id=copy_dash.id,
                visualization_id=w.visualization_id,
                dataset_id=w.dataset_id,
                widget_type=w.widget_type,
                title=w.title,
                chart_type=w.chart_type,
                config=dict(w.config or {}),
                grid_x=w.grid_x,
                grid_y=w.grid_y,
                grid_w=w.grid_w,
                grid_h=w.grid_h,
                sort_order=w.sort_order,
            )
        )
    log_activity(db, src.workspace_id, current_user.id, "dashboard_duplicated", f"Duplicated dashboard '{src.title}'", "dashboard", str(copy_dash.id))
    db.commit()
    db.refresh(copy_dash)
    return DashboardSummary.model_validate(copy_dash)


@router.get("/{dashboard_id}/export-pdf")
def export_dashboard_pdf(
    dashboard_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    dash = _get_dashboard_for_user(dashboard_id, current_user, db)
    ws = get_workspace_for_user(dash.workspace_id, current_user, db)
    ds = db.get(Dataset, dash.dataset_id) if dash.dataset_id else None
    report = generate_report_file(
        db=db,
        workspace=ws,
        user=current_user,
        title=f"{dash.title} — Export",
        report_format="pdf",
        report_type="dashboard",
        dataset=ds,
        dashboard=dash,
    )
    return FileResponse(
        path=report.file_path,
        filename=f"{dash.title.replace(' ', '_')}.pdf",
        media_type="application/pdf",
    )


@router.delete("/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dashboard(
    dashboard_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    dash = _get_dashboard_for_user(dashboard_id, current_user, db)
    get_workspace_for_user(dash.workspace_id, current_user, db, required_roles={"owner", "admin", "analyst"})
    title = dash.title
    ws_id = dash.workspace_id
    db.delete(dash)
    log_activity(db, ws_id, current_user.id, "dashboard_deleted", f"Deleted dashboard '{title}'", "dashboard", str(dashboard_id))
    db.commit()
