from fastapi import APIRouter

from app.api.routes import (
    analytics,
    auth,
    excel,
    foods,
    ml,
    recommendations,
    records,
    reports,
    settings,
    staff,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(staff.router)
api_router.include_router(foods.router)
api_router.include_router(records.router)
api_router.include_router(excel.router)
api_router.include_router(analytics.router)
api_router.include_router(ml.router)
api_router.include_router(recommendations.router)
api_router.include_router(reports.router)
api_router.include_router(settings.router)

