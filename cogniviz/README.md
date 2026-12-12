# Cogniviz

AI-Powered Automated Business Intelligence and Data Visualization Platform.

This archive contains **Phase 1 – Foundation**:
- FastAPI backend connected to PostgreSQL through SQLAlchemy and Alembic
- React + TypeScript + Vite frontend with Tailwind CSS
- A health check that proves frontend, backend and database communicate

## Quick start (Windows PowerShell)

### 1. Create the database
Open "SQL Shell (psql)", press Enter for the defaults, enter your postgres password, then run:

    CREATE USER cogniviz_user WITH PASSWORD 'change_this_password';
    CREATE DATABASE cogniviz_db OWNER cogniviz_user;
    GRANT ALL PRIVILEGES ON DATABASE cogniviz_db TO cogniviz_user;
    \q

### 2. Backend
    cd backend
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    copy .env.example .env
    # Edit .env: set DATABASE_URL password and a SECRET_KEY
    # Generate a key with: python -c "import secrets; print(secrets.token_urlsafe(48))"
    alembic upgrade head
    uvicorn app.main:app --reload --port 8000

Check http://localhost:8000/docs and call GET /api/v1/health.

Run tests (venv active, in backend folder):

    pytest -q

### 3. Frontend (new terminal, from the project root)
    cd frontend
    npm.cmd install
    npm.cmd run dev

Open http://localhost:5173. The page should show "Backend connection: ok" and "Database: connected".

## Layout
    backend/   FastAPI application, Alembic migrations, tests
    frontend/  React + TypeScript application
    storage/   Uploaded files and generated reports (kept out of git)
    docs/      Documentation
