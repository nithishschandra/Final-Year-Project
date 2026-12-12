from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    auth,
    dashboards,
    data_sources,
    datasets,
    health,
    ml,
    reports,
    visualizations,
    workspaces,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(data_sources.router)
api_router.include_router(datasets.router)
api_router.include_router(visualizations.router)
api_router.include_router(dashboards.router)
api_router.include_router(analytics.router)
api_router.include_router(ml.router)
api_router.include_router(reports.router)
