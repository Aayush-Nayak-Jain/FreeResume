"""Multi-Version Resume Intelligence API Endpoints (Module 10 / Phase 7)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.core.config import settings
from app.core.rate_limiter import ai_rate_limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.resume import ResumeResponse
from app.schemas.version_intelligence import (
    ConsistencyCheckRequest,
    ConsistencyReport,
    ResumeHistoryResponse,
    VersionCompareRequest,
    VersionCompareResponse,
    VersionDiffRequest,
    VersionDiffResponse,
    VersionGenerateRequest,
    VersionGenerateResponse,
)
from app.services.version_intelligence_service import VersionIntelligenceService

router = APIRouter(prefix="/versions", tags=["Multi-Version Intelligence (Module 10)"])


def check_version_rate_limit(user_id: uuid.UUID) -> None:
    """Enforces per-candidate rate limits on multi-version intelligence endpoints."""
    key = f"ai_ver_{user_id}"
    if not ai_rate_limiter.is_allowed(key, settings.rate_limit_ai_per_minute, window_seconds=60):
        retry_after = ai_rate_limiter.get_retry_after(key, window_seconds=60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Please try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post(
    "/generate",
    response_model=VersionGenerateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a role-specific resume version from the master profile",
)
async def generate_role_version(
    req: VersionGenerateRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> VersionGenerateResponse:
    """
    Creates a role-specific resume version (e.g., Data Scientist, Backend Engineer)
    grounded strictly in the candidate's verified master profile facts.
    """
    check_version_rate_limit(current_user.id)
    return await VersionIntelligenceService.generate_role_version(
        db=db,
        user=current_user,
        request=req,
    )


@router.post(
    "/compare",
    response_model=VersionCompareResponse,
    status_code=status.HTTP_200_OK,
    summary="Compare existing resume versions against a Job Description",
)
async def compare_versions(
    req: VersionCompareRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> VersionCompareResponse:
    """
    Evaluates all (or selected) resume versions against a target JD, ranks them by
    match score and skill coverage, and recommends either the closest existing fit
    or creating a new role-specific version.
    """
    check_version_rate_limit(current_user.id)
    return await VersionIntelligenceService.compare_versions(
        db=db,
        user_id=current_user.id,
        request=req,
    )


@router.post(
    "/consistency-check",
    response_model=ConsistencyReport,
    status_code=status.HTTP_200_OK,
    summary="Audit factual consistency across resume versions and master profile",
)
async def check_consistency(
    req: ConsistencyCheckRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ConsistencyReport:
    """
    Verifies that no resume version contradicts the master profile or another version
    on employers, employment dates, degrees, certifications, or verified skills.
    """
    return await VersionIntelligenceService.check_consistency(
        db=db,
        user=current_user,
        request=req,
    )


@router.post(
    "/diff",
    response_model=VersionDiffResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute structured diff between two resume versions",
)
async def diff_versions(
    req: VersionDiffRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> VersionDiffResponse:
    """Returns summary, skills, projects, experience, and section-order diffs."""
    return await VersionIntelligenceService.compute_diff(
        db=db,
        user_id=current_user.id,
        request=req,
    )


@router.get(
    "/{resume_id}/history",
    response_model=ResumeHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get immutable revision history for a resume",
)
async def get_resume_history(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeHistoryResponse:
    """Retrieves immutable version snapshots for the specified resume."""
    return await VersionIntelligenceService.get_resume_history(
        db=db,
        user_id=current_user.id,
        resume_id=resume_id,
    )


@router.post(
    "/{resume_id}/restore",
    response_model=ResumeResponse,
    status_code=status.HTTP_200_OK,
    summary="Restore a soft-deleted resume document",
)
async def restore_resume(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Restores a previously soft-deleted resume owned by the authenticated user."""
    return await VersionIntelligenceService.restore_resume(
        db=db,
        user_id=current_user.id,
        resume_id=resume_id,
    )
