from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> parents[2] is the backend folder
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Cogniviz"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://cogniviz_user:change_this_password@localhost:5432/cogniviz_db"
    secret_key: str = "cogniviz-dev-secret-key-please-override-in-production-env"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 120

    frontend_origin: str = "http://localhost:5173"

    storage_dir: Path = Path("../storage")
    max_upload_mb: int = 50
    max_preview_rows: int = 500
    max_chart_points: int = 2000

    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""

    @property
    def resolved_storage_dir(self) -> Path:
        path = self.storage_dir
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        (path / "uploads").mkdir(parents=True, exist_ok=True)
        (path / "reports").mkdir(parents=True, exist_ok=True)
        return path

    @property
    def cors_origins(self) -> list[str]:
        origins = [o.strip() for o in self.frontend_origin.split(",") if o.strip()]
        for fallback in ("http://localhost:5173", "http://127.0.0.1:5173"):
            if fallback not in origins:
                origins.append(fallback)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
