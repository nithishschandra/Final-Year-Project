from pathlib import Path
import uuid

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from app.core.security import (
    create_access_token,
    decode_access_token,
    decrypt_secret,
    encrypt_secret,
    hash_password,
    verify_password,
)
from app.engines.insights_engine import generate_dataset_insights
from app.engines.nl_analytics_engine import execute_nl_analytics
from app.engines.preparation_engine import apply_preparation_steps, preview_preparation
from app.engines.profiling_engine import profile_dataframe
from app.engines.visualization_engine import build_chart_data, recommend_charts
from app.ml.predictive_engine import (
    predict_from_saved_model,
    run_anomaly_detection,
    run_classification,
    run_clustering,
    run_forecasting,
    run_regression,
)
from app.schemas.bi import ChartConfig
from app.schemas.data import TransformStep
from app.services.data_source_service import validate_readonly_sql


def _sample_sales_df() -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.date_range("2025-01-01", periods=60, freq="7D")
    regions = ["North", "South", "East", "West"]
    categories = ["Software", "Hardware", "Services"]
    rows = []
    for i, dt in enumerate(dates):
        region = regions[i % 4]
        cat = categories[i % 3]
        units = int(10 + (i % 15) + rng.integers(1, 8))
        price = 120.0 if cat == "Software" else 250.0 if cat == "Hardware" else 90.0
        revenue = round(units * price + i * 15.0 + float(rng.normal(0, 40)), 2)
        cost = round(revenue * 0.55, 2)
        churned = "Yes" if (i % 5 == 0) else "No"
        rows.append(
            {
                "order_date": dt,
                "region": region,
                "category": cat,
                "units": units,
                "revenue": revenue,
                "cost": cost,
                "churned": churned,
            }
        )
    df = pd.DataFrame(rows)
    df.loc[3, "revenue"] = np.nan
    df.loc[55, "revenue"] = 45000.0  # intentional outlier
    return df


def test_security_hashing_jwt_and_fernet():
    hashed = hash_password("StrongPass123!")
    assert verify_password("StrongPass123!", hashed)
    assert not verify_password("WrongPass", hashed)

    token = create_access_token("user-123", {"email": "a@b.com"})
    decoded = decode_access_token(token)
    assert decoded is not None and decoded["sub"] == "user-123"

    cipher = encrypt_secret("my-db-secret")
    assert cipher != "my-db-secret"
    assert decrypt_secret(cipher) == "my-db-secret"


def test_readonly_sql_validator():
    assert validate_readonly_sql("SELECT id, name FROM sales;") == "SELECT id, name FROM sales"
    for bad in [
        "DROP TABLE users",
        "DELETE FROM orders",
        "SELECT * FROM users; DROP TABLE users",
        "SELECT * FROM users -- comment",
        "INSERT INTO t VALUES (1)",
    ]:
        with pytest.raises(HTTPException):
            validate_readonly_sql(bad)


def test_profiling_and_insights():
    df = _sample_sales_df()
    prof = profile_dataframe(df)
    assert prof["overview"]["row_count"] == 60
    assert prof["overview"]["missing_cells"] >= 1
    assert prof["overview"]["total_outliers"] >= 1
    assert 0 <= prof["overview"]["quality_score"] <= 100

    insights = generate_dataset_insights(df, "Sales")
    assert "Sales" in insights["executive_summary"]
    assert len(insights["findings"]) >= 3
    assert len(insights["recommendations"]) >= 1


def test_data_preparation_pipeline():
    df = _sample_sales_df()
    steps = [
        TransformStep(operation="fill_missing", params={"column": "revenue", "strategy": "median"}),
        TransformStep(operation="calculated_column", params={"new_column": "profit", "expression": "revenue - cost"}),
        TransformStep(operation="normalize", params={"column": "units", "method": "minmax"}),
    ]
    prev = preview_preparation(df, steps)
    assert prev["after_shape"]["columns"] == prev["before_shape"]["columns"] + 1
    cleaned, summaries = apply_preparation_steps(df, steps)
    assert int(cleaned["revenue"].isna().sum()) == 0
    assert "profit" in cleaned.columns
    assert len(summaries) == 3


def test_visualizations_and_recommendations():
    df = _sample_sales_df().dropna()
    recs = recommend_charts(df)
    assert len(recs) >= 3
    for chart_type in ["bar", "line", "area", "pie", "doughnut", "scatter", "histogram", "heatmap", "box", "kpi"]:
        cfg = ChartConfig(x_column="region" if chart_type not in {"scatter", "histogram"} else "units", y_column="revenue")
        res = build_chart_data(df, chart_type, cfg)
        assert not res.get("empty")


def test_nl_analytics_all_intents():
    df = _sample_sales_df().dropna()
    for q in [
        "Show monthly revenue trends.",
        "Which region has the highest sales?",
        "Find the top five categories.",
        "Identify unusual patterns.",
        "Predict next month's sales.",
    ]:
        out = execute_nl_analytics(df, q, "Sales")
        assert out["provider_used"] == "deterministic"
        assert out["answer_summary"]


def test_predictive_ml_all_five_tasks(tmp_path):
    df = _sample_sales_df().dropna()
    ws_id = uuid.uuid4()

    reg = run_regression(df, "revenue", ["units", "cost", "category"], "random_forest", ws_id, uuid.uuid4())
    assert reg["primary_metric_name"] == "R2"
    pred = predict_from_saved_model(reg["artifact_path"], {"units": 20, "cost": 1500, "category": "Software"})
    assert pred["prediction"] is not None
    Path(reg["artifact_path"]).unlink(missing_ok=True)

    clf = run_classification(df, "churned", ["units", "revenue", "region"], "auto", ws_id, uuid.uuid4())
    assert clf["primary_metric_name"] == "Accuracy"
    Path(clf["artifact_path"]).unlink(missing_ok=True)

    clu = run_clustering(df, ["units", "revenue", "cost"], 3)
    assert clu["metrics"]["n_clusters"] == 3

    anom = run_anomaly_detection(df, ["units", "revenue", "cost"], 0.08)
    assert anom["metrics"]["anomaly_count"] >= 1

    fc = run_forecasting(df, "revenue", "order_date", 4)
    assert len(fc["predictions_preview"]) == 4


def test_pdf_and_excel_report_writers(tmp_path):
    from app.engines.reporting_engine import _write_excel_report, _write_pdf_report

    df = _sample_sales_df().dropna()
    prof = profile_dataframe(df)
    insights = generate_dataset_insights(df, "Sales")

    pdf_path = tmp_path / "report.pdf"
    _write_pdf_report(
        out_path=pdf_path,
        title="Cogniviz Executive Report",
        workspace_name="Test Workspace",
        author="QA Analyst",
        executive_summary=insights["executive_summary"],
        dataset=None,
        profile=prof,
        insights=insights,
        widget_snapshots=[],
        df=df,
    )
    assert pdf_path.exists() and pdf_path.stat().st_size > 500

    xlsx_path = tmp_path / "report.xlsx"
    _write_excel_report(
        out_path=xlsx_path,
        title="Cogniviz Executive Report",
        workspace_name="Test Workspace",
        executive_summary=insights["executive_summary"],
        dataset=None,
        profile=prof,
        insights=insights,
        widget_snapshots=[],
        df=df,
    )
    assert xlsx_path.exists() and xlsx_path.stat().st_size > 1000
