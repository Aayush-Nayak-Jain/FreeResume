"""Resume Optimization API Endpoints (Module 7 / Phase 6)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.core.config import settings
from app.core.rate_limiter import ai_rate_limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.optimization import (
    OptimizationApplyRequest,
    OptimizationApplyResponse,
    OptimizationGenerateRequest,
    OptimizationResponse,
    OptimizationReviewRequest,
    OptimizationSummaryResponse,
)
from app.services.ai.exceptions import AIUnavailableException
from app.services.optimization_service import OptimizationService

router = APIRouter(prefix="/optimizations", tags=["Resume Optimization (Module 7)"])


def check_optimization_rate_limit(user_id: uuid.UUID) -> None:
    """Enforces per-candidate rate limits on AI optimization operations."""
    key = f"ai_opt_{user_id}"
    if not ai_rate_limiter.is_allowed(key, settings.rate_limit_ai_per_minute, window_seconds=60):
        retry_after = ai_rate_limiter.get_retry_after(key, window_seconds=60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded for AI optimization. Please try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post(
    "/generate",
    response_model=OptimizationResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate fact-grounded resume optimization suggestions",
)
async def generate_optimizations(
    req: OptimizationGenerateRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> OptimizationResponse:
    """
    Generates rewrite, skill-surfacing, summary tailoring, and reordering proposals.
    Enforces Section 7 AI Integrity Rules and leaves the original resume untouched
    until the candidate explicitly approves and applies changes.
    """
    check_optimization_rate_limit(current_user.id)
    try:
        return await OptimizationService.generate_optimization(
            db=db,
            user_id=current_user.id,
            request=req,
        )
    except AIUnavailableException as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.get(
    "",
    response_model=list[OptimizationSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List optimization sessions for authenticated user",
)
async def list_optimizations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[OptimizationSummaryResponse]:
    """Retrieves optimization sessions owned by the current candidate."""
    return await OptimizationService.list_optimizations(
        db=db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{optimization_id}",
    response_model=OptimizationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get optimization session details",
)
async def get_optimization(
    optimization_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> OptimizationResponse:
    """Retrieves full optimization session with IDOR protection."""
    return await OptimizationService.get_optimization(
        db=db,
        user_id=current_user.id,
        optimization_id=optimization_id,
    )


@router.post(
    "/{optimization_id}/review",
    response_model=OptimizationResponse,
    status_code=status.HTTP_200_OK,
    summary="Record candidate approve/reject decisions on suggestions",
)
async def review_optimizations(
    optimization_id: uuid.UUID,
    req: OptimizationReviewRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> OptimizationResponse:
    """Updates candidate approval/rejection decisions without modifying the resume."""
    return await OptimizationService.review_suggestions(
        db=db,
        user_id=current_user.id,
        optimization_id=optimization_id,
        request=req,
    )


@router.post(
    "/{optimization_id}/apply",
    response_model=OptimizationApplyResponse,
    status_code=status.HTTP_200_OK,
    summary="Apply explicitly approved optimizations to a new resume version",
)
async def apply_optimizations(
    optimization_id: uuid.UUID,
    req: OptimizationApplyRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> OptimizationApplyResponse:
    """
    Human Approval Gate: applies ONLY explicitly approved suggestions into a new
    ResumeVersion, preserving the previous version intact.
    """
    return await OptimizationService.apply_optimizations(
        db=db,
        user_id=current_user.id,
        optimization_id=optimization_id,
        request=req,
    )


@router.delete(
    "/{optimization_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete optimization session",
)
async def delete_optimization(
    optimization_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Deletes an optimization session with IDOR ownership check."""
    await OptimizationService.delete_optimization(
        db=db,
        user_id=current_user.id,
        optimization_id=optimization_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
