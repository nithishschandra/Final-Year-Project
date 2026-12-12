import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.engines.insights_engine import generate_dataset_insights
from app.engines.profiling_engine import profile_dataframe
from app.engines.visualization_engine import build_chart_data
from app.models.auth import User
from app.models.bi import Dashboard, Report
from app.models.data import Dataset
from app.models.workspace import Workspace
from app.services.dataset_service import _json_safe, load_dataset_dataframe
from app.services.workspace_service import log_activity


def generate_report_file(
    db: Session,
    workspace: Workspace,
    user: User,
    title: str,
    report_format: str,
    report_type: str,
    dataset: Dataset | None = None,
    dashboard: Dashboard | None = None,
) -> Report:
    settings = get_settings()
    report_dir = settings.resolved_storage_dir / "reports" / str(workspace.id)
    report_dir.mkdir(parents=True, exist_ok=True)
    report_id = uuid.uuid4()
    ext = "pdf" if report_format == "pdf" else "xlsx"
    out_path = report_dir / f"{report_id}.{ext}"

    # Gather real analytical payload
    df = load_dataset_dataframe(dataset) if dataset else None
    insights = (
        generate_dataset_insights(df, dataset.name)
        if df is not None and dataset is not None
        else None
    )
    profile = profile_dataframe(df) if df is not None else None

    summary_lines: list[str] = []
    if insights:
        summary_lines.append(insights["executive_summary"])
    if dashboard and dashboard.summary:
        summary_lines.append(dashboard.summary)
    if not summary_lines:
        summary_lines.append(
            f"Cogniviz BI Report generated for workspace '{workspace.name}' on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}."
        )
    executive_summary = " ".join(summary_lines)

    widget_snapshots: list[dict[str, Any]] = []
    if dashboard:
        for w in dashboard.widgets:
            w_ds = db.get(Dataset, w.dataset_id) if w.dataset_id else dataset
            w_df = load_dataset_dataframe(w_ds) if w_ds else df
            if w_df is not None:
                try:
                    data = build_chart_data(w_df, w.chart_type, w.config, dashboard.global_filters)
                    widget_snapshots.append({"title": w.title, "chart_type": w.chart_type, "data": data})
                except Exception:
                    pass

    if report_format == "pdf":
        _write_pdf_report(
            out_path=out_path,
            title=title,
            workspace_name=workspace.name,
            author=user.full_name,
            executive_summary=executive_summary,
            dataset=dataset,
            profile=profile,
            insights=insights,
            widget_snapshots=widget_snapshots,
            df=df,
        )
    else:
        _write_excel_report(
            out_path=out_path,
            title=title,
            workspace_name=workspace.name,
            executive_summary=executive_summary,
            dataset=dataset,
            profile=profile,
            insights=insights,
            widget_snapshots=widget_snapshots,
            df=df,
        )

    size_bytes = int(out_path.stat().st_size)
    report = Report(
        id=report_id,
        workspace_id=workspace.id,
        dataset_id=dataset.id if dataset else None,
        dashboard_id=dashboard.id if dashboard else None,
        created_by=user.id,
        title=title.strip(),
        report_format=report_format,
        report_type=report_type,
        file_path=str(out_path),
        file_size_bytes=size_bytes,
        executive_summary=executive_summary,
        report_metadata={
            "dataset_name": dataset.name if dataset else None,
            "dashboard_title": dashboard.title if dashboard else None,
            "generated_by": user.full_name,
            "widget_count": len(widget_snapshots),
        },
    )
    db.add(report)
    log_activity(
        db,
        workspace.id,
        user.id,
        "report_generated",
        f"Generated {report_format.upper()} report '{report.title}'",
        entity_type="report",
        entity_id=str(report.id),
    )
    db.commit()
    db.refresh(report)
    return report


def _write_pdf_report(
    out_path: Path,
    title: str,
    workspace_name: str,
    author: str,
    executive_summary: str,
    dataset: Dataset | None,
    profile: dict[str, Any] | None,
    insights: dict[str, Any] | None,
    widget_snapshots: list[dict[str, Any]],
    df: Any,
) -> None:
    doc = SimpleDocTemplate(str(out_path), pagesize=letter, topMargin=0.7 * inch, bottomMargin=0.7 * inch)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], textColor=colors.HexColor("#1e293b"), fontSize=18, spaceAfter=8)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=colors.HexColor("#334155"), fontSize=13, spaceBefore=12, spaceAfter=6)
    body = styles["BodyText"]

    story: list[Any] = [
        Paragraph(title, h1),
        Paragraph(
            f"<b>Workspace:</b> {workspace_name} &nbsp;|&nbsp; <b>Prepared by:</b> {author} &nbsp;|&nbsp; "
            f"<b>Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            body,
        ),
        Spacer(1, 10),
        Paragraph("Executive Summary", h2),
        Paragraph(executive_summary, body),
    ]

    if dataset and profile:
        ov = profile["overview"]
        story.append(Paragraph(f"Dataset Overview: {dataset.name}", h2))
        ov_table = Table(
            [
                ["Rows", f"{ov['row_count']:,}", "Columns", str(ov["column_count"])],
                ["Quality Score", f"{ov['quality_score']}%", "Missing Cells", f"{ov['missing_cells']} ({ov['missing_pct']}%)"],
                ["Duplicate Rows", str(ov["duplicate_rows"]), "Outliers Detected", str(ov["total_outliers"])],
            ],
            colWidths=[1.5 * inch, 1.8 * inch, 1.5 * inch, 1.8 * inch],
        )
        ov_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(ov_table)

    if widget_snapshots:
        story.append(Paragraph("Dashboard KPIs & Chart Summaries", h2))
        rows = [["Widget", "Type", "Key Result"]]
        for w in widget_snapshots[:12]:
            data = w["data"]
            if w["chart_type"] == "kpi":
                res = f"{data.get('formatted_value', '')} ({data.get('label', '')})"
            elif data.get("rows"):
                top = data["rows"][:3]
                res = ", ".join(f"{r['label']}: {r['value']:,.2f}" for r in top)
            else:
                res = f"{len(data.get('categories', []))} data points"
            rows.append([w["title"][:40], w["chart_type"], res[:70]])
        wt = Table(rows, colWidths=[2.3 * inch, 0.9 * inch, 3.4 * inch])
        wt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(wt)

    if insights and insights.get("findings"):
        story.append(Paragraph("Key Analytical Findings", h2))
        for f in insights["findings"][:8]:
            story.append(Paragraph(f"• <b>{f['title']}</b>: {f['detail']}", body))
        if insights.get("recommendations"):
            story.append(Paragraph("Recommendations", h2))
            for rec in insights["recommendations"][:6]:
                story.append(Paragraph(f"• {rec}", body))

    if df is not None and not df.empty:
        story.append(Paragraph("Sample Data Preview (Top 10 Rows)", h2))
        cols = [str(c) for c in df.columns[:6]]
        table_data = [cols]
        for rec in df[df.columns[:6]].head(10).to_dict(orient="records"):
            table_data.append([str(_json_safe(rec[c]))[:18] for c in df.columns[:6]])
        dt_table = Table(table_data)
        dt_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(dt_table)

    doc.build(story)


def _write_excel_report(
    out_path: Path,
    title: str,
    workspace_name: str,
    executive_summary: str,
    dataset: Dataset | None,
    profile: dict[str, Any] | None,
    insights: dict[str, Any] | None,
    widget_snapshots: list[dict[str, Any]],
    df: Any,
) -> None:
    wb = openpyxl.Workbook()
    ws_sum = wb.active
    ws_sum.title = "Executive Summary"

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws_sum.append(["Cogniviz BI Report", title])
    ws_sum.append(["Workspace", workspace_name])
    ws_sum.append(["Generated At", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")])
    ws_sum.append(["Executive Summary", executive_summary])
    ws_sum.append([])

    if profile:
        ov = profile["overview"]
        ws_sum.append(["Dataset Overview", dataset.name if dataset else ""])
        ws_sum.append(["Rows", ov["row_count"], "Columns", ov["column_count"]])
        ws_sum.append(["Quality Score", ov["quality_score"], "Missing Cells", ov["missing_cells"]])
        ws_sum.append(["Duplicate Rows", ov["duplicate_rows"], "Outliers", ov["total_outliers"]])
        ws_sum.append([])

    if insights and insights.get("findings"):
        ws_sum.append(["Category", "Finding", "Detail"])
        for cell in ws_sum[ws_sum.max_row]:
            cell.fill = header_fill
            cell.font = header_font
        for f in insights["findings"]:
            ws_sum.append([f["category"], f["title"], f["detail"]])

    if profile and profile.get("columns"):
        ws_prof = wb.create_sheet("Column Profile")
        ws_prof.append(["Column", "Semantic Type", "Dtype", "Missing", "Missing %", "Unique", "Mean", "Median", "Outliers"])
        for cell in ws_prof[1]:
            cell.fill = header_fill
            cell.font = header_font
        for c in profile["columns"]:
            stats = c.get("stats", {})
            out = c.get("outliers", {})
            ws_prof.append(
                [
                    c["name"],
                    c["semantic_type"],
                    c["dtype"],
                    c["missing_count"],
                    c["missing_pct"],
                    c["unique_count"],
                    stats.get("mean"),
                    stats.get("median"),
                    out.get("count", 0),
                ]
            )

    if widget_snapshots:
        ws_dash = wb.create_sheet("Dashboard Widgets")
        ws_dash.append(["Widget", "Chart Type", "Summary"])
        for cell in ws_dash[1]:
            cell.fill = header_fill
            cell.font = header_font
        for w in widget_snapshots:
            d = w["data"]
            val = d.get("formatted_value") if w["chart_type"] == "kpi" else str(d.get("rows", [])[:5])
            ws_dash.append([w["title"], w["chart_type"], str(val)])

    if df is not None and not df.empty:
        ws_data = wb.create_sheet("Dataset Sample")
        ws_data.append([str(c) for c in df.columns])
        for cell in ws_data[1]:
            cell.fill = header_fill
            cell.font = header_font
        for rec in df.head(500).to_dict(orient="records"):
            ws_data.append([_json_safe(rec[c]) for c in df.columns])

    wb.save(out_path)
