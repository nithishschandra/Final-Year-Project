from typing import Any

import numpy as np
import pandas as pd
from fastapi import HTTPException

from app.schemas.bi import ChartConfig, ChartFilter, ChartRecommendation
from app.services.dataset_service import _json_safe, detect_column_metadata

SUPPORTED_CHART_TYPES = {
    "bar",
    "line",
    "pie",
    "doughnut",
    "scatter",
    "histogram",
    "heatmap",
    "area",
    "box",
    "kpi",
    "geo",
}


def apply_chart_filters(
    df: pd.DataFrame,
    filters: list[ChartFilter] | list[dict[str, Any]] | None = None,
    date_column: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> pd.DataFrame:
    work = df.copy()
    if filters:
        for item in filters:
            f = item if isinstance(item, dict) else item.model_dump()
            col = f.get("column")
            op = f.get("operator", "eq")
            val = f.get("value")
            if not col or col not in work.columns or val is None or val == "":
                continue
            series = work[col]
            if op in {"gt", "gte", "lt", "lte"}:
                num_s = pd.to_numeric(series, errors="coerce")
                num_v = float(val)
                if op == "gt":
                    work = work[num_s > num_v]
                elif op == "gte":
                    work = work[num_s >= num_v]
                elif op == "lt":
                    work = work[num_s < num_v]
                elif op == "lte":
                    work = work[num_s <= num_v]
            elif op == "contains":
                work = work[series.astype(str).str.contains(str(val), case=False, na=False)]
            elif op == "in" and isinstance(val, list):
                work = work[series.astype(str).isin([str(v) for v in val])]
            elif op == "neq":
                work = work[series.astype(str) != str(val)]
            else:
                work = work[series.astype(str) == str(val)]

    if date_column and date_column in work.columns and (date_from or date_to):
        dt = pd.to_datetime(work[date_column], errors="coerce", format="mixed")
        if date_from:
            work = work[dt >= pd.to_datetime(date_from)]
            dt = dt.loc[work.index]
        if date_to:
            work = work[dt <= pd.to_datetime(date_to)]
    return work


def _aggregate_series(series: pd.Series, agg: str) -> float:
    num = pd.to_numeric(series, errors="coerce").dropna()
    if len(num) == 0:
        return 0.0
    if agg == "sum":
        return float(num.sum())
    if agg in {"avg", "mean"}:
        return float(num.mean())
    if agg == "min":
        return float(num.min())
    if agg == "max":
        return float(num.max())
    if agg == "median":
        return float(num.median())
    if agg == "count":
        return float(len(series))
    return float(num.sum())


def build_chart_data(
    df: pd.DataFrame,
    chart_type: str,
    config: ChartConfig | dict[str, Any],
    global_filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = config if isinstance(config, ChartConfig) else ChartConfig(**(config or {}))
    gf = global_filters or {}
    extra_filters = gf.get("filters") or []
    combined_filters = list(cfg.filters) + list(extra_filters)

    filtered = apply_chart_filters(
        df,
        filters=combined_filters,
        date_column=gf.get("date_column"),
        date_from=gf.get("date_from"),
        date_to=gf.get("date_to"),
    )

    if filtered.empty:
        return {
            "chart_type": chart_type,
            "empty": True,
            "categories": [],
            "series": [],
            "rows": [],
            "x_label": cfg.x_label or cfg.x_column or "",
            "y_label": cfg.y_label or cfg.y_column or "",
        }

    if chart_type == "kpi":
        y_col = cfg.y_column
        if y_col and y_col in filtered.columns:
            value = _aggregate_series(filtered[y_col], cfg.aggregation)
            label = f"{cfg.aggregation.upper()} of {y_col}"
        else:
            value = float(len(filtered))
            label = "Total Records"
        return {
            "chart_type": "kpi",
            "empty": False,
            "value": round(value, 2),
            "formatted_value": f"{value:,.2f}" if abs(value % 1) > 1e-6 else f"{int(round(value)):,}",
            "label": cfg.y_label or label,
            "row_count": int(len(filtered)),
        }

    if chart_type == "histogram":
        col = cfg.x_column or cfg.y_column
        if not col or col not in filtered.columns:
            raise HTTPException(status_code=400, detail="Select a numeric column for histogram")
        num = pd.to_numeric(filtered[col], errors="coerce").dropna()
        if num.empty:
            raise HTTPException(status_code=400, detail=f"Column '{col}' has no numeric values")
        counts, edges = np.histogram(num, bins=cfg.bins)
        categories = [f"{round(float(edges[i]), 2)} – {round(float(edges[i + 1]), 2)}" for i in range(len(counts))]
        values = [int(c) for c in counts]
        return {
            "chart_type": "histogram",
            "empty": False,
            "categories": categories,
            "series": [{"name": f"{col} frequency", "data": values}],
            "x_label": cfg.x_label or col,
            "y_label": cfg.y_label or "Count",
        }

    if chart_type == "scatter":
        x_col = cfg.x_column
        y_col = cfg.y_column
        if not x_col or not y_col or x_col not in filtered.columns or y_col not in filtered.columns:
            raise HTTPException(status_code=400, detail="Select numeric X and Y columns for scatter plot")
        sample = filtered[[x_col, y_col] + ([cfg.group_by] if cfg.group_by and cfg.group_by in filtered.columns else [])].dropna().head(500)
        x_vals = pd.to_numeric(sample[x_col], errors="coerce")
        y_vals = pd.to_numeric(sample[y_col], errors="coerce")
        valid = x_vals.notna() & y_vals.notna()
        points = [
            [round(float(xv), 4), round(float(yv), 4)]
            for xv, yv in zip(x_vals[valid], y_vals[valid])
        ]
        groups = sample.loc[valid, cfg.group_by].astype(str).tolist() if cfg.group_by and cfg.group_by in sample.columns else []
        return {
            "chart_type": "scatter",
            "empty": len(points) == 0,
            "points": points,
            "groups": groups,
            "x_label": cfg.x_label or x_col,
            "y_label": cfg.y_label or y_col,
        }

    if chart_type == "box":
        y_col = cfg.y_column
        x_col = cfg.x_column
        if not y_col or y_col not in filtered.columns:
            raise HTTPException(status_code=400, detail="Select a numeric Y column for box plot")
        box_groups: list[dict[str, Any]] = []
        if x_col and x_col in filtered.columns:
            top_cats = filtered[x_col].astype(str).value_counts().head(12).index.tolist()
            for cat in top_cats:
                vals = pd.to_numeric(filtered[filtered[x_col].astype(str) == cat][y_col], errors="coerce").dropna()
                if len(vals) > 0:
                    box_groups.append({"name": str(cat), "values": [round(float(v), 4) for v in vals.head(400)]})
        else:
            vals = pd.to_numeric(filtered[y_col], errors="coerce").dropna()
            box_groups.append({"name": y_col, "values": [round(float(v), 4) for v in vals.head(500)]})
        return {
            "chart_type": "box",
            "empty": len(box_groups) == 0,
            "box_groups": box_groups,
            "x_label": cfg.x_label or (x_col or ""),
            "y_label": cfg.y_label or y_col,
        }

    if chart_type == "heatmap":
        num_cols = [c for c in filtered.columns if pd.api.types.is_numeric_dtype(filtered[c])]
        if cfg.x_column and cfg.y_column and cfg.x_column in filtered.columns and cfg.y_column in filtered.columns and not pd.api.types.is_numeric_dtype(filtered[cfg.x_column]):
            val_col = cfg.group_by if cfg.group_by and cfg.group_by in filtered.columns else (num_cols[0] if num_cols else None)
            if val_col:
                pivot = filtered.pivot_table(index=cfg.y_column, columns=cfg.x_column, values=val_col, aggfunc="mean").fillna(0)
                pivot = pivot.iloc[:15, :15]
                x_cats = [str(c) for c in pivot.columns]
                y_cats = [str(r) for r in pivot.index]
                matrix = [[round(float(pivot.iloc[r_i, c_i]), 3) for c_i in range(len(x_cats))] for r_i in range(len(y_cats))]
                return {
                    "chart_type": "heatmap",
                    "empty": False,
                    "x_categories": x_cats,
                    "y_categories": y_cats,
                    "matrix": matrix,
                    "x_label": cfg.x_column,
                    "y_label": cfg.y_column,
                }
        # Default: numeric correlation heatmap
        cols = num_cols[:12]
        if len(cols) < 2:
            raise HTTPException(status_code=400, detail="Need at least 2 numeric columns for correlation heatmap")
        corr = filtered[cols].corr().fillna(0.0)
        matrix = [[round(float(corr.loc[r, c]), 3) for c in cols] for r in cols]
        return {
            "chart_type": "heatmap",
            "empty": False,
            "x_categories": cols,
            "y_categories": cols,
            "matrix": matrix,
            "x_label": "Features",
            "y_label": "Features",
        }

    # Grouped aggregation charts: bar, line, area, pie, doughnut, geo
    x_col = cfg.x_column
    y_col = cfg.y_column
    if not x_col or x_col not in filtered.columns:
        raise HTTPException(status_code=400, detail="Select a valid X / category column")

    work = filtered.copy()
    is_datetime = pd.api.types.is_datetime64_any_dtype(work[x_col])
    if is_datetime:
        work["__x_bucket__"] = work[x_col].dt.strftime("%Y-%m-%d")
        group_col = "__x_bucket__"
    else:
        work["__x_bucket__"] = work[x_col].astype(str)
        group_col = "__x_bucket__"

    agg_method = cfg.aggregation
    if not y_col or y_col not in work.columns or agg_method == "count":
        grouped_df = work.groupby(group_col, dropna=False).size().reset_index(name="value")
        y_name = "Count"
    else:
        work["__y_val__"] = pd.to_numeric(work[y_col], errors="coerce")
        grouped = work.groupby(group_col, dropna=False)["__y_val__"]
        if agg_method in {"avg", "mean"}:
            s = grouped.mean()
        elif agg_method == "min":
            s = grouped.min()
        elif agg_method == "max":
            s = grouped.max()
        elif agg_method == "median":
            s = grouped.median()
        else:
            s = grouped.sum()
        grouped_df = s.fillna(0).reset_index(name="value")
        y_name = f"{agg_method.upper()}({y_col})"

    if is_datetime:
        grouped_df = grouped_df.sort_values(by=group_col, ascending=True)
    elif cfg.sort_order == "desc":
        grouped_df = grouped_df.sort_values(by="value", ascending=False)
    elif cfg.sort_order == "asc":
        grouped_df = grouped_df.sort_values(by="value", ascending=True)

    grouped_df = grouped_df.head(cfg.limit)
    categories = [str(v) for v in grouped_df[group_col].tolist()]
    values = [round(float(v), 4) for v in grouped_df["value"].tolist()]

    return {
        "chart_type": chart_type,
        "empty": len(categories) == 0,
        "categories": categories,
        "series": [{"name": y_name, "data": values}],
        "rows": [{"label": c, "value": v} for c, v in zip(categories, values)],
        "x_label": cfg.x_label or x_col,
        "y_label": cfg.y_label or y_name,
    }


def recommend_charts(
    df: pd.DataFrame, columns_metadata: list[dict[str, Any]] | None = None
) -> list[ChartRecommendation]:
    """Recommend meaningful visualizations grounded in actual column types, cardinality, and correlations."""
    meta = columns_metadata or detect_column_metadata(df)
    numeric_cols = [m["name"] for m in meta if m["semantic_type"] == "numeric" and m["name"] in df.columns]
    cat_cols = [m["name"] for m in meta if m["semantic_type"] in {"categorical", "boolean"} and m["name"] in df.columns]
    dt_cols = [m["name"] for m in meta if m["semantic_type"] == "datetime" and m["name"] in df.columns]
    geo_cols = [m["name"] for m in meta if m["semantic_type"] == "geo" and m["name"] in df.columns]

    recommendations: list[ChartRecommendation] = []

    # 1. Time-series trend (Line / Area)
    if dt_cols and numeric_cols:
        dt_col = dt_cols[0]
        num_col = numeric_cols[0]
        cfg = ChartConfig(x_column=dt_col, y_column=num_col, aggregation="sum", sort_order="asc", limit=60)
        recommendations.append(
            ChartRecommendation(
                title=f"{num_col} Trend Over Time",
                chart_type="line",
                reason=f"Datetime column '{dt_col}' paired with numeric metric '{num_col}' reveals temporal trends.",
                score=0.96,
                config=cfg,
                preview_data=build_chart_data(df, "line", cfg),
            )
        )
        if len(numeric_cols) >= 2:
            cfg_area = ChartConfig(x_column=dt_col, y_column=numeric_cols[1], aggregation="sum", sort_order="asc", limit=60)
            recommendations.append(
                ChartRecommendation(
                    title=f"Cumulative {numeric_cols[1]} Area Trend",
                    chart_type="area",
                    reason=f"Area chart emphasizes volume progression of '{numeric_cols[1]}' across '{dt_col}'.",
                    score=0.88,
                    config=cfg_area,
                    preview_data=build_chart_data(df, "area", cfg_area),
                )
            )

    # 2. Categorical comparison (Bar + Pie/Doughnut)
    ranked_cats = sorted(
        cat_cols,
        key=lambda c: abs(df[c].nunique(dropna=True) - 6),
    )
    if ranked_cats and numeric_cols:
        cat_col = ranked_cats[0]
        num_col = numeric_cols[0]
        nunique = int(df[cat_col].nunique(dropna=True))
        cfg_bar = ChartConfig(x_column=cat_col, y_column=num_col, aggregation="sum", sort_order="desc", limit=15)
        recommendations.append(
            ChartRecommendation(
                title=f"{num_col} by {cat_col}",
                chart_type="bar",
                reason=f"Categorical dimension '{cat_col}' ({nunique} distinct values) compares '{num_col}' across segments.",
                score=0.93,
                config=cfg_bar,
                preview_data=build_chart_data(df, "bar", cfg_bar),
            )
        )
        if 2 <= nunique <= 8:
            cfg_pie = ChartConfig(x_column=cat_col, y_column=num_col, aggregation="sum", sort_order="desc", limit=8)
            recommendations.append(
                ChartRecommendation(
                    title=f"{num_col} Share by {cat_col}",
                    chart_type="doughnut",
                    reason=f"Low cardinality ({nunique} categories) makes '{cat_col}' ideal for part-to-whole composition.",
                    score=0.86,
                    config=cfg_pie,
                    preview_data=build_chart_data(df, "doughnut", cfg_pie),
                )
            )

    # 3. Geographic breakdown if geo column exists
    if geo_cols and numeric_cols:
        geo_col = geo_cols[0]
        num_col = numeric_cols[0]
        cfg_geo = ChartConfig(x_column=geo_col, y_column=num_col, aggregation="sum", sort_order="desc", limit=40)
        recommendations.append(
            ChartRecommendation(
                title=f"Geographic {num_col} by {geo_col}",
                chart_type="geo",
                reason=f"Geographic column '{geo_col}' enables regional distribution analysis of '{num_col}'.",
                score=0.91,
                config=cfg_geo,
                preview_data=build_chart_data(df, "geo", cfg_geo),
            )
        )

    # 4. Correlation Scatter Plot
    if len(numeric_cols) >= 2:
        corr = df[numeric_cols].corr(numeric_only=True).abs()
        best_pair = (numeric_cols[0], numeric_cols[1])
        best_val = -1.0
        for i, c1 in enumerate(numeric_cols):
            for j in range(i + 1, len(numeric_cols)):
                c2 = numeric_cols[j]
                val = float(corr.loc[c1, c2]) if not pd.isna(corr.loc[c1, c2]) else 0.0
                if val > best_val:
                    best_val = val
                    best_pair = (c1, c2)
        cfg_scatter = ChartConfig(x_column=best_pair[0], y_column=best_pair[1], aggregation="none", limit=400)
        recommendations.append(
            ChartRecommendation(
                title=f"{best_pair[1]} vs {best_pair[0]} Correlation",
                chart_type="scatter",
                reason=f"Strongest numeric pair correlation (|r|={best_val:.2f}) between '{best_pair[0]}' and '{best_pair[1]}'.",
                score=round(min(0.95, 0.72 + best_val * 0.22), 2),
                config=cfg_scatter,
                preview_data=build_chart_data(df, "scatter", cfg_scatter),
            )
        )

    # 5. Distribution Histogram & Heatmap
    if numeric_cols:
        cfg_hist = ChartConfig(x_column=numeric_cols[0], bins=12, aggregation="count")
        recommendations.append(
            ChartRecommendation(
                title=f"{numeric_cols[0]} Distribution",
                chart_type="histogram",
                reason=f"Shows frequency distribution, spread, and skew of '{numeric_cols[0]}'.",
                score=0.79,
                config=cfg_hist,
                preview_data=build_chart_data(df, "histogram", cfg_hist),
            )
        )
    if len(numeric_cols) >= 3:
        cfg_heat = ChartConfig(aggregation="none")
        recommendations.append(
            ChartRecommendation(
                title="Feature Correlation Matrix",
                chart_type="heatmap",
                reason=f"Multivariate correlation matrix across {len(numeric_cols)} numeric metrics.",
                score=0.82,
                config=cfg_heat,
                preview_data=build_chart_data(df, "heatmap", cfg_heat),
            )
        )

    recommendations.sort(key=lambda r: r.score, reverse=True)
    return recommendations[:8]
