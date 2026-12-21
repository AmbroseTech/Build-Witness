from fastapi import APIRouter

from app.api.v1 import (
    activities_stories,
    analytics_strategist_public_billing,
    auth,
    content_publishing,
    integrations,
    projects,
    workspaces,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(projects.router)
api_router.include_router(integrations.router)
api_router.include_router(activities_stories.router)
api_router.include_router(content_publishing.router)
api_router.include_router(analytics_strategist_public_billing.router)
