from typing import Any

import numpy as np
import pandas as pd

from app.engines.profiling_engine import profile_dataframe


def generate_dataset_insights(df: pd.DataFrame, dataset_name: str = "Dataset") -> dict[str, Any]:
    """Compute grounded analytical insights, trends, correlations, anomalies, and recommendations."""
    profile = profile_dataframe(df)
    overview = profile["overview"]
    columns = profile["columns"]
    relationships = profile["relationships"]

    numeric_cols = [c["name"] for c in columns if c["semantic_type"] == "numeric" and "stats" in c]
    cat_cols = [c["name"] for c in columns if c["semantic_type"] in {"categorical", "geo"} and "top_values" in c]
    dt_cols = [c["name"] for c in columns if c["semantic_type"] == "datetime"]

    findings: list[dict[str, Any]] = []
    growth_trends: list[dict[str, Any]] = []
    declining_trends: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []
    recommendations: list[str] = []

    # 1. Data quality & completeness finding
    findings.append(
        {
            "category": "data_quality",
            "title": f"Overall Data Quality Score: {overview['quality_score']}%",
            "detail": (
                f"{dataset_name} contains {overview['row_count']:,} records across {overview['column_count']} columns "
                f"({overview['missing_pct']}% missing cells, {overview['duplicate_rows']} duplicate rows)."
            ),
            "severity": "positive" if overview["quality_score"] >= 85 else "warning",
        }
    )
    if overview["missing_pct"] > 5 or overview["duplicate_rows"] > 0:
        recommendations.append(
            f"Run Data Preparation Studio to impute {overview['missing_cells']} missing cells and remove {overview['duplicate_rows']} duplicate rows before training ML models."
        )

    # 2. Temporal growth / decline analysis
    if dt_cols and numeric_cols:
        dt_col = dt_cols[0]
        dt_series = pd.to_datetime(df[dt_col], errors="coerce", format="mixed")
        for num_col in numeric_cols[:3]:
            temp = pd.DataFrame({"dt": dt_series, "val": pd.to_numeric(df[num_col], errors="coerce")}).dropna()
            if len(temp) < 4:
                continue
            temp = temp.sort_values("dt")
            temp["period"] = temp["dt"].dt.to_period("M").astype(str)
            periodic = temp.groupby("period")["val"].sum()
            if len(periodic) < 2:
                # Fallback to split-half comparison
                half = len(temp) // 2
                first_val = float(temp["val"].iloc[:half].mean())
                last_val = float(temp["val"].iloc[half:].mean())
                first_label, last_label = "First Half", "Second Half"
            else:
                first_val = float(periodic.iloc[0])
                last_val = float(periodic.iloc[-1])
                first_label, last_label = str(periodic.index[0]), str(periodic.index[-1])

            if abs(first_val) > 1e-9:
                pct_change = ((last_val - first_val) / abs(first_val)) * 100.0
                entry = {
                    "metric": num_col,
                    "time_column": dt_col,
                    "start_period": first_label,
                    "end_period": last_label,
                    "start_value": round(first_val, 2),
                    "end_value": round(last_val, 2),
                    "pct_change": round(pct_change, 2),
                }
                if pct_change >= 3.0:
                    growth_trends.append(entry)
                    findings.append(
                        {
                            "category": "growth_trend",
                            "title": f"{num_col} grew by +{pct_change:.1f}%",
                            "detail": f"From {first_label} ({first_val:,.2f}) to {last_label} ({last_val:,.2f}).",
                            "severity": "positive",
                        }
                    )
                elif pct_change <= -3.0:
                    declining_trends.append(entry)
                    findings.append(
                        {
                            "category": "declining_trend",
                            "title": f"{num_col} declined by {pct_change:.1f}%",
                            "detail": f"Dropped from {first_label} ({first_val:,.2f}) to {last_label} ({last_val:,.2f}).",
                            "severity": "warning",
                        }
                    )
                    recommendations.append(
                        f"Investigate drivers behind the {abs(pct_change):.1f}% decline in '{num_col}' between {first_label} and {last_label}."
                    )

    # 3. Category concentration & leaders
    if cat_cols and numeric_cols:
        cat_col = cat_cols[0]
        num_col = numeric_cols[0]
        grouped = df.groupby(cat_col)[num_col].sum().sort_values(ascending=False)
        if len(grouped) >= 2 and grouped.sum() != 0:
            top_name = str(grouped.index[0])
            top_val = float(grouped.iloc[0])
            top_share = (top_val / float(grouped.sum())) * 100.0
            bottom_name = str(grouped.index[-1])
            bottom_val = float(grouped.iloc[-1])
            findings.append(
                {
                    "category": "segment_leader",
                    "title": f"Top {cat_col}: {top_name} ({top_share:.1f}% share)",
                    "detail": f"'{top_name}' generated {top_val:,.2f} in {num_col}, compared to {bottom_val:,.2f} for '{bottom_name}'.",
                    "severity": "info",
                }
            )
            if top_share > 45:
                recommendations.append(
                    f"'{top_name}' accounts for {top_share:.1f}% of {num_col}; diversify growth across underperforming '{cat_col}' segments such as '{bottom_name}'."
                )

    # 4. Correlation observations
    corr_obs = [r for r in relationships if r["type"] == "numeric_correlation"]
    for rel in corr_obs[:4]:
        findings.append(
            {
                "category": "correlation",
                "title": f"{rel['strength'].title()} {rel['direction']} correlation: {rel['column_a']} & {rel['column_b']} (r={rel['correlation']})",
                "detail": f"Changes in '{rel['column_a']}' strongly move {'together with' if rel['direction'] == 'positive' else 'opposite to'} '{rel['column_b']}'.",
                "severity": "info",
            }
        )

    # 5. Outlier / anomaly observations
    for col_prof in columns:
        out = col_prof.get("outliers")
        if out and out["count"] > 0:
            anomalies.append(
                {
                    "column": col_prof["name"],
                    "outlier_count": out["count"],
                    "outlier_pct": out["pct"],
                    "lower_bound": out["lower_bound"],
                    "upper_bound": out["upper_bound"],
                    "explanation": (
                        f"Detected {out['count']} statistical IQR outliers ({out['pct']}%) in '{col_prof['name']}' "
                        f"outside [{out['lower_bound']}, {out['upper_bound']}]."
                    ),
                }
            )
            if out["pct"] >= 2.0:
                findings.append(
                    {
                        "category": "anomaly",
                        "title": f"{out['count']} anomalies detected in {col_prof['name']}",
                        "detail": f"{out['pct']}% of records fall outside IQR fences [{out['lower_bound']}, {out['upper_bound']}].",
                        "severity": "warning",
                    }
                )

    if not recommendations:
        recommendations.append(
            f"Generate an Executive Dashboard and run Predictive Analytics on '{numeric_cols[0] if numeric_cols else dataset_name}' to uncover deeper drivers."
        )

    summary_parts = [
        f"{dataset_name} comprises {overview['row_count']:,} rows and {overview['column_count']} columns with a {overview['quality_score']}% data quality score."
    ]
    if growth_trends:
        g = growth_trends[0]
        summary_parts.append(f"Primary growth metric '{g['metric']}' rose +{g['pct_change']:.1f}%.")
    if declining_trends:
        d = declining_trends[0]
        summary_parts.append(f"'{d['metric']}' declined {d['pct_change']:.1f}% over the observed period.")
    if corr_obs:
        c = corr_obs[0]
        summary_parts.append(f"Strongest linear relationship is between '{c['column_a']}' and '{c['column_b']}' (r={c['correlation']}).")

    return {
        "dataset_name": dataset_name,
        "executive_summary": " ".join(summary_parts),
        "overview": overview,
        "findings": findings,
        "growth_trends": growth_trends,
        "declining_trends": declining_trends,
        "correlations": corr_obs[:6],
        "anomalies": anomalies[:8],
        "recommendations": recommendations,
    }
