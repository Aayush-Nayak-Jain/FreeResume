"""Main API v1 Router Registration."""

from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.evaluations import router as evaluations_router
from app.api.v1.health import router as health_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.optimizations import router as optimizations_router
from app.api.v1.profile import router as profile_router
from app.api.v1.resumes import router as resumes_router
from app.api.v1.users import router as users_router
from app.api.v1.versions import router as versions_router

api_v1_router = APIRouter(prefix="/api/v1")

# Register feature sub-routers
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(profile_router)
api_v1_router.include_router(resumes_router)
api_v1_router.include_router(jobs_router)
api_v1_router.include_router(evaluations_router)
api_v1_router.include_router(optimizations_router)
api_v1_router.include_router(versions_router)
