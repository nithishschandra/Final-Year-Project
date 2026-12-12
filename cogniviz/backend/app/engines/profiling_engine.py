from typing import Any

import numpy as np
import pandas as pd

from app.services.dataset_service import _json_safe, detect_column_metadata


def profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Generate a comprehensive statistical, quality, distribution, and correlation profile."""
    row_count = int(len(df))
    col_count = int(len(df.columns))
    total_cells = max(row_count * col_count, 1)

    col_meta = detect_column_metadata(df)
    meta_map = {m["name"]: m["semantic_type"] for m in col_meta}

    missing_total = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())
    completeness_score = max(0.0, 100.0 - (missing_total / total_cells) * 100.0)
    uniqueness_score = max(0.0, 100.0 - (duplicate_rows / max(row_count, 1)) * 100.0)

    column_profiles: list[dict[str, Any]] = []
    numeric_cols: list[str] = []
    categorical_cols: list[str] = []
    datetime_cols: list[str] = []
    total_outlier_cells = 0

    for col in df.columns:
        col_name = str(col)
        series = df[col]
        semantic = meta_map.get(col_name, "categorical")
        non_null = series.dropna()
        missing = int(series.isna().sum())
        unique = int(non_null.nunique(dropna=True))

        profile: dict[str, Any] = {
            "name": col_name,
            "dtype": str(series.dtype),
            "semantic_type": semantic,
            "missing_count": missing,
            "missing_pct": round(missing / max(row_count, 1) * 100, 2),
            "unique_count": unique,
            "non_null_count": int(len(non_null)),
        }

        if semantic == "numeric" and pd.api.types.is_numeric_dtype(series):
            numeric_cols.append(col_name)
            clean = non_null.astype(float)
            if len(clean) > 0:
                q1 = float(clean.quantile(0.25))
                median = float(clean.quantile(0.50))
                q3 = float(clean.quantile(0.75))
                iqr = q3 - q1
                lower_fence = q1 - 1.5 * iqr
                upper_fence = q3 + 1.5 * iqr
                outliers_mask = (clean < lower_fence) | (clean > upper_fence)
                outlier_count = int(outliers_mask.sum())
                total_outlier_cells += outlier_count

                hist_counts, hist_edges = np.histogram(
                    clean, bins=min(10, max(3, int(np.sqrt(len(clean)))))
                )
                histogram = [
                    {
                        "range": f"{round(float(hist_edges[i]), 2)}–{round(float(hist_edges[i + 1]), 2)}",
                        "count": int(hist_counts[i]),
                    }
                    for i in range(len(hist_counts))
                ]

                profile["stats"] = {
                    "min": _json_safe(float(clean.min())),
                    "max": _json_safe(float(clean.max())),
                    "mean": _json_safe(float(clean.mean())),
                    "median": _json_safe(median),
                    "std": _json_safe(float(clean.std(ddof=1))) if len(clean) > 1 else 0.0,
                    "q1": _json_safe(q1),
                    "q3": _json_safe(q3),
                    "skewness": _json_safe(float(clean.skew())) if len(clean) > 2 else 0.0,
                    "sum": _json_safe(float(clean.sum())),
                }
                profile["outliers"] = {
                    "count": outlier_count,
                    "pct": round(outlier_count / max(len(clean), 1) * 100, 2),
                    "lower_bound": _json_safe(lower_fence),
                    "upper_bound": _json_safe(upper_fence),
                }
                profile["distribution"] = histogram
        else:
            if semantic == "datetime":
                datetime_cols.append(col_name)
            else:
                categorical_cols.append(col_name)

            vc = non_null.astype(str).value_counts().head(10)
            profile["top_values"] = [
                {
                    "value": str(k),
                    "count": int(v),
                    "pct": round(int(v) / max(len(non_null), 1) * 100, 2),
                }
                for k, v in vc.items()
            ]
            if semantic == "datetime" and len(non_null) > 0:
                parsed = pd.to_datetime(non_null, errors="coerce", format="mixed").dropna()
                if len(parsed) > 0:
                    profile["date_range"] = {
                        "min": parsed.min().isoformat(),
                        "max": parsed.max().isoformat(),
                    }

        column_profiles.append(profile)

    correlation_matrix: dict[str, Any] = {"columns": [], "matrix": []}
    strong_relationships: list[dict[str, Any]] = []
    if len(numeric_cols) >= 2:
        corr_df = df[numeric_cols].corr(numeric_only=True).fillna(0.0)
        correlation_matrix = {
            "columns": numeric_cols,
            "matrix": [
                [round(float(corr_df.loc[r, c]), 4) for c in numeric_cols]
                for r in numeric_cols
            ],
        }
        for i, c1 in enumerate(numeric_cols):
            for j in range(i + 1, len(numeric_cols)):
                c2 = numeric_cols[j]
                val = float(corr_df.loc[c1, c2])
                if abs(val) >= 0.35:
                    strong_relationships.append(
                        {
                            "type": "numeric_correlation",
                            "column_a": c1,
                            "column_b": c2,
                            "correlation": round(val, 4),
                            "direction": "positive" if val > 0 else "negative",
                            "strength": (
                                "strong"
                                if abs(val) >= 0.7
                                else "moderate"
                                if abs(val) >= 0.5
                                else "mild"
                            ),
                        }
                    )
        strong_relationships.sort(key=lambda x: abs(x["correlation"]), reverse=True)

    if categorical_cols and numeric_cols:
        for cat_col in categorical_cols[:3]:
            nunique = df[cat_col].nunique(dropna=True)
            if 2 <= nunique <= 15:
                num_col = numeric_cols[0]
                grouped = df.groupby(cat_col, dropna=True)[num_col].mean().dropna()
                if len(grouped) >= 2 and grouped.min() != 0:
                    spread_ratio = float(grouped.max() / max(abs(grouped.min()), 1e-6))
                    strong_relationships.append(
                        {
                            "type": "segment_variance",
                            "column_a": cat_col,
                            "column_b": num_col,
                            "top_segment": str(grouped.idxmax()),
                            "top_mean": round(float(grouped.max()), 3),
                            "bottom_segment": str(grouped.idxmin()),
                            "bottom_mean": round(float(grouped.min()), 3),
                            "spread_ratio": round(spread_ratio, 2),
                        }
                    )

    numeric_cell_total = max(row_count * max(len(numeric_cols), 1), 1)
    outlier_cleanliness = max(0.0, 100.0 - (total_outlier_cells / numeric_cell_total) * 200.0)
    overall_quality = round(
        0.45 * completeness_score + 0.30 * uniqueness_score + 0.25 * outlier_cleanliness,
        2,
    )

    return {
        "overview": {
            "row_count": row_count,
            "column_count": col_count,
            "numeric_columns": len(numeric_cols),
            "categorical_columns": len(categorical_cols),
            "datetime_columns": len(datetime_cols),
            "missing_cells": missing_total,
            "missing_pct": round(missing_total / total_cells * 100, 2),
            "duplicate_rows": duplicate_rows,
            "duplicate_pct": round(duplicate_rows / max(row_count, 1) * 100, 2),
            "total_outliers": total_outlier_cells,
            "quality_score": overall_quality,
            "quality_dimensions": {
                "completeness": round(completeness_score, 2),
                "uniqueness": round(uniqueness_score, 2),
                "outlier_cleanliness": round(outlier_cleanliness, 2),
            },
        },
        "columns": column_profiles,
        "correlations": correlation_matrix,
        "relationships": strong_relationships[:12],
    }
