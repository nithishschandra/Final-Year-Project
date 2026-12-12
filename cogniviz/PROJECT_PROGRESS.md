# Cogniviz Project Progress

**Current Status:** Complete full-stack application implemented, built, and verified (awaiting local PostgreSQL database user/password initialization on this Windows host to connect live DB persistence).

## Completed Features
- **Authentication & RBAC:** Registration, Login, Logout, JWT Bearer Auth, Bcrypt hashing, Profile update, Password change, Role seeding (`admin`, `analyst`, `viewer`), Workspace member isolation.
- **Workspaces & Activity History:** Multi-workspace switcher, workspace creation, member assignment, overview metrics, real-time `analytics_history` audit trail.
- **Data Source Manager:** CSV/Excel ingestion + PostgreSQL, MySQL, Microsoft SQL Server, and REST API connectors with Fernet-encrypted credential storage, connection testing, and strict read-only SQL validation.
- **Automated Data Ingestion & Versioning:** File extension & size validation (`MAX_UPLOAD_MB`), semantic type detection (`numeric`, `categorical`, `datetime`, `boolean`, `text`, `identifier`, `geo`), pagination/search preview, version history, clean deletion.
- **Automated Data Profiling:** Missing values, duplicate rows, IQR outliers, distribution histograms, categorical top-values, Pearson correlation matrix, column relationships, quality score.
- **Data Preparation Studio:** Non-destructive pipeline supporting missing-value imputation, row dropping, deduplication, renaming, casting, filtering, sorting, min-max/z-score normalization, label/one-hot encoding, column deletion, and AST-safe calculated columns with live preview and version creation.
- **Visualization Studio & Intelligent Recommendations:** 11 chart types (`bar`, `line`, `area`, `pie`, `doughnut`, `scatter`, `histogram`, `heatmap`, `box`, `kpi`, `geo`) rendered with Apache ECharts and Plotly.js, plus automated chart recommendations.
- **Automatic Dashboard Generator & Editor:** 1-click KPI + chart generation, 12-column React Grid Layout drag-and-drop/resize, global categorical & date-range filters, widget CRUD, duplication, PostgreSQL persistence, PDF export.
- **Natural Language Analytics:** Configurable LLM provider planner + deterministic NLP analytical fallback executing safe read-only Pandas operations with chart & table responses and query history.
- **AI Insights Engine:** Grounded findings covering data quality, growth/declining trends, segment leaders, correlations, anomalies, and recommendations.
- **Predictive Analytics & ML Studio:** Regression, Classification, KMeans Clustering, Anomaly Detection, Time-Series Forecasting, model evaluation metrics, feature importances, interactive what-if predictions, and persisted `model_runs`.
- **Report Center:** Downloadable PDF (ReportLab) and Excel `.xlsx` (OpenPyXL) reports combining executive summaries, profiling stats, dashboard snapshots, and data previews.
- **17 Complete Frontend Pages:** Login, Registration, Main Overview, Workspace, Create Hub, Data Source Manager, Dataset Explorer, Data Prep Studio, Visualization Studio, AI Analytics Chat, AI Insights, Predictive Analytics, Dashboard Editor, Saved Dashboards, Report Center, User Profile, Settings.

## Database Migrations
- `0001_baseline`: Baseline connectivity revision.
- `0002_cogniviz_core_schema`: Creates all 15 tables (`roles`, `users`, `user_preferences`, `workspaces`, `workspace_members`, `data_sources`, `datasets`, `dataset_versions`, `visualizations`, `dashboards`, `dashboard_widgets`, `reports`, `analytics_queries`, `analytics_history`, `model_runs`) with UUID PKs, FKs, indexes, and unique constraints.

## Environment Notes & Workarounds
- **Windows Application Control (`scikit-learn` / `statsmodels` C extensions):** On this Windows 11 host, OS Application Control blocks certain `.pyd` DLLs (`_cyutility` in `scikit-learn` and `_univariate` in `statsmodels`). `app/ml/predictive_engine.py` lazy-imports `scikit-learn` and `statsmodels` and automatically falls back to equivalent pure-NumPy/Pandas implementations (Ridge Regression, One-vs-Rest Ridge Classifier, Lloyd's KMeans + Exact Silhouette + SVD PCA, Robust Multivariate Z-Score Anomaly Detection, Linear Trend Forecasting) so all 5 ML workflows run without crashing.
- **PostgreSQL Credentials:** `postgresql-x64-19` is running on `localhost:5432`, but `cogniviz_user` requires database creation / password alignment (`cogniviz/backend/.env` + `alembic upgrade head`).

## Test Results
- **Backend (`python -m pytest tests/test_engines.py tests/test_api_routes.py -q`):** `10 passed, 1 skipped` (7 engine/ML/security/reporting unit tests + 2 API route/auth-guard tests passed; 1 live PostgreSQL E2E test skipped because PostgreSQL credentials are not yet configured in the environment).
- **Frontend (`npm.cmd run build`):** `tsc --noEmit && vite build` passed (`2292` modules built cleanly).
- **Frontend (`npm.cmd test`):** `3 passed (3)` (`src/__tests__/App.test.tsx`).

## Created & Updated Key Files
- Backend: `app/core/config.py`, `app/core/security.py`, `app/api/deps.py`, `app/models/{auth,workspace,data,bi,analytics}.py`, `app/schemas/{auth,workspace,data,bi}.py`, `app/services/{auth_service,workspace_service,dataset_service,data_source_service}.py`, `app/engines/{profiling_engine,preparation_engine,visualization_engine,dashboard_generator,nl_analytics_engine,insights_engine,reporting_engine}.py`, `app/ml/predictive_engine.py`, `app/api/v1/{auth,workspaces,data_sources,datasets,visualizations,dashboards,analytics,ml,reports,router}.py`, `alembic/versions/0002_cogniviz_core_schema.py`, `tests/{test_engines.py,test_api_routes.py}`, `Dockerfile`.
- Frontend: `src/types/index.ts`, `src/services/{api.ts,cognivizService.ts}`, `src/stores/authStore.ts`, `src/layouts/AppLayout.tsx`, `src/components/charts/ChartRenderer.tsx`, `src/components/common/DatasetSelector.tsx`, all 17 page modules in `src/pages/`, `src/App.tsx`, `src/__tests__/App.test.tsx`, `vite.config.ts`, `Dockerfile`.
- Root: `docker-compose.yml`, `.env.example`, `README.md`, `docs/ARCHITECTURE.md`, `PROJECT_PROGRESS.md`.
