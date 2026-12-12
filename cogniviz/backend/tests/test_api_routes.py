import io
import os
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_all_required_api_routes_registered():
    paths = set(app.openapi()["paths"].keys())
    expected = {
        "/api/v1/health",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/auth/preferences",
        "/api/v1/workspaces",
        "/api/v1/workspaces/overview",
        "/api/v1/data-sources",
        "/api/v1/datasets",
        "/api/v1/datasets/upload",
        "/api/v1/datasets/{dataset_id}/profile",
        "/api/v1/datasets/{dataset_id}/prepare/preview",
        "/api/v1/datasets/{dataset_id}/prepare/apply",
        "/api/v1/datasets/{dataset_id}/insights",
        "/api/v1/visualizations/render",
        "/api/v1/visualizations/recommend/{dataset_id}",
        "/api/v1/dashboards/auto-generate",
        "/api/v1/dashboards/{dashboard_id}/render",
        "/api/v1/dashboards/{dashboard_id}/export-pdf",
        "/api/v1/analytics/query",
        "/api/v1/ml/train",
        "/api/v1/reports/generate",
    }
    missing = expected - paths
    assert not missing, f"Missing expected API routes: {missing}"


def test_protected_routes_require_jwt():
    for path in [
        "/api/v1/auth/me",
        "/api/v1/workspaces",
        "/api/v1/datasets",
        "/api/v1/dashboards",
        "/api/v1/reports",
    ]:
        res = client.get(path)
        assert res.status_code == 401


def _pg_available() -> bool:
    url = os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL") or ""
    if not url:
        return False
    conn_str = url.replace("postgresql+psycopg://", "postgresql://")
    try:
        with psycopg.connect(conn_str, connect_timeout=2) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _pg_available(), reason="PostgreSQL connection not configured in environment")
def test_end_to_end_nine_workflows_against_postgresql():
    email = f"e2e_{uuid.uuid4().hex[:8]}@cogniviz.local"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "E2E Tester", "password": "TestPassword123!"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    ws_id = reg.json()["default_workspace_id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Upload CSV
    csv_data = (
        "order_date,region,category,units,revenue\n"
        "2025-01-05,North,Software,10,1200\n"
        "2025-02-05,South,Hardware,15,3000\n"
        "2025-03-05,East,Software,20,2500\n"
        "2025-04-05,West,Services,12,1800\n"
        "2025-05-05,North,Hardware,25,5000\n"
        "2025-06-05,South,Software,30,3900\n"
        "2025-07-05,East,Services,18,2400\n"
        "2025-08-05,West,Software,22,2900\n"
        "2025-09-05,North,Services,14,1950\n"
        "2025-10-05,South,Hardware,28,5600\n"
        "2025-11-05,East,Software,32,4200\n"
        "2025-12-05,West,Hardware,35,7000\n"
    )
    up = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={"file": ("sales.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        data={"workspace_id": ws_id, "name": "E2E Sales"},
    )
    assert up.status_code == 201
    ds_id = up.json()["id"]

    # Profile + Recommend + Auto-Dashboard + NL + ML + Report
    assert client.post(f"/api/v1/datasets/{ds_id}/profile", headers=headers).status_code == 200
    assert client.get(f"/api/v1/visualizations/recommend/{ds_id}", headers=headers).status_code == 200
    dash = client.post("/api/v1/dashboards/auto-generate", headers=headers, json={"dataset_id": ds_id})
    assert dash.status_code == 201
    dash_id = dash.json()["id"]
    assert client.post(
        "/api/v1/analytics/query",
        headers=headers,
        json={"dataset_id": ds_id, "question": "Which region has the highest sales?"},
    ).status_code == 201
    assert client.post(
        "/api/v1/ml/train",
        headers=headers,
        json={"dataset_id": ds_id, "task_type": "regression", "target_column": "revenue", "feature_columns": ["units", "region"]},
    ).status_code == 201
    rep_pdf = client.post(
        "/api/v1/reports/generate",
        headers=headers,
        json={"dataset_id": ds_id, "dashboard_id": dash_id, "title": "E2E Report", "report_format": "pdf", "report_type": "executive"},
    )
    assert rep_pdf.status_code == 201
    assert client.get(f"/api/v1/reports/{rep_pdf.json()['id']}/download", headers=headers).status_code == 200
