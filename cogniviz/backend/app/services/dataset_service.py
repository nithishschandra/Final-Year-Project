import io
import json
import re
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.auth import User
from app.models.data import Dataset, DatasetVersion
from app.models.workspace import Workspace
from app.services.workspace_service import log_activity

ALLOWED_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xls"}
GEO_COLUMN_HINTS = {
    "country",
    "state",
    "province",
    "region",
    "city",
    "territory",
    "nation",
    "continent",
    "latitude",
    "longitude",
    "lat",
    "lon",
    "lng",
}


def detect_column_metadata(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Inspect each column and classify semantic BI type and summary attributes."""
    metadata: list[dict[str, Any]] = []
    total_rows = max(len(df), 1)

    for col in df.columns:
        series = df[col]
        col_name = str(col)
        lower_name = col_name.lower()
        non_null = series.dropna()
        missing_count = int(series.isna().sum())
        unique_count = int(non_null.nunique(dropna=True))

        semantic_type = "categorical"
        if pd.api.types.is_bool_dtype(series):
            semantic_type = "boolean"
        elif pd.api.types.is_numeric_dtype(series):
            semantic_type = "numeric"
        elif pd.api.types.is_datetime64_any_dtype(series):
            semantic_type = "datetime"
        else:
            # Attempt datetime detection on string columns
            sample = non_null.astype(str).head(50)
            if len(sample) > 0:
                parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
                valid_ratio = float(parsed.notna().mean())
                if valid_ratio >= 0.8 and (
                    "date" in lower_name
                    or "time" in lower_name
                    or "month" in lower_name
                    or "year" in lower_name
                    or sample.str.contains(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}").mean() >= 0.5
                ):
                    semantic_type = "datetime"
                elif any(hint in lower_name for hint in GEO_COLUMN_HINTS):
                    semantic_type = "geo"
                elif unique_count / max(len(non_null), 1) > 0.85 and len(non_null) > 30:
                    avg_len = float(sample.str.len().mean())
                    semantic_type = "text" if avg_len > 25 else "identifier"

        sample_values = [
            _json_safe(v) for v in non_null.head(5).tolist()
        ]
        metadata.append(
            {
                "name": col_name,
                "dtype": str(series.dtype),
                "semantic_type": semantic_type,
                "nullable": missing_count > 0,
                "missing_count": missing_count,
                "missing_pct": round(missing_count / total_rows * 100, 2),
                "unique_count": unique_count,
                "sample_values": sample_values,
            }
        )
    return metadata


def _json_safe(val: Any) -> Any:
    if val is None or (isinstance(val, float) and (np.isnan(val) or np.isinf(val))):
        return None
    if pd.isna(val):
        return None
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        return round(float(val), 6)
    if isinstance(val, (np.bool_,)):
        return bool(val)
    if isinstance(val, (pd.Timestamp,)):
        return val.isoformat()
    return val


def sanitize_dataframe_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    cleaned_cols: list[str] = []
    seen: dict[str, int] = {}
    for idx, col in enumerate(df.columns):
        base = str(col).strip() or f"column_{idx + 1}"
        base = re.sub(r"\s+", " ", base)
        if base in seen:
            seen[base] += 1
            base = f"{base}_{seen[base]}"
        else:
            seen[base] = 1
        cleaned_cols.append(base)
    df.columns = cleaned_cols
    return df


def _read_uploaded_bytes(raw_bytes: bytes, ext: str) -> pd.DataFrame:
    buf = io.BytesIO(raw_bytes)
    if ext == ".csv":
        for encoding in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                buf.seek(0)
                return pd.read_csv(buf, encoding=encoding)
            except UnicodeDecodeError:
                continue
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to decode CSV file with supported encodings (UTF-8 / Latin-1)",
        )
    if ext == ".tsv":
        buf.seek(0)
        return pd.read_csv(buf, sep="\t")
    if ext in {".xlsx", ".xls"}:
        buf.seek(0)
        return pd.read_excel(buf, engine="openpyxl" if ext == ".xlsx" else None)
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported file format '{ext}'",
    )


def save_dataframe_as_dataset(
    db: Session,
    workspace: Workspace,
    user: User,
    df: pd.DataFrame,
    name: str,
    description: str = "",
    source_format: str = "csv",
    original_filename: str = "imported.csv",
    data_source_id: uuid.UUID | None = None,
    raw_bytes: bytes | None = None,
    raw_ext: str = ".csv",
) -> Dataset:
    settings = get_settings()
    df = sanitize_dataframe_columns(df)
    if df.empty or len(df.columns) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset contains no rows or columns",
        )

    dataset_id = uuid.uuid4()
    ws_dir = settings.resolved_storage_dir / "uploads" / str(workspace.id)
    ws_dir.mkdir(parents=True, exist_ok=True)

    # Preserve original uploaded artifact if provided
    if raw_bytes is not None:
        raw_path = ws_dir / f"{dataset_id}_original{raw_ext}"
        raw_path.write_bytes(raw_bytes)

    # Save canonical working CSV for version 1
    v1_path = ws_dir / f"{dataset_id}_v1.csv"
    df.to_csv(v1_path, index=False)
    file_size = len(raw_bytes) if raw_bytes is not None else v1_path.stat().st_size

    columns_meta = detect_column_metadata(df)
    missing_cells = int(df.isna().sum().sum())
    total_cells = max(len(df) * len(df.columns), 1)
    dup_rows = int(df.duplicated().sum())
    quality_score = round(
        max(0.0, 100.0 - (missing_cells / total_cells) * 45.0 - (dup_rows / max(len(df), 1)) * 25.0),
        2,
    )

    dataset = Dataset(
        id=dataset_id,
        workspace_id=workspace.id,
        created_by=user.id,
        data_source_id=data_source_id,
        name=name.strip(),
        description=description.strip(),
        source_format=source_format,
        original_filename=original_filename,
        storage_path=str(v1_path),
        file_size_bytes=file_size,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        current_version=1,
        columns_metadata=columns_meta,
        profile_summary={},
        quality_score=quality_score,
    )
    db.add(dataset)
    db.flush()

    version = DatasetVersion(
        dataset_id=dataset.id,
        created_by=user.id,
        version_number=1,
        storage_path=str(v1_path),
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        columns_metadata=columns_meta,
        transformation_steps=[],
        notes="Initial ingestion",
    )
    db.add(version)

    log_activity(
        db,
        workspace.id,
        user.id,
        "dataset_uploaded",
        f"Ingested dataset '{dataset.name}' ({dataset.row_count} rows, {dataset.column_count} columns)",
        entity_type="dataset",
        entity_id=str(dataset.id),
    )
    db.commit()
    db.refresh(dataset)
    return dataset


async def ingest_uploaded_file(
    db: Session,
    workspace: Workspace,
    user: User,
    file: UploadFile,
    name: str | None = None,
    description: str = "",
) -> Dataset:
    settings = get_settings()
    filename = file.filename or "dataset.csv"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    max_bytes = settings.max_upload_mb * 1024 * 1024
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty"
        )
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds configured limit of {settings.max_upload_mb} MB",
        )

    try:
        df = _read_uploaded_bytes(raw_bytes, ext)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse uploaded file: {exc}",
        ) from exc

    dataset_name = (name or Path(filename).stem).strip() or "Untitled Dataset"
    source_format = "excel" if ext in {".xlsx", ".xls"} else "csv"
    return save_dataframe_as_dataset(
        db=db,
        workspace=workspace,
        user=user,
        df=df,
        name=dataset_name,
        description=description,
        source_format=source_format,
        original_filename=filename,
        raw_bytes=raw_bytes,
        raw_ext=ext,
    )


def load_dataset_dataframe(
    dataset: Dataset,
    version: DatasetVersion | None = None,
    nrows: int | None = None,
) -> pd.DataFrame:
    target_path = Path(version.storage_path if version else dataset.storage_path)
    if not target_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset storage file not found on disk",
        )
    df = pd.read_csv(target_path, nrows=nrows)
    # Restore datetime columns detected in metadata when reasonable
    meta_map = {m["name"]: m.get("semantic_type") for m in (dataset.columns_metadata or [])}
    for col in df.columns:
        if meta_map.get(col) == "datetime" and not pd.api.types.is_datetime64_any_dtype(df[col]):
            parsed = pd.to_datetime(df[col], errors="coerce", format="mixed")
            if parsed.notna().sum() >= max(len(df) * 0.5, 1):
                df[col] = parsed
    return df


def preview_dataset(
    dataset: Dataset,
    offset: int = 0,
    limit: int = 50,
    search: str = "",
    sort_by: str = "",
    sort_dir: str = "asc",
    version: DatasetVersion | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    limit = min(limit, settings.max_preview_rows)
    df = load_dataset_dataframe(dataset, version=version)

    if search.strip():
        needle = search.strip().lower()
        mask = df.apply(
            lambda row: row.astype(str).str.lower().str.contains(needle, regex=False).any(),
            axis=1,
        )
        df = df[mask]

    if sort_by and sort_by in df.columns:
        df = df.sort_values(by=sort_by, ascending=(sort_dir.lower() != "desc"), na_position="last")

    total_rows = int(len(df))
    sliced = df.iloc[offset : offset + limit]
    rows = [
        {str(col): _json_safe(val) for col, val in record.items()}
        for record in sliced.to_dict(orient="records")
    ]
    return {
        "dataset": dataset,
        "columns": version.columns_metadata if version else dataset.columns_metadata,
        "rows": rows,
        "total_rows": total_rows,
        "offset": offset,
        "limit": limit,
    }


def delete_dataset(db: Session, dataset: Dataset, user: User) -> None:
    ws_id = dataset.workspace_id
    ds_name = dataset.name
    ds_id = str(dataset.id)

    for version in dataset.versions:
        p = Path(version.storage_path)
        if p.exists():
            p.unlink(missing_ok=True)
    p_main = Path(dataset.storage_path)
    if p_main.exists():
        p_main.unlink(missing_ok=True)

    db.delete(dataset)
    log_activity(
        db,
        ws_id,
        user.id,
        "dataset_deleted",
        f"Deleted dataset '{ds_name}'",
        entity_type="dataset",
        entity_id=ds_id,
    )
    db.commit()


def create_dataset_version_from_df(
    db: Session,
    dataset: Dataset,
    user: User,
    df: pd.DataFrame,
    transformation_steps: list[dict[str, Any]],
    notes: str,
) -> Dataset:
    settings = get_settings()
    df = sanitize_dataframe_columns(df)
    next_version = dataset.current_version + 1
    ws_dir = settings.resolved_storage_dir / "uploads" / str(dataset.workspace_id)
    ws_dir.mkdir(parents=True, exist_ok=True)
    version_path = ws_dir / f"{dataset.id}_v{next_version}.csv"
    df.to_csv(version_path, index=False)

    columns_meta = detect_column_metadata(df)
    missing_cells = int(df.isna().sum().sum())
    total_cells = max(len(df) * len(df.columns), 1)
    dup_rows = int(df.duplicated().sum())
    quality_score = round(
        max(0.0, 100.0 - (missing_cells / total_cells) * 45.0 - (dup_rows / max(len(df), 1)) * 25.0),
        2,
    )

    version = DatasetVersion(
        dataset_id=dataset.id,
        created_by=user.id,
        version_number=next_version,
        storage_path=str(version_path),
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        columns_metadata=columns_meta,
        transformation_steps=transformation_steps,
        notes=notes[:255],
    )
    db.add(version)

    dataset.current_version = next_version
    dataset.storage_path = str(version_path)
    dataset.row_count = int(len(df))
    dataset.column_count = int(len(df.columns))
    dataset.columns_metadata = columns_meta
    dataset.quality_score = quality_score
    dataset.profile_summary = {}

    log_activity(
        db,
        dataset.workspace_id,
        user.id,
        "dataset_prepared",
        f"Created v{next_version} of '{dataset.name}' ({len(transformation_steps)} transformation steps)",
        entity_type="dataset",
        entity_id=str(dataset.id),
    )
    db.commit()
    db.refresh(dataset)
    return dataset
