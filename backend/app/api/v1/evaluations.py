"""AI Evaluation Engine API Endpoints (Module 6)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.core.config import settings
from app.core.rate_limiter import ai_rate_limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.evaluation import (
    EvaluationCreateRequest,
    EvaluationResponse,
    EvaluationSummaryResponse,
)
from app.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/evaluations", tags=["AI Evaluation Engine (Module 6)"])


def check_ai_rate_limit(user_id: uuid.UUID) -> None:
    """Enforces per-candidate rate limits on AI evaluation operations."""
    key = f"ai_eval_{user_id}"
    if not ai_rate_limiter.is_allowed(key, settings.rate_limit_ai_per_minute, window_seconds=60):
        retry_after = ai_rate_limiter.get_retry_after(key, window_seconds=60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded for AI evaluation. Please try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post(
    "/evaluate",
    response_model=EvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate compatibility between a Resume and a Job Description",
)
async def evaluate_resume(
    req: EvaluationCreateRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> EvaluationResponse:
    """
    Executes deep AI resume evaluation against a target Job Description.
    Calculates:
    - Composite weighted compatibility score (configurable weights)
    - Skill gap analysis (Strong / Partial / Missing)
    - Evidence quality analysis (Weak / Better / Strong)
    - Recruiter attention heatmap (AI-derived salience estimate)
    - Fact-grounded actionable recommendations (strictly zero hallucinated claims)
    """
    check_ai_rate_limit(current_user.id)
    return await EvaluationService.run_evaluation(
        db=db,
        user_id=current_user.id,
        request=req,
    )


@router.get(
    "",
    response_model=list[EvaluationSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List all evaluations performed by authenticated user",
)
async def list_evaluations(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[EvaluationSummaryResponse]:
    """Retrieves paginated evaluation reports for current user."""
    return await EvaluationService.list_evaluations(
        db=db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{evaluation_id}",
    response_model=EvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get single evaluation report by ID",
)
async def get_evaluation(
    evaluation_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> EvaluationResponse:
    """Retrieves full evaluation report. Enforces IDOR security check."""
    return await EvaluationService.get_evaluation(
        db=db,
        user_id=current_user.id,
        evaluation_id=evaluation_id,
    )


@router.delete(
    "/{evaluation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete evaluation report",
)
async def delete_evaluation(
    evaluation_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Deletes evaluation report. Enforces IDOR security check."""
    await EvaluationService.delete_evaluation(
        db=db,
        user_id=current_user.id,
        evaluation_id=evaluation_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
