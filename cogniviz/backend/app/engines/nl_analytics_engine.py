import json
import re
from typing import Any

import httpx
import numpy as np
import pandas as pd

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.engines.insights_engine import generate_dataset_insights
from app.engines.visualization_engine import build_chart_data
from app.models.auth import UserPreference
from app.schemas.bi import ChartConfig
from app.services.dataset_service import _json_safe, detect_column_metadata


def _resolve_llm_config(prefs: UserPreference | None) -> tuple[str, str, str, str]:
    settings = get_settings()
    if prefs and prefs.llm_provider and prefs.llm_provider != "none":
        api_key = decrypt_secret(prefs.encrypted_llm_api_key) or settings.llm_api_key
        return (
            prefs.llm_provider,
            api_key,
            prefs.llm_base_url or settings.llm_base_url,
            prefs.llm_model or settings.llm_model,
        )
    return (
        settings.llm_provider,
        settings.llm_api_key,
        settings.llm_base_url,
        settings.llm_model,
    )


def _match_column(question_lower: str, candidates: list[str], fallback: str | None = None) -> str | None:
    for col in sorted(candidates, key=len, reverse=True):
        if col.lower() in question_lower:
            return col
        # Also match underscore/space normalized tokens
        norm = col.lower().replace("_", " ")
        if norm in question_lower:
            return col
    return fallback


def _extract_top_n(question_lower: str, default: int = 5) -> int:
    word_map = {"three": 3, "five": 5, "ten": 10, "top 3": 3, "top 5": 5, "top 10": 10}
    for k, v in word_map.items():
        if k in question_lower:
            return v
    m = re.search(r"\btop\s+(\d+)\b", question_lower)
    if m:
        return max(1, min(int(m.group(1)), 50))
    return default


def _deterministic_plan(question: str, df: pd.DataFrame, meta: list[dict[str, Any]]) -> dict[str, Any]:
    q = question.lower().strip()
    numeric_cols = [m["name"] for m in meta if m["semantic_type"] == "numeric" and m["name"] in df.columns]
    cat_cols = [m["name"] for m in meta if m["semantic_type"] in {"categorical", "geo", "boolean"} and m["name"] in df.columns]
    dt_cols = [m["name"] for m in meta if m["semantic_type"] == "datetime" and m["name"] in df.columns]

    metric = _match_column(q, numeric_cols, numeric_cols[0] if numeric_cols else None)
    dimension = _match_column(q, cat_cols, cat_cols[0] if cat_cols else None)
    date_col = _match_column(q, dt_cols, dt_cols[0] if dt_cols else None)

    agg = "sum"
    if any(k in q for k in ("average", "avg", "mean")):
        agg = "avg"
    elif any(k in q for k in ("count", "how many", "number of")):
        agg = "count"
    elif "maximum" in q or "highest single" in q:
        agg = "max"
    elif "minimum" in q or "lowest single" in q:
        agg = "min"

    if any(k in q for k in ("predict", "forecast", "next month", "future")):
        return {
            "intent": "forecast",
            "metric": metric,
            "date_column": date_col,
            "periods": 6,
        }
    if any(k in q for k in ("unusual", "anomaly", "anomalies", "outlier", "outliers", "spike")):
        return {
            "intent": "anomaly",
            "metric": metric,
        }
    if any(k in q for k in ("trend", "monthly", "over time", "timeline", "growth", "daily", "yearly")) and date_col:
        return {
            "intent": "trend",
            "metric": metric,
            "date_column": date_col,
            "aggregation": agg,
        }
    if any(k in q for k in ("top ", "highest", "best", "leading", "lowest", "bottom", "compare", "across", "by ")) and dimension:
        ascending = any(k in q for k in ("lowest", "bottom", "worst", "least"))
        return {
            "intent": "ranking" if any(k in q for k in ("top ", "highest", "lowest", "best", "worst")) else "comparison",
            "metric": metric,
            "dimension": dimension,
            "aggregation": agg,
            "limit": _extract_top_n(q, default=10 if "compare" in q else 5),
            "sort_order": "asc" if ascending else "desc",
        }
    if any(k in q for k in ("correlat", "relationship", "vs", "versus")) and len(numeric_cols) >= 2:
        return {
            "intent": "correlation",
            "x_column": numeric_cols[0],
            "y_column": numeric_cols[1],
        }
    return {
        "intent": "summary",
        "metric": metric,
        "dimension": dimension,
        "aggregation": agg,
    }


def _try_llm_plan(
    question: str,
    columns_meta: list[dict[str, Any]],
    provider: str,
    api_key: str,
    base_url: str,
    model: str,
) -> dict[str, Any] | None:
    """Ask a configured OpenAI-compatible LLM to map the question to a safe JSON query plan (never raw SQL)."""
    if provider == "none" or not api_key:
        return None
    endpoint = (base_url.rstrip("/") or "https://api.openai.com/v1") + "/chat/completions"
    schema_desc = [{"name": m["name"], "type": m["semantic_type"]} for m in columns_meta]
    system_prompt = (
        "You are a BI query planner. Return ONLY strict JSON with keys: "
        "intent (trend|ranking|comparison|anomaly|forecast|correlation|summary), "
        "metric (numeric column name or null), dimension (categorical column name or null), "
        "date_column (datetime column name or null), aggregation (sum|avg|count|min|max), "
        "limit (integer 3..25), sort_order (asc|desc). Never emit SQL."
    )
    user_prompt = f"Columns: {json.dumps(schema_desc)}\nQuestion: {question}"
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                endpoint,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model or "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.0,
                    "response_format": {"type": "json_object"},
                },
            )
            if resp.status_code >= 400:
                return None
            content = resp.json()["choices"][0]["message"]["content"]
            plan = json.loads(content)
            if isinstance(plan, dict) and "intent" in plan:
                return plan
    except Exception:
        return None
    return None


def execute_nl_analytics(
    df: pd.DataFrame,
    question: str,
    dataset_name: str,
    columns_meta: list[dict[str, Any]] | None = None,
    prefs: UserPreference | None = None,
) -> dict[str, Any]:
    """Translate a natural-language question into validated analytical operations and visualizations."""
    meta = columns_meta or detect_column_metadata(df)
    valid_cols = set(df.columns)
    provider, api_key, base_url, model = _resolve_llm_config(prefs)

    llm_plan = _try_llm_plan(question, meta, provider, api_key, base_url, model)
    if llm_plan:
        provider_used = provider
        plan = llm_plan
        # Sanitize column names returned by LLM against actual dataset columns
        for key in ("metric", "dimension", "date_column", "x_column", "y_column"):
            if plan.get(key) not in valid_cols:
                plan[key] = None
    else:
        provider_used = "deterministic"
        plan = _deterministic_plan(question, df, meta)

    intent = plan.get("intent", "summary")
    metric = plan.get("metric")
    dimension = plan.get("dimension")
    date_col = plan.get("date_column")
    agg = plan.get("aggregation", "sum")

    # Execute safe, read-only Pandas analytical operations
    if intent == "trend" and date_col and date_col in df.columns:
        work = df.copy()
        work["__dt__"] = pd.to_datetime(work[date_col], errors="coerce", format="mixed")
        work = work.dropna(subset=["__dt__"]).sort_values("__dt__")
        work["__month__"] = work["__dt__"].dt.to_period("M").astype(str)
        if metric and metric in work.columns:
            work["__val__"] = pd.to_numeric(work[metric], errors="coerce").fillna(0)
            grouped = work.groupby("__month__")["__val__"].agg("mean" if agg in {"avg", "mean"} else "sum")
            y_title = f"{agg.upper()}({metric})"
        else:
            grouped = work.groupby("__month__").size()
            y_title = "Record Count"

        categories = [str(idx) for idx in grouped.index]
        values = [round(float(v), 2) for v in grouped.values]
        rows = [{"period": c, "value": v} for c, v in zip(categories, values)]
        peak_idx = int(np.argmax(values)) if values else 0
        answer = (
            f"Monthly trend for {y_title} across {len(categories)} periods. "
            f"Peak period is {categories[peak_idx]} ({values[peak_idx]:,.2f})."
            if categories
            else "No valid date values found to plot a time trend."
        )
        chart_spec = {
            "chart_type": "line",
            "title": f"{y_title} Trend Over Time",
            "data": {
                "chart_type": "line",
                "empty": len(categories) == 0,
                "categories": categories,
                "series": [{"name": y_title, "data": values}],
                "x_label": "Period",
                "y_label": y_title,
            },
        }
        return {
            "intent": intent,
            "provider_used": provider_used,
            "query_plan": plan,
            "answer_summary": answer,
            "result_payload": {"rows": rows},
            "chart_spec": chart_spec,
        }

    if intent in {"ranking", "comparison"} and dimension and dimension in df.columns:
        limit = int(plan.get("limit") or 5)
        sort_order = plan.get("sort_order", "desc")
        cfg = ChartConfig(
            x_column=dimension,
            y_column=metric,
            aggregation=agg if metric else "count",
            sort_order=sort_order,
            limit=limit,
        )
        chart_data = build_chart_data(df, "bar", cfg)
        rows = chart_data.get("rows", [])
        if rows:
            top = rows[0]
            answer = (
                f"{'Lowest' if sort_order == 'asc' else 'Highest'} {dimension} by {metric or 'count'} is "
                f"'{top['label']}' ({top['value']:,.2f}), across {len(rows)} compared segments."
            )
        else:
            answer = "No matching groups found."
        return {
            "intent": intent,
            "provider_used": provider_used,
            "query_plan": plan,
            "answer_summary": answer,
            "result_payload": {"rows": rows},
            "chart_spec": {
                "chart_type": "bar",
                "title": f"{metric or 'Count'} by {dimension}",
                "data": chart_data,
            },
        }

    if intent == "anomaly":
        insights = generate_dataset_insights(df, dataset_name)
        anomalies = insights["anomalies"]
        target_col = metric if metric and metric in df.columns else (anomalies[0]["column"] if anomalies else None)
        if target_col:
            s = pd.to_numeric(df[target_col], errors="coerce").dropna()
            q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
            iqr = q3 - q1
            low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            outlier_rows = df[(pd.to_numeric(df[target_col], errors="coerce") < low) | (pd.to_numeric(df[target_col], errors="coerce") > high)]
            preview = [
                {str(k): _json_safe(v) for k, v in rec.items()}
                for rec in outlier_rows.head(15).to_dict(orient="records")
            ]
            cfg = ChartConfig(x_column=dimension if dimension in df.columns else None, y_column=target_col)
            chart_data = build_chart_data(df, "box", cfg)
            answer = (
                f"Detected {len(outlier_rows)} unusual records in '{target_col}' outside expected IQR range [{low:,.2f}, {high:,.2f}]."
            )
            return {
                "intent": "anomaly",
                "provider_used": provider_used,
                "query_plan": plan,
                "answer_summary": answer,
                "result_payload": {"rows": preview, "anomalies": anomalies},
                "chart_spec": {"chart_type": "box", "title": f"Outlier Distribution: {target_col}", "data": chart_data},
            }

    if intent == "forecast":
        from app.ml.predictive_engine import run_forecasting

        fc = run_forecasting(
            df=df,
            target_column=metric or "",
            date_column=date_col or "",
            periods=int(plan.get("periods") or 6),
        )
        return {
            "intent": "forecast",
            "provider_used": provider_used,
            "query_plan": plan,
            "answer_summary": fc["summary"],
            "result_payload": {"rows": fc["predictions_preview"], "metrics": fc["metrics"]},
            "chart_spec": {
                "chart_type": "line",
                "title": f"Forecast: {fc['target_column']}",
                "data": fc["chart_data"],
            },
        }

    # Summary / fallback
    insights = generate_dataset_insights(df, dataset_name)
    chart_data = (
        build_chart_data(
            df,
            "bar",
            ChartConfig(x_column=dimension, y_column=metric, aggregation="sum", sort_order="desc", limit=10),
        )
        if dimension and dimension in df.columns
        else {}
    )
    return {
        "intent": intent,
        "provider_used": provider_used,
        "query_plan": plan,
        "answer_summary": insights["executive_summary"],
        "result_payload": {"findings": insights["findings"][:5], "rows": chart_data.get("rows", [])},
        "chart_spec": (
            {"chart_type": "bar", "title": f"{metric or 'Count'} by {dimension}", "data": chart_data}
            if chart_data
            else {}
        ),
    }
