# Cogniviz

**Cogniviz: AI-Powered Automated Business Intelligence and Data Visualization Platform**  
*(Anna University — Final Year B.Tech Artificial Intelligence and Data Science)*

## Technology Stack
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, Zustand, Apache ECharts, Plotly.js, React Grid Layout, Lucide React
- **Backend:** Python, FastAPI, Uvicorn, Pydantic, SQLAlchemy, Alembic, Pandas, NumPy, OpenPyXL, Scikit-learn, Statsmodels, ReportLab
- **Database:** PostgreSQL + Psycopg + Alembic Migrations
- **Testing:** Pytest, React Testing Library + Vitest

## Quick Start (Windows 11 PowerShell)

### 1. Create the PostgreSQL Database
Open **SQL Shell (psql)**, press Enter for defaults, enter your `postgres` password, then run:

```sql
CREATE USER cogniviz_user WITH PASSWORD 'change_this_password';
CREATE DATABASE cogniviz_db OWNER cogniviz_user;
GRANT ALL PRIVILEGES ON DATABASE cogniviz_db TO cogniviz_user;
\q
```

### 2. Backend Setup & Run
```powershell
cd cogniviz\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
# Edit .env: set DATABASE_URL password and a strong SECRET_KEY
# Generate a secret key: python -c "import secrets; print(secrets.token_urlsafe(48))"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- Swagger API Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/api/v1/health

Run backend tests:
```powershell
python -m pytest -q
```

### 3. Frontend Setup & Run (new terminal)
```powershell
cd cogniviz\frontend
npm.cmd install
npm.cmd run dev
```

- Open http://localhost:5173 in your browser.

Run frontend typecheck, build, and tests:
```powershell
npm.cmd run typecheck
npm.cmd run build
npm.cmd test
```

### 4. Docker Compose (Optional)
```powershell
cd cogniviz
docker compose up --build
```

## Project Layout
```
cogniviz/
  backend/     FastAPI API, engines, ML pipeline, Alembic migrations, pytest suite
  frontend/    React + TypeScript + ECharts + Plotly + React Grid Layout UI
  storage/     Uploaded datasets, ML artifacts, generated PDF/Excel reports
  docs/        Architecture and technical documentation
```
