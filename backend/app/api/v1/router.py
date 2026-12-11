from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    analytics,
    auth,
    careers,
    dashboard,
    dev,
    health,
    interview,
    jobpilot,
    learning,
    lessons,
    portfolio,
    profile,
    resources,
    system,
)
from app.core.config import get_settings

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(profile.skills_router)
api_router.include_router(dashboard.router)
api_router.include_router(system.router)
api_router.include_router(careers.router)
api_router.include_router(learning.router)
api_router.include_router(lessons.router)
api_router.include_router(resources.router)
api_router.include_router(portfolio.router)
api_router.include_router(interview.router)
api_router.include_router(jobpilot.router)
api_router.include_router(analytics.router)

if get_settings().environment == "development":
    api_router.include_router(dev.router)
