# Cogniviz System Architecture

## 1. Platform Overview
Cogniviz is an AI-powered automated Business Intelligence and Data Visualization platform built with:
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, Zustand, Apache ECharts, Plotly.js, React Grid Layout, Lucide React
- **Backend**: Python, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, Pandas, NumPy, OpenPyXL, Scikit-learn, Statsmodels, ReportLab
- **Database**: PostgreSQL with Psycopg v3, UUID primary keys, JSONB analytical metadata, and Alembic migrations

## 2. Backend Module Layout
- `app/api/v1/`: Versioned REST endpoints (`/api/v1/auth`, `/workspaces`, `/data-sources`, `/datasets`, `/visualizations`, `/dashboards`, `/analytics`, `/ml`, `/reports`, `/health`)
- `app/core/`: Settings (`config.py`), password hashing + JWT + Fernet secret encryption (`security.py`), logging (`logging_config.py`)
- `app/models/`: 15 normalized SQLAlchemy ORM models (`roles`, `users`, `user_preferences`, `workspaces`, `workspace_members`, `data_sources`, `datasets`, `dataset_versions`, `visualizations`, `dashboards`, `dashboard_widgets`, `reports`, `analytics_queries`, `analytics_history`, `model_runs`)
- `app/services/`: Auth, workspace RBAC & audit logging, dataset ingestion/versioning, external SQL/REST connectors with read-only SQL validation
- `app/engines/`:
  - `profiling_engine.py`: Missing values, duplicates, IQR outliers, distributions, Pearson correlations, quality scoring
  - `preparation_engine.py`: Non-destructive cleaning & AST-safe calculated columns
  - `visualization_engine.py`: 11 chart types + intelligent recommendation scoring
  - `dashboard_generator.py`: Automated KPI + layout + insight synthesis
  - `nl_analytics_engine.py`: Configurable LLM planner + deterministic analytical fallback (never executes raw AI SQL)
  - `insights_engine.py`: Grounded trend, correlation, anomaly, and recommendation engine
  - `reporting_engine.py`: PDF (ReportLab) & Excel (OpenPyXL) generators
- `app/ml/predictive_engine.py`: Regression, Classification, KMeans Clustering, IsolationForest Anomaly Detection, and Holt/Linear Time-Series Forecasting

## 3. Security Controls
- Bcrypt password hashing (`rounds=12`)
- Signed HS256 JWT access tokens
- Workspace membership & role checks (`owner`, `admin`, `analyst`, `viewer`)
- Fernet symmetric encryption for external database passwords and LLM API keys
- Read-only SQL validation blocking DDL/DML, comments, and multi-statement queries
- Configurable upload size limits (`MAX_UPLOAD_MB`)
