import json
import re
import time
from datetime import datetime, timezone
from typing import Any

import httpx
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret, encrypt_secret
from app.models.auth import User
from app.models.data import DataSource, Dataset
from app.models.workspace import Workspace
from app.schemas.data import (
    DataSourceCreateRequest,
    DataSourceImportRequest,
    DataSourceTestResponse,
)
from app.services.dataset_service import save_dataframe_as_dataset
from app.services.workspace_service import log_activity

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|grant|revoke|replace|merge|exec|execute|call|attach|copy|pragma|vacuum)\b",
    re.IGNORECASE,
)


def validate_readonly_sql(sql: str) -> str:
    """Strictly validate that an external SQL query is a single read-only SELECT/WITH statement."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="SQL query cannot be empty"
        )
    if ";" in cleaned or "--" in cleaned or "/*" in cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Multiple statements or SQL comments are not permitted",
        )
    lowered = cleaned.lower()
    if not (lowered.startswith("select ") or lowered.startswith("with ")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only read-only SELECT queries are permitted",
        )
    if FORBIDDEN_SQL_PATTERN.search(cleaned):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query contains forbidden write or administrative SQL keywords",
        )
    return cleaned


def _build_sqlalchemy_url(source: DataSource) -> str:
    secret_payload = _load_credentials(source)
    password = secret_payload.get("password", "")
    if source.source_type == "postgresql":
        port = source.port or 5432
        return f"postgresql+psycopg://{source.username}:{password}@{source.host}:{port}/{source.database_name}"
    if source.source_type == "mysql":
        port = source.port or 3306
        return f"mysql+pymysql://{source.username}:{password}@{source.host}:{port}/{source.database_name}"
    if source.source_type == "mssql":
        port = source.port or 1433
        driver = source.config.get("driver", "ODBC Driver 17 for SQL Server").replace(" ", "+")
        return f"mssql+pyodbc://{source.username}:{password}@{source.host}:{port}/{source.database_name}?driver={driver}"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported SQL connection type: {source.source_type}",
    )


def _load_credentials(source: DataSource) -> dict[str, str]:
    raw = decrypt_secret(source.encrypted_credentials)
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def create_data_source(
    db: Session, workspace: Workspace, user: User, payload: DataSourceCreateRequest
) -> DataSource:
    creds = {}
    if payload.password:
        creds["password"] = payload.password
    if payload.api_key:
        creds["api_key"] = payload.api_key

    source = DataSource(
        workspace_id=workspace.id,
        created_by=user.id,
        name=payload.name.strip(),
        source_type=payload.source_type,
        host=payload.host.strip(),
        port=payload.port,
        database_name=payload.database_name.strip(),
        username=payload.username.strip(),
        encrypted_credentials=encrypt_secret(json.dumps(creds)) if creds else "",
        base_url=payload.base_url.strip(),
        config=payload.config,
        status="configured",
    )
    db.add(source)
    db.flush()
    log_activity(
        db,
        workspace.id,
        user.id,
        "data_source_created",
        f"Configured {source.source_type} data source '{source.name}'",
        entity_type="data_source",
        entity_id=str(source.id),
    )
    db.commit()
    db.refresh(source)
    return source


def test_data_source_connection(db: Session, source: DataSource) -> DataSourceTestResponse:
    started = time.perf_counter()
    now_iso = datetime.now(timezone.utc).isoformat()
    source.last_tested_at = now_iso

    if source.source_type in {"csv", "excel"}:
        source.status = "connected"
        source.last_error = ""
        db.commit()
        return DataSourceTestResponse(
            success=True,
            status="connected",
            message="File ingestion source is ready",
            latency_ms=1.0,
        )

    if source.source_type == "rest_api":
        if not source.base_url.startswith(("http://", "https://")):
            source.status = "error"
            source.last_error = "Invalid REST API URL"
            db.commit()
            return DataSourceTestResponse(
                success=False,
                status="error",
                message="Base URL must start with http:// or https://",
            )
        creds = _load_credentials(source)
        headers = dict(source.config.get("headers") or {})
        if creds.get("api_key"):
            header_name = source.config.get("auth_header", "Authorization")
            prefix = source.config.get("auth_prefix", "Bearer ")
            headers[header_name] = f"{prefix}{creds['api_key']}"
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(source.base_url, headers=headers)
            latency = round((time.perf_counter() - started) * 1000, 2)
            if resp.status_code < 400:
                source.status = "connected"
                source.last_error = ""
                db.commit()
                return DataSourceTestResponse(
                    success=True,
                    status="connected",
                    message=f"HTTP {resp.status_code} OK",
                    latency_ms=latency,
                )
            source.status = "error"
            source.last_error = f"HTTP {resp.status_code}"
            db.commit()
            return DataSourceTestResponse(
                success=False,
                status="error",
                message=f"Endpoint returned HTTP {resp.status_code}",
                latency_ms=latency,
            )
        except Exception as exc:
            source.status = "error"
            source.last_error = str(exc)
            db.commit()
            return DataSourceTestResponse(
                success=False, status="error", message=str(exc)
            )

    # SQL data sources
    try:
        url = _build_sqlalchemy_url(source)
        engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                tables = inspect(conn).get_table_names()[:25]
        finally:
            engine.dispose()
        latency = round((time.perf_counter() - started) * 1000, 2)
        source.status = "connected"
        source.last_error = ""
        db.commit()
        return DataSourceTestResponse(
            success=True,
            status="connected",
            message=f"Connected successfully ({len(tables)} tables discovered)",
            latency_ms=latency,
            sample_tables=tables,
        )
    except Exception as exc:
        source.status = "error"
        source.last_error = str(exc)[:500]
        db.commit()
        return DataSourceTestResponse(
            success=False, status="error", message=str(exc)
        )


def import_from_data_source(
    db: Session,
    workspace: Workspace,
    user: User,
    source: DataSource,
    payload: DataSourceImportRequest,
) -> Dataset:
    if source.source_type == "rest_api":
        endpoint = payload.table_or_endpoint.strip()
        target_url = (
            endpoint
            if endpoint.startswith(("http://", "https://"))
            else f"{source.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
            if endpoint
            else source.base_url
        )
        creds = _load_credentials(source)
        headers = dict(source.config.get("headers") or {})
        if creds.get("api_key"):
            header_name = source.config.get("auth_header", "Authorization")
            prefix = source.config.get("auth_prefix", "Bearer ")
            headers[header_name] = f"{prefix}{creds['api_key']}"
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(target_url, headers=headers)
                resp.raise_for_status()
                body = resp.json()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"REST API import failed: {exc}",
            ) from exc

        records = body
        if isinstance(body, dict):
            for key in ("data", "results", "items", "records", "rows"):
                if isinstance(body.get(key), list):
                    records = body[key]
                    break
            else:
                records = [body]
        if not isinstance(records, list):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="REST endpoint did not return a JSON array or tabular object",
            )
        df = pd.json_normalize(records[: payload.limit])
        return save_dataframe_as_dataset(
            db=db,
            workspace=workspace,
            user=user,
            df=df,
            name=payload.dataset_name,
            description=f"Imported from REST API '{source.name}'",
            source_format="rest_api",
            original_filename=f"{payload.dataset_name}.json",
            data_source_id=source.id,
        )

    if source.source_type in {"postgresql", "mysql", "mssql"}:
        if payload.query.strip():
            sql = validate_readonly_sql(payload.query)
        elif payload.table_or_endpoint.strip():
            table_name = payload.table_or_endpoint.strip()
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_.]*$", table_name):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid table identifier",
                )
            sql = f"SELECT * FROM {table_name}"
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Specify either a table name or a read-only SELECT query",
            )

        url = _build_sqlalchemy_url(source)
        engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 8})
        try:
            with engine.connect() as conn:
                # Enforce read-only transaction when supported by backend
                if source.source_type == "postgresql":
                    conn.execute(text("SET TRANSACTION READ ONLY"))
                result = conn.execute(text(sql))
                rows = result.fetchmany(payload.limit)
                df = pd.DataFrame(rows, columns=list(result.keys()))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Database import failed: {exc}",
            ) from exc
        finally:
            engine.dispose()

        return save_dataframe_as_dataset(
            db=db,
            workspace=workspace,
            user=user,
            df=df,
            name=payload.dataset_name,
            description=f"Imported from {source.source_type} '{source.name}'",
            source_format=source.source_type,
            original_filename=f"{payload.dataset_name}.csv",
            data_source_id=source.id,
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Use dataset file upload endpoint for CSV/Excel sources",
    )
