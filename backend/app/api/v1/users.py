"""User Privacy & 'Delete My Data' API Endpoints (Module 8 / Phase 8)."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.privacy import (
    DataDeletionRequest,
    DataDeletionResponse,
    PrivacySummaryResponse,
)
from app.services.privacy_service import PrivacyService

router = APIRouter(prefix="/users", tags=["Privacy & Data Erasure (Module 8)"])


@router.get(
    "/me/privacy",
    response_model=PrivacySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect stored personal data inventory and encryption status",
)
async def get_my_privacy_summary(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PrivacySummaryResponse:
    """Returns counts of all data artifacts stored for the authenticated user."""
    return await PrivacyService.get_privacy_summary(db=db, user=current_user)


@router.delete(
    "/me",
    response_model=DataDeletionResponse,
    status_code=status.HTTP_200_OK,
    summary="Permanently delete my account and all associated data",
)
async def delete_my_data(
    req: DataDeletionRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> DataDeletionResponse:
    """
    Executes complete cascading erasure of user profile, resumes (including versions
    and soft-deleted items), job descriptions, evaluations, optimizations, embeddings,
    and temp files, leaving only an anonymized audit log entry.
    """
    client_ip = request.client.host if request.client else None
    return await PrivacyService.delete_all_user_data(
        db=db,
        user=current_user,
        confirm=req.confirm_permanent_deletion,
        client_ip=client_ip,
    )
