import ast
import operator
from typing import Any

import numpy as np
import pandas as pd
from fastapi import HTTPException, status

from app.schemas.data import TransformStep
from app.services.dataset_service import _json_safe, detect_column_metadata

SAFE_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
SAFE_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_ast_node(node: ast.AST, df: pd.DataFrame) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body, df)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name):
        col = node.id
        if col not in df.columns:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown column '{col}' in calculated column expression",
            )
        return pd.to_numeric(df[col], errors="coerce")
    if isinstance(node, ast.BinOp) and type(node.op) in SAFE_BINARY_OPS:
        left = _eval_ast_node(node.left, df)
        right = _eval_ast_node(node.right, df)
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and isinstance(right, pd.Series):
            right = right.replace(0, np.nan)
        return SAFE_BINARY_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_UNARY_OPS:
        return SAFE_UNARY_OPS[type(node.op)](_eval_ast_node(node.operand, df))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        func_name = node.func.id.lower()
        args = [_eval_ast_node(a, df) for a in node.args]
        if func_name == "abs" and len(args) == 1:
            return np.abs(args[0])
        if func_name == "round" and len(args) in {1, 2}:
            digits = int(args[1]) if len(args) == 2 else 2
            return np.round(args[0], digits)
        if func_name == "log" and len(args) == 1:
            return np.log1p(np.maximum(args[0], 0))
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported expression syntax in calculated column. Use column names, numbers, and + - * / ( ) abs() round() log().",
    )


def _safe_calculate_column(df: pd.DataFrame, expression: str) -> pd.Series:
    expr = expression.strip()
    aliases: dict[str, str] = {}
    for idx, col in enumerate(sorted(df.columns, key=len, reverse=True)):
        token = f"[{col}]"
        if token in expr:
            alias = f"__col_{idx}__"
            expr = expr.replace(token, alias)
            aliases[alias] = col

    if aliases:
        work_df = df.copy()
        for alias, original in aliases.items():
            work_df[alias] = work_df[original]
    else:
        work_df = df

    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid formula syntax: {exc}",
        ) from exc
    return _eval_ast_node(tree, work_df)


def apply_preparation_steps(
    df: pd.DataFrame, steps: list[TransformStep]
) -> tuple[pd.DataFrame, list[str]]:
    work = df.copy()
    summaries: list[str] = []

    for step in steps:
        op = step.operation
        params = step.params

        if op == "fill_missing":
            col = params.get("column")
            strategy = params.get("strategy", "mean")
            value = params.get("value")
            targets = [col] if col and col != "__all__" else list(work.columns)
            for target in targets:
                if target not in work.columns:
                    raise HTTPException(status_code=400, detail=f"Column '{target}' not found")
                if strategy == "mean" and pd.api.types.is_numeric_dtype(work[target]):
                    work[target] = work[target].fillna(work[target].mean())
                elif strategy == "median" and pd.api.types.is_numeric_dtype(work[target]):
                    work[target] = work[target].fillna(work[target].median())
                elif strategy == "mode":
                    mode_vals = work[target].mode(dropna=True)
                    if not mode_vals.empty:
                        work[target] = work[target].fillna(mode_vals.iloc[0])
                elif strategy == "zero":
                    work[target] = work[target].fillna(0)
                elif strategy == "forward_fill":
                    work[target] = work[target].ffill().bfill()
                elif strategy == "constant":
                    work[target] = work[target].fillna(value if value is not None else "Unknown")
                elif pd.api.types.is_numeric_dtype(work[target]):
                    work[target] = work[target].fillna(work[target].median())
                else:
                    mode_vals = work[target].mode(dropna=True)
                    work[target] = work[target].fillna(
                        mode_vals.iloc[0] if not mode_vals.empty else "Unknown"
                    )
            summaries.append(f"Filled missing values in {col or 'all columns'} using {strategy}")

        elif op == "drop_missing":
            col = params.get("column")
            before = len(work)
            if col and col != "__all__":
                if col not in work.columns:
                    raise HTTPException(status_code=400, detail=f"Column '{col}' not found")
                work = work.dropna(subset=[col])
            else:
                work = work.dropna()
            summaries.append(f"Dropped {before - len(work)} rows with missing values")

        elif op == "drop_duplicates":
            subset = params.get("columns") or None
            before = len(work)
            work = work.drop_duplicates(subset=subset)
            summaries.append(f"Removed {before - len(work)} duplicate rows")

        elif op == "rename_column":
            old_name = params.get("column", "")
            new_name = str(params.get("new_name", "")).strip()
            if old_name not in work.columns or not new_name:
                raise HTTPException(status_code=400, detail="Valid source column and new_name required")
            work = work.rename(columns={old_name: new_name})
            summaries.append(f"Renamed '{old_name}' to '{new_name}'")

        elif op == "cast_type":
            col = params.get("column", "")
            target_type = params.get("target_type", "string")
            if col not in work.columns:
                raise HTTPException(status_code=400, detail=f"Column '{col}' not found")
            if target_type == "int":
                work[col] = pd.to_numeric(work[col], errors="coerce").round().astype("Int64")
            elif target_type == "float":
                work[col] = pd.to_numeric(work[col], errors="coerce").astype(float)
            elif target_type == "datetime":
                work[col] = pd.to_datetime(work[col], errors="coerce", format="mixed")
            elif target_type == "boolean":
                work[col] = work[col].astype(str).str.lower().isin({"true", "1", "yes", "y"})
            else:
                work[col] = work[col].astype(str)
            summaries.append(f"Converted '{col}' to {target_type}")

        elif op == "filter_rows":
            col = params.get("column", "")
            op_name = params.get("operator", "eq")
            val = params.get("value")
            if col not in work.columns:
                raise HTTPException(status_code=400, detail=f"Column '{col}' not found")
            series = work[col]
            before = len(work)
            if op_name in {"gt", "gte", "lt", "lte"}:
                num_val = float(val)
                num_series = pd.to_numeric(series, errors="coerce")
                if op_name == "gt":
                    work = work[num_series > num_val]
                elif op_name == "gte":
                    work = work[num_series >= num_val]
                elif op_name == "lt":
                    work = work[num_series < num_val]
                elif op_name == "lte":
                    work = work[num_series <= num_val]
            elif op_name == "contains":
                work = work[series.astype(str).str.contains(str(val), case=False, na=False)]
            elif op_name == "neq":
                work = work[series.astype(str) != str(val)]
            else:
                work = work[series.astype(str) == str(val)]
            summaries.append(f"Filtered '{col}' ({op_name} {val}): kept {len(work)}/{before} rows")

        elif op == "sort_rows":
            col = params.get("column", "")
            ascending = bool(params.get("ascending", True))
            if col not in work.columns:
                raise HTTPException(status_code=400, detail=f"Column '{col}' not found")
            work = work.sort_values(by=col, ascending=ascending, na_position="last")
            summaries.append(f"Sorted by '{col}' ({'asc' if ascending else 'desc'})")

        elif op == "normalize":
            col = params.get("column", "")
            method = params.get("method", "minmax")
            if col not in work.columns:
                raise HTTPException(status_code=400, detail=f"Column '{col}' not found")
            num = pd.to_numeric(work[col], errors="coerce")
            if method == "zscore":
                std = num.std(ddof=0)
                work[col] = (num - num.mean()) / std if std and not np.isnan(std) else 0.0
            else:
                span = num.max() - num.min()
                work[col] = (num - num.min()) / span if span and not np.isnan(span) else 0.0
            summaries.append(f"Normalized '{col}' using {method}")

        elif op == "encode":
            col = params.get("column", "")
            method = params.get("method", "label")
            if col not in work.columns:
                raise HTTPException(status_code=400, detail=f"Column '{col}' not found")
            if method == "onehot":
                dummies = pd.get_dummies(work[col], prefix=col, dtype=int)
                if dummies.shape[1] > 20:
                    raise HTTPException(
                        status_code=400,
                        detail="One-hot encoding limited to columns with <= 20 unique categories",
                    )
                work = pd.concat([work, dummies], axis=1)
            else:
                work[f"{col}_encoded"] = work[col].astype("category").cat.codes
            summaries.append(f"Encoded '{col}' using {method} encoding")

        elif op == "drop_column":
            col = params.get("column", "")
            if col not in work.columns:
                raise HTTPException(status_code=400, detail=f"Column '{col}' not found")
            if len(work.columns) <= 1:
                raise HTTPException(status_code=400, detail="Cannot drop the last remaining column")
            work = work.drop(columns=[col])
            summaries.append(f"Dropped column '{col}'")

        elif op == "calculated_column":
            new_col = str(params.get("new_column", "")).strip()
            expr = str(params.get("expression", "")).strip()
            if not new_col or not expr:
                raise HTTPException(
                    status_code=400, detail="new_column and expression are required"
                )
            work[new_col] = _safe_calculate_column(work, expr)
            summaries.append(f"Added calculated column '{new_col}' = {expr}")

    work = work.reset_index(drop=True)
    return work, summaries


def preview_preparation(
    df: pd.DataFrame, steps: list[TransformStep], preview_limit: int = 50
) -> dict[str, Any]:
    before_shape = {"rows": int(len(df)), "columns": int(len(df.columns))}
    transformed, summaries = apply_preparation_steps(df, steps)
    after_shape = {"rows": int(len(transformed)), "columns": int(len(transformed.columns))}
    cols_meta = detect_column_metadata(transformed)
    preview_rows = [
        {str(k): _json_safe(v) for k, v in rec.items()}
        for rec in transformed.head(preview_limit).to_dict(orient="records")
    ]
    return {
        "before_shape": before_shape,
        "after_shape": after_shape,
        "columns": cols_meta,
        "preview_rows": preview_rows,
        "applied_steps_summary": summaries,
    }
