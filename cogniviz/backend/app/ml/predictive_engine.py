import uuid
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from fastapi import HTTPException

from app.core.config import get_settings
from app.services.dataset_service import _json_safe


def _pairwise_dist(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    diff = a[:, None, :] - b[None, :, :]
    return np.sqrt(np.sum(diff * diff, axis=2))


def _try_import_sklearn() -> dict[str, Any] | None:
    """Lazy-import scikit-learn; returns None if OS policy or environment prevents loading it."""
    try:
        from sklearn.cluster import KMeans
        from sklearn.compose import ColumnTransformer
        from sklearn.decomposition import PCA
        from sklearn.ensemble import IsolationForest, RandomForestClassifier, RandomForestRegressor
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
        from sklearn.metrics import (
            accuracy_score,
            confusion_matrix,
            f1_score,
            mean_absolute_error,
            precision_score,
            r2_score,
            recall_score,
            root_mean_squared_error,
            silhouette_score,
        )
        from sklearn.model_selection import train_test_split
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import OneHotEncoder, StandardScaler

        return {
            "KMeans": KMeans,
            "ColumnTransformer": ColumnTransformer,
            "PCA": PCA,
            "IsolationForest": IsolationForest,
            "RandomForestClassifier": RandomForestClassifier,
            "RandomForestRegressor": RandomForestRegressor,
            "SimpleImputer": SimpleImputer,
            "LinearRegression": LinearRegression,
            "LogisticRegression": LogisticRegression,
            "Ridge": Ridge,
            "accuracy_score": accuracy_score,
            "confusion_matrix": confusion_matrix,
            "f1_score": f1_score,
            "mean_absolute_error": mean_absolute_error,
            "precision_score": precision_score,
            "r2_score": r2_score,
            "recall_score": recall_score,
            "root_mean_squared_error": root_mean_squared_error,
            "silhouette_score": silhouette_score,
            "train_test_split": train_test_split,
            "Pipeline": Pipeline,
            "OneHotEncoder": OneHotEncoder,
            "StandardScaler": StandardScaler,
        }
    except Exception:
        return None


def _select_features(df: pd.DataFrame, target_column: str, requested: list[str]) -> list[str]:
    if requested:
        cols = [c for c in requested if c in df.columns and c != target_column]
        if cols:
            return cols
    candidates = []
    for col in df.columns:
        if col == target_column:
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            candidates.append(col)
        elif df[col].nunique(dropna=True) <= 25:
            candidates.append(col)
    return candidates[:12]


def _save_model_artifact(workspace_id: uuid.UUID, run_id: uuid.UUID, payload: Any) -> str:
    settings = get_settings()
    model_dir = settings.resolved_storage_dir / "models" / str(workspace_id)
    model_dir.mkdir(parents=True, exist_ok=True)
    path = model_dir / f"{run_id}.joblib"
    joblib.dump(payload, path)
    return str(path)


def _encode_design_matrix(
    df: pd.DataFrame, features: list[str], schema: dict[str, Any] | None = None
) -> tuple[np.ndarray, list[str], dict[str, Any]]:
    """Pure NumPy/Pandas feature preprocessing for fallback ML models."""
    if schema is None:
        num_cols = [c for c in features if pd.api.types.is_numeric_dtype(df[c])]
        cat_cols = [c for c in features if c not in num_cols]
        medians = {c: float(pd.to_numeric(df[c], errors="coerce").median() or 0.0) for c in num_cols}
        means = {}
        stds = {}
        for c in num_cols:
            s = pd.to_numeric(df[c], errors="coerce").fillna(medians[c]).astype(float)
            means[c] = float(s.mean())
            st = float(s.std(ddof=0))
            stds[c] = st if st > 1e-9 else 1.0
        categories: dict[str, list[str]] = {}
        for c in cat_cols:
            categories[c] = [str(v) for v in df[c].dropna().astype(str).value_counts().head(15).index]
        schema = {
            "num_cols": num_cols,
            "cat_cols": cat_cols,
            "medians": medians,
            "means": means,
            "stds": stds,
            "categories": categories,
        }

    blocks: list[np.ndarray] = []
    out_names: list[str] = []
    for c in schema["num_cols"]:
        vals = pd.to_numeric(df[c], errors="coerce").fillna(schema["medians"][c]).astype(float)
        scaled = ((vals - schema["means"][c]) / schema["stds"][c]).to_numpy().reshape(-1, 1)
        blocks.append(scaled)
        out_names.append(c)
    for c in schema["cat_cols"]:
        s = df[c].astype(str)
        for cat in schema["categories"][c]:
            blocks.append((s == cat).astype(float).to_numpy().reshape(-1, 1))
            out_names.append(f"{c}={cat}")

    X = np.hstack(blocks) if blocks else np.zeros((len(df), 1))
    return X, out_names, schema


def _build_sklearn_preprocessor(sk: dict[str, Any], X: pd.DataFrame):
    num_cols = [c for c in X.columns if pd.api.types.is_numeric_dtype(X[c])]
    cat_cols = [c for c in X.columns if c not in num_cols]
    transformers = []
    if num_cols:
        transformers.append(
            (
                "num",
                sk["Pipeline"](
                    [("imputer", sk["SimpleImputer"](strategy="median")), ("scaler", sk["StandardScaler"]())]
                ),
                num_cols,
            )
        )
    if cat_cols:
        transformers.append(
            (
                "cat",
                sk["Pipeline"](
                    [
                        ("imputer", sk["SimpleImputer"](strategy="most_frequent")),
                        ("ohe", sk["OneHotEncoder"](handle_unknown="ignore", max_categories=20)),
                    ]
                ),
                cat_cols,
            )
        )
    return sk["ColumnTransformer"](transformers=transformers, remainder="drop")


def run_regression(
    df: pd.DataFrame,
    target_column: str,
    feature_columns: list[str],
    algorithm: str,
    workspace_id: uuid.UUID,
    run_id: uuid.UUID,
) -> dict[str, Any]:
    if not target_column or target_column not in df.columns:
        num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        if not num_cols:
            raise HTTPException(status_code=400, detail="Dataset has no numeric column for regression")
        target_column = num_cols[0]

    features = _select_features(df, target_column, feature_columns)
    if not features:
        raise HTTPException(status_code=400, detail="Need at least one feature column for regression")

    work = df[features + [target_column]].copy()
    work[target_column] = pd.to_numeric(work[target_column], errors="coerce")
    work = work.dropna(subset=[target_column]).reset_index(drop=True)
    if len(work) < 12:
        raise HTTPException(status_code=400, detail="Need at least 12 valid rows to train regression")

    sk = _try_import_sklearn()
    if sk is not None:
        X = work[features]
        y = work[target_column].astype(float)
        X_train, X_test, y_train, y_test = sk["train_test_split"](X, y, test_size=0.2, random_state=42)
        algo = algorithm.lower()
        if algo == "linear_regression":
            estimator = sk["LinearRegression"]()
            algo_name = "LinearRegression"
        elif algo == "ridge":
            estimator = sk["Ridge"](alpha=1.0)
            algo_name = "Ridge"
        else:
            estimator = sk["RandomForestRegressor"](n_estimators=100, random_state=42, max_depth=10)
            algo_name = "RandomForestRegressor"

        pre = _build_sklearn_preprocessor(sk, X)
        pipe = sk["Pipeline"]([("prep", pre), ("model", estimator)])
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        r2 = round(float(sk["r2_score"](y_test, preds)), 4)
        rmse = round(float(sk["root_mean_squared_error"](y_test, preds)), 4)
        mae = round(float(sk["mean_absolute_error"](y_test, preds)), 4)
        y_test_vals = y_test.to_numpy()
        feature_importances: list[dict[str, Any]] = []
        try:
            names = pipe.named_steps["prep"].get_feature_names_out()
            model_step = pipe.named_steps["model"]
            raw_imp = getattr(model_step, "feature_importances_", None)
            if raw_imp is None:
                raw_imp = np.abs(getattr(model_step, "coef_", []))
            if len(raw_imp) == len(names):
                feature_importances = sorted(
                    [{"feature": str(n).split("__", 1)[-1], "importance": round(float(v), 4)} for n, v in zip(names, raw_imp)],
                    key=lambda x: x["importance"],
                    reverse=True,
                )[:10]
        except Exception:
            pass
        artifact_path = _save_model_artifact(
            workspace_id,
            run_id,
            {"backend": "sklearn", "pipeline": pipe, "features": features, "target": target_column, "task_type": "regression"},
        )
        train_n, test_n = len(X_train), len(X_test)
    else:
        # Pure NumPy Ridge Regression fallback
        rng = np.random.default_rng(42)
        perm = rng.permutation(len(work))
        split = max(1, int(len(work) * 0.8))
        train_df = work.iloc[perm[:split]]
        test_df = work.iloc[perm[split:]]
        X_train, feat_names, schema = _encode_design_matrix(train_df, features)
        X_test, _, _ = _encode_design_matrix(test_df, features, schema=schema)
        y_train = train_df[target_column].to_numpy(dtype=float)
        y_test_vals = test_df[target_column].to_numpy(dtype=float)

        X_tr_b = np.column_stack([np.ones(len(X_train)), X_train])
        X_te_b = np.column_stack([np.ones(len(X_test)), X_test])
        alpha = 1.0 if algorithm.lower() == "ridge" else 1e-4
        reg_eye = np.eye(X_tr_b.shape[1]) * alpha
        reg_eye[0, 0] = 0.0
        weights = np.linalg.solve(X_tr_b.T @ X_tr_b + reg_eye, X_tr_b.T @ y_train)
        preds = X_te_b @ weights

        ss_res = float(np.sum((y_test_vals - preds) ** 2))
        ss_tot = float(np.sum((y_test_vals - np.mean(y_test_vals)) ** 2))
        r2 = round(1.0 - ss_res / ss_tot, 4) if ss_tot > 1e-12 else 0.0
        rmse = round(float(np.sqrt(np.mean((y_test_vals - preds) ** 2))), 4)
        mae = round(float(np.mean(np.abs(y_test_vals - preds))), 4)
        algo_name = "RidgeRegression(NumPy)"
        feature_importances = sorted(
            [{"feature": n, "importance": round(float(abs(w)), 4)} for n, w in zip(feat_names, weights[1:])],
            key=lambda x: x["importance"],
            reverse=True,
        )[:10]
        artifact_path = _save_model_artifact(
            workspace_id,
            run_id,
            {"backend": "numpy_reg", "weights": weights, "schema": schema, "features": features, "target": target_column, "task_type": "regression"},
        )
        train_n, test_n = len(train_df), len(test_df)

    preview = [
        {"actual": round(float(a), 3), "predicted": round(float(p), 3), "error": round(float(a - p), 3)}
        for a, p in zip(y_test_vals[:25], preds[:25])
    ]
    return {
        "task_type": "regression",
        "algorithm": algo_name,
        "target_column": target_column,
        "feature_columns": features,
        "primary_metric_name": "R2",
        "primary_metric_value": r2,
        "metrics": {"r2": r2, "rmse": rmse, "mae": mae, "train_rows": train_n, "test_rows": test_n, "feature_importances": feature_importances},
        "predictions_preview": preview,
        "chart_data": {
            "chart_type": "line",
            "categories": [f"Sample {i + 1}" for i in range(len(preview))],
            "series": [
                {"name": f"Actual {target_column}", "data": [r["actual"] for r in preview]},
                {"name": f"Predicted {target_column}", "data": [r["predicted"] for r in preview]},
            ],
            "x_label": "Test Sample",
            "y_label": target_column,
        },
        "summary": f"Trained {algo_name} on {train_n} rows to predict '{target_column}' (R²={r2:.3f}, RMSE={rmse:,.3f}, MAE={mae:,.3f}).",
        "artifact_path": artifact_path,
    }


def run_classification(
    df: pd.DataFrame,
    target_column: str,
    feature_columns: list[str],
    algorithm: str,
    workspace_id: uuid.UUID,
    run_id: uuid.UUID,
) -> dict[str, Any]:
    if not target_column or target_column not in df.columns:
        cat_cols = [c for c in df.columns if 2 <= df[c].nunique(dropna=True) <= 15]
        if not cat_cols:
            raise HTTPException(status_code=400, detail="Select a categorical target column with 2-15 classes")
        target_column = cat_cols[0]

    features = _select_features(df, target_column, feature_columns)
    if not features:
        raise HTTPException(status_code=400, detail="Need at least one feature column")

    work = df[features + [target_column]].dropna(subset=[target_column]).copy()
    y_raw = work[target_column].astype(str)
    vc = y_raw.value_counts()
    valid_classes = vc[vc >= 2].index
    work = work[y_raw.isin(valid_classes)].reset_index(drop=True)
    if len(work) < 12 or work[target_column].nunique() < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 classes with >=2 samples each")

    labels = sorted(work[target_column].astype(str).unique().tolist())
    sk = _try_import_sklearn()
    if sk is not None:
        X = work[features]
        y = work[target_column].astype(str)
        X_train, X_test, y_train, y_test = sk["train_test_split"](
            X, y, test_size=0.25, random_state=42, stratify=y
        )
        if algorithm.lower() == "logistic_regression":
            estimator = sk["LogisticRegression"](max_iter=500)
            algo_name = "LogisticRegression"
        else:
            estimator = sk["RandomForestClassifier"](n_estimators=100, random_state=42, max_depth=10)
            algo_name = "RandomForestClassifier"
        pre = _build_sklearn_preprocessor(sk, X)
        pipe = sk["Pipeline"]([("prep", pre), ("model", estimator)])
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        acc = round(float(sk["accuracy_score"](y_test, preds)), 4)
        f1 = round(float(sk["f1_score"](y_test, preds, average="weighted", zero_division=0)), 4)
        prec = round(float(sk["precision_score"](y_test, preds, average="weighted", zero_division=0)), 4)
        rec = round(float(sk["recall_score"](y_test, preds, average="weighted", zero_division=0)), 4)
        cm = sk["confusion_matrix"](y_test, preds, labels=labels).tolist()
        y_test_list = [str(v) for v in y_test]
        preds_list = [str(v) for v in preds]
        artifact_path = _save_model_artifact(
            workspace_id,
            run_id,
            {"backend": "sklearn", "pipeline": pipe, "features": features, "target": target_column, "task_type": "classification"},
        )
    else:
        # Pure NumPy Gaussian Centroid / Ridge Classifier fallback
        rng = np.random.default_rng(42)
        perm = rng.permutation(len(work))
        split = max(2, int(len(work) * 0.75))
        train_df = work.iloc[perm[:split]]
        test_df = work.iloc[perm[split:]]
        X_train, _, schema = _encode_design_matrix(train_df, features)
        X_test, _, _ = _encode_design_matrix(test_df, features, schema=schema)
        y_train = train_df[target_column].astype(str).to_numpy()
        y_test_list = test_df[target_column].astype(str).tolist()

        # One-vs-Rest Ridge classifier
        X_tr_b = np.column_stack([np.ones(len(X_train)), X_train])
        X_te_b = np.column_stack([np.ones(len(X_test)), X_test])
        Y_oh = np.column_stack([(y_train == lbl).astype(float) for lbl in labels])
        reg_eye = np.eye(X_tr_b.shape[1]) * 1.0
        reg_eye[0, 0] = 0.0
        W = np.linalg.solve(X_tr_b.T @ X_tr_b + reg_eye, X_tr_b.T @ Y_oh)
        scores = X_te_b @ W
        preds_list = [labels[int(idx)] for idx in np.argmax(scores, axis=1)]

        correct = sum(1 for a, p in zip(y_test_list, preds_list) if a == p)
        acc = round(correct / max(len(y_test_list), 1), 4)
        lbl_to_i = {l: i for i, l in enumerate(labels)}
        cm_arr = np.zeros((len(labels), len(labels)), dtype=int)
        for a, p in zip(y_test_list, preds_list):
            cm_arr[lbl_to_i[a], lbl_to_i[p]] += 1
        cm = cm_arr.tolist()
        f1_vals, prec_vals, rec_vals, supports = [], [], [], []
        for idx in range(len(labels)):
            tp = cm_arr[idx, idx]
            fp = int(cm_arr[:, idx].sum() - tp)
            fn = int(cm_arr[idx, :].sum() - tp)
            sup = int(cm_arr[idx, :].sum())
            p_i = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            r_i = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f_i = (2 * p_i * r_i / (p_i + r_i)) if (p_i + r_i) > 0 else 0.0
            prec_vals.append(p_i)
            rec_vals.append(r_i)
            f1_vals.append(f_i)
            supports.append(sup)
        tot_sup = max(sum(supports), 1)
        prec = round(sum(v * s for v, s in zip(prec_vals, supports)) / tot_sup, 4)
        rec = round(sum(v * s for v, s in zip(rec_vals, supports)) / tot_sup, 4)
        f1 = round(sum(v * s for v, s in zip(f1_vals, supports)) / tot_sup, 4)
        algo_name = "RidgeClassifier(NumPy)"
        artifact_path = _save_model_artifact(
            workspace_id,
            run_id,
            {"backend": "numpy_clf", "weights": W, "labels": labels, "schema": schema, "features": features, "target": target_column, "task_type": "classification"},
        )

    preview = [
        {"actual": a, "predicted": p, "correct": bool(a == p)}
        for a, p in zip(y_test_list[:25], preds_list[:25])
    ]
    pred_counts = pd.Series(preds_list).value_counts()
    return {
        "task_type": "classification",
        "algorithm": algo_name,
        "target_column": target_column,
        "feature_columns": features,
        "primary_metric_name": "Accuracy",
        "primary_metric_value": acc,
        "metrics": {
            "accuracy": acc,
            "f1_weighted": f1,
            "precision_weighted": prec,
            "recall_weighted": rec,
            "labels": labels,
            "confusion_matrix": cm,
        },
        "predictions_preview": preview,
        "chart_data": {
            "chart_type": "bar",
            "categories": [str(k) for k in pred_counts.index],
            "series": [{"name": "Predicted Class Distribution", "data": [int(v) for v in pred_counts.values]}],
            "x_label": target_column,
            "y_label": "Predicted Count",
        },
        "summary": f"Trained {algo_name} on '{target_column}' ({len(labels)} classes): Accuracy={acc:.1%}, Weighted F1={f1:.3f}.",
        "artifact_path": artifact_path,
    }


def _kmeans_numpy(X_scaled: np.ndarray, k: int, max_iter: int = 100) -> tuple[np.ndarray, float]:
    rng = np.random.default_rng(42)
    init_idx = rng.choice(len(X_scaled), size=k, replace=False)
    centroids = X_scaled[init_idx].copy()
    labels = np.zeros(len(X_scaled), dtype=int)
    for _ in range(max_iter):
        dists = _pairwise_dist(X_scaled, centroids)
        new_labels = np.argmin(dists, axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for j in range(k):
            pts = X_scaled[labels == j]
            if len(pts) > 0:
                centroids[j] = pts.mean(axis=0)
    inertia = float(np.sum((X_scaled - centroids[labels]) ** 2))
    return labels, inertia


def _silhouette_numpy(X_scaled: np.ndarray, labels: np.ndarray) -> float:
    unique_labels = np.unique(labels)
    if len(unique_labels) < 2 or len(X_scaled) <= len(unique_labels):
        return 0.0
    dists = _pairwise_dist(X_scaled, X_scaled)
    s_vals = []
    for i in range(len(X_scaled)):
        lbl = labels[i]
        same = labels == lbl
        a = float(dists[i, same].sum() / max(int(same.sum()) - 1, 1)) if same.sum() > 1 else 0.0
        b = min(
            float(dists[i, labels == other].mean())
            for other in unique_labels
            if other != lbl
        )
        denom = max(a, b)
        s_vals.append((b - a) / denom if denom > 1e-12 else 0.0)
    return float(np.mean(s_vals))


def run_clustering(
    df: pd.DataFrame,
    feature_columns: list[str],
    n_clusters: int,
) -> dict[str, Any]:
    num_cols = [c for c in (feature_columns or df.columns) if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    if len(num_cols) < 2:
        raise HTTPException(status_code=400, detail="Clustering requires at least 2 numeric columns")

    work = df[num_cols].copy()
    for c in num_cols:
        work[c] = pd.to_numeric(work[c], errors="coerce").fillna(work[c].median())
    X_clean = work.to_numpy(dtype=float)
    means = X_clean.mean(axis=0)
    stds = np.where(X_clean.std(axis=0) > 1e-9, X_clean.std(axis=0), 1.0)
    X_scaled = (X_clean - means) / stds

    k = min(n_clusters, max(2, len(work) - 1))
    sk = _try_import_sklearn()
    if sk is not None:
        km = sk["KMeans"](n_clusters=k, random_state=42, n_init="auto").fit(X_scaled)
        labels = km.labels_
        inertia = float(km.inertia_)
        sil = round(float(sk["silhouette_score"](X_scaled, labels)), 4) if len(set(labels)) > 1 else 0.0
        coords = sk["PCA"](n_components=2, random_state=42).fit_transform(X_scaled)
    else:
        labels, inertia = _kmeans_numpy(X_scaled, k)
        sil = round(_silhouette_numpy(X_scaled, labels), 4)
        _, _, vt = np.linalg.svd(X_scaled - X_scaled.mean(axis=0), full_matrices=False)
        coords = (X_scaled - X_scaled.mean(axis=0)) @ vt[:2].T

    points = [[round(float(x), 4), round(float(y), 4)] for x, y in coords[:400]]
    groups = [f"Cluster {int(c)}" for c in labels[:400]]

    clustered_df = pd.DataFrame(X_clean, columns=num_cols)
    clustered_df["cluster"] = labels
    sizes = clustered_df["cluster"].value_counts().sort_index()
    preview = []
    for cid, grp in clustered_df.groupby("cluster"):
        row = {"cluster": f"Cluster {int(cid)}", "size": int(len(grp))}
        for col in num_cols[:4]:
            row[f"avg_{col}"] = round(float(grp[col].mean()), 2)
        preview.append(row)

    return {
        "task_type": "clustering",
        "algorithm": "KMeans",
        "target_column": "",
        "feature_columns": num_cols,
        "primary_metric_name": "Silhouette Score",
        "primary_metric_value": sil,
        "metrics": {
            "silhouette_score": sil,
            "n_clusters": k,
            "inertia": round(inertia, 2),
            "cluster_sizes": {f"Cluster {int(c)}": int(s) for c, s in sizes.items()},
        },
        "predictions_preview": preview,
        "chart_data": {
            "chart_type": "scatter",
            "points": points,
            "groups": groups,
            "x_label": "PCA Component 1",
            "y_label": "PCA Component 2",
        },
        "summary": f"Segmented {len(work)} records into {k} KMeans clusters using {len(num_cols)} features (Silhouette={sil:.3f}).",
        "artifact_path": "",
    }


def run_anomaly_detection(
    df: pd.DataFrame,
    feature_columns: list[str],
    contamination: float,
) -> dict[str, Any]:
    num_cols = [c for c in (feature_columns or df.columns) if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    if not num_cols:
        raise HTTPException(status_code=400, detail="Anomaly detection requires at least 1 numeric column")

    work = df[num_cols].copy()
    for c in num_cols:
        work[c] = pd.to_numeric(work[c], errors="coerce").fillna(work[c].median())
    X = work.to_numpy(dtype=float)

    sk = _try_import_sklearn()
    if sk is not None:
        X_scaled = sk["StandardScaler"]().fit_transform(X)
        iso = sk["IsolationForest"](contamination=contamination, random_state=42)
        preds = iso.fit_predict(X_scaled)
        scores = -iso.score_samples(X_scaled)
        is_anom = preds == -1
        algo_name = "IsolationForest"
    else:
        # Multivariate Robust Modified Z-Score + Mahalanobis L2 distance fallback
        med = np.median(X, axis=0)
        mad = np.median(np.abs(X - med), axis=0)
        scale = np.where(mad > 1e-9, 1.4826 * mad, np.where(X.std(axis=0) > 1e-9, X.std(axis=0), 1.0))
        z_mat = np.abs((X - med) / scale)
        scores = np.sqrt(np.mean(z_mat ** 2, axis=1))
        threshold = np.quantile(scores, 1.0 - contamination)
        is_anom = scores >= threshold
        algo_name = "RobustMultivariateZScore"

    anom_count = int(is_anom.sum())
    anom_rate = round(anom_count / max(len(df), 1) * 100, 2)

    flagged = df.copy()
    flagged["anomaly_score"] = np.round(scores, 4)
    flagged["is_anomaly"] = is_anom
    top_anoms = flagged[flagged["is_anomaly"]].sort_values("anomaly_score", ascending=False).head(25)
    preview = [
        {str(k): _json_safe(v) for k, v in rec.items()}
        for rec in top_anoms.to_dict(orient="records")
    ]

    x_col = num_cols[0]
    y_col = num_cols[1] if len(num_cols) > 1 else None
    points = [
        [round(float(flagged[x_col].iloc[i]), 4), round(float(flagged[y_col].iloc[i]) if y_col else float(scores[i]), 4)]
        for i in range(min(len(flagged), 400))
        if not pd.isna(flagged[x_col].iloc[i])
    ]
    groups = [
        "Anomaly" if bool(is_anom[i]) else "Normal"
        for i in range(min(len(flagged), 400))
        if not pd.isna(flagged[x_col].iloc[i])
    ]

    return {
        "task_type": "anomaly_detection",
        "algorithm": algo_name,
        "target_column": "",
        "feature_columns": num_cols,
        "primary_metric_name": "Anomalies Flagged",
        "primary_metric_value": float(anom_count),
        "metrics": {
            "anomaly_count": anom_count,
            "anomaly_rate_pct": anom_rate,
            "total_evaluated": int(len(df)),
            "mean_anomaly_score": round(float(scores.mean()), 4),
        },
        "predictions_preview": preview,
        "chart_data": {
            "chart_type": "scatter",
            "points": points,
            "groups": groups,
            "x_label": x_col,
            "y_label": y_col or "Anomaly Score",
        },
        "summary": f"{algo_name} flagged {anom_count} anomalies ({anom_rate}%) across {len(df)} records using {len(num_cols)} numeric features.",
        "artifact_path": "",
    }


def run_forecasting(
    df: pd.DataFrame,
    target_column: str = "",
    date_column: str = "",
    periods: int = 6,
) -> dict[str, Any]:
    if not target_column or target_column not in df.columns:
        num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        if not num_cols:
            raise HTTPException(status_code=400, detail="Forecasting requires a numeric target column")
        target_column = num_cols[0]

    if not date_column or date_column not in df.columns:
        dt_candidates = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c]) or "date" in c.lower() or "month" in c.lower()]
        date_column = dt_candidates[0] if dt_candidates else ""

    if date_column and date_column in df.columns:
        work = pd.DataFrame(
            {
                "dt": pd.to_datetime(df[date_column], errors="coerce", format="mixed"),
                "val": pd.to_numeric(df[target_column], errors="coerce"),
            }
        ).dropna()
        if work.empty:
            raise HTTPException(status_code=400, detail="No valid date/value pairs for forecasting")
        work = work.sort_values("dt")
        work["period"] = work["dt"].dt.to_period("M")
        series = work.groupby("period")["val"].sum()
        labels = [str(p) for p in series.index]
        last_period = series.index[-1]
        future_labels = [str(last_period + i) for i in range(1, periods + 1)]
        y_hist = series.values.astype(float)
    else:
        y_hist = pd.to_numeric(df[target_column], errors="coerce").dropna().values.astype(float)
        labels = [f"T{i + 1}" for i in range(len(y_hist))]
        future_labels = [f"T+{i}" for i in range(1, periods + 1)]

    if len(y_hist) < 3:
        raise HTTPException(status_code=400, detail="Need at least 3 time periods for forecasting")

    algo_used = "HoltExponentialSmoothing"
    try:
        if len(y_hist) >= 6:
            from statsmodels.tsa.holtwinters import ExponentialSmoothing

            model = ExponentialSmoothing(y_hist, trend="add", initialization_method="estimated").fit(optimized=True)
            fitted = model.fittedvalues
            forecast_vals = model.forecast(periods)
        else:
            raise ValueError("Short series fallback to linear trend")
    except Exception:
        algo_used = "LinearTrendRegression"
        idx = np.arange(len(y_hist), dtype=float)
        slope, intercept = np.polyfit(idx, y_hist, 1)
        fitted = slope * idx + intercept
        future_idx = np.arange(len(y_hist), len(y_hist) + periods, dtype=float)
        forecast_vals = slope * future_idx + intercept

    rmse = round(float(np.sqrt(np.mean((y_hist - fitted) ** 2))), 3)
    mae = round(float(np.mean(np.abs(y_hist - fitted))), 3)
    std_err = float(np.std(y_hist - fitted)) if len(y_hist) > 1 else 0.0

    preview = [
        {
            "period": lbl,
            "forecast": round(float(val), 2),
            "lower_95": round(float(val - 1.96 * std_err), 2),
            "upper_95": round(float(val + 1.96 * std_err), 2),
        }
        for lbl, val in zip(future_labels, forecast_vals)
    ]

    all_categories = labels + future_labels
    hist_series = [round(float(v), 2) for v in y_hist] + [None] * periods
    fc_series = [None] * (len(y_hist) - 1) + [round(float(y_hist[-1]), 2)] + [round(float(v), 2) for v in forecast_vals]

    return {
        "task_type": "forecasting",
        "algorithm": algo_used,
        "target_column": target_column,
        "feature_columns": [date_column] if date_column else [],
        "primary_metric_name": "RMSE",
        "primary_metric_value": rmse,
        "metrics": {"rmse": rmse, "mae": mae, "history_periods": len(y_hist), "forecast_periods": periods},
        "predictions_preview": preview,
        "chart_data": {
            "chart_type": "line",
            "categories": all_categories,
            "series": [
                {"name": f"Historical {target_column}", "data": hist_series},
                {"name": f"Forecast {target_column}", "data": fc_series},
            ],
            "x_label": date_column or "Period",
            "y_label": target_column,
        },
        "summary": (
            f"Forecasted next {periods} periods of '{target_column}' using {algo_used} "
            f"(fit RMSE={rmse:,.2f}). Next period estimate: {preview[0]['forecast']:,.2f}."
        ),
        "artifact_path": "",
    }


def predict_from_saved_model(artifact_path: str, features_input: dict[str, Any]) -> dict[str, Any]:
    path = Path(artifact_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Saved model artifact not found")
    bundle = joblib.load(path)
    feature_cols: list[str] = bundle["features"]
    row = {col: features_input.get(col, None) for col in feature_cols}
    X_df = pd.DataFrame([row])

    if bundle.get("backend") == "sklearn":
        pipe = bundle["pipeline"]
        pred = pipe.predict(X_df)[0]
        result: dict[str, Any] = {"target": bundle["target"], "prediction": _json_safe(pred)}
        if hasattr(pipe, "predict_proba"):
            try:
                probs = pipe.predict_proba(X_df)[0]
                classes = [str(c) for c in pipe.classes_]
                result["probabilities"] = {c: round(float(p), 4) for c, p in zip(classes, probs)}
            except Exception:
                pass
        return result

    X_mat, _, _ = _encode_design_matrix(X_df, feature_cols, schema=bundle["schema"])
    X_b = np.column_stack([np.ones(len(X_mat)), X_mat])
    if bundle.get("backend") == "numpy_reg":
        pred_val = float((X_b @ bundle["weights"])[0])
        return {"target": bundle["target"], "prediction": round(pred_val, 4)}

    scores = (X_b @ bundle["weights"])[0]
    labels = bundle["labels"]
    best_lbl = labels[int(np.argmax(scores))]
    exp_s = np.exp(scores - np.max(scores))
    probs = exp_s / exp_s.sum()
    return {
        "target": bundle["target"],
        "prediction": best_lbl,
        "probabilities": {lbl: round(float(p), 4) for lbl, p in zip(labels, probs)},
    }
