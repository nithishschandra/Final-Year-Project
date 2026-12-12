import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.schemas.system import HealthResponse

router = APIRouter(tags=["System"])
logger = logging.getLogger("cogniviz.health")


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:  # noqa: BLE001 - health check must never crash
        logger.exception("Database health check failed")
        db_status = "unreachable"

    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        app=settings.app_name,
        environment=settings.app_env,
        database=db_status,
    )
