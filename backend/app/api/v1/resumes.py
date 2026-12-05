"""Resume Management API Endpoints (Module 3)."""

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.parser import ParsedResumeResponse
from app.schemas.resume import (
    ResumeCreateRequest,
    ResumeListResponse,
    ResumeResponse,
    ResumeUpdateRequest,
)
from app.services.export_service import ResumeExportService
from app.services.parser_service import ParserService
from app.services.resume_service import ResumeService

router = APIRouter(prefix="/resumes", tags=["Resume Management"])


@router.get(
    "",
    response_model=list[ResumeListResponse],
    status_code=status.HTTP_200_OK,
    summary="List all resumes for authenticated user",
)
async def list_resumes(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[ResumeListResponse]:
    """Retrieves all master and tailored resumes owned by the current candidate."""
    return await ResumeService.list_resumes(db=db, user_id=current_user.id)


@router.post(
    "",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new resume document",
)
async def create_resume(
    req: ResumeCreateRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Creates a new resume document and initializes revision version 1."""
    resume = await ResumeService.create_resume(db=db, user_id=current_user.id, req=req)
    return ResumeService.to_response_dto(resume)


@router.post(
    "/parse",
    response_model=ParsedResumeResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload and parse a resume document (PDF/DOCX)",
)
async def parse_resume_document(
    file: UploadFile = File(..., description="Resume document in PDF or DOCX format"),
    current_user: User = Depends(get_current_active_user),
) -> ParsedResumeResponse:
    """Parses an untrusted resume file into structured JSON with magic-bytes validation."""
    content = await file.read()
    return ParserService.parse_document_bytes(
        file_bytes=content,
        filename=file.filename or "resume.pdf",
        content_type=file.content_type,
        user_id=current_user.id,
    )


@router.post(
    "/upload-and-create",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload, parse, and persist a new resume document",
)
async def upload_and_create_resume(
    file: UploadFile = File(..., description="Resume document in PDF or DOCX format"),
    title: str | None = Form(default=None, description="Optional custom title for resume"),
    is_master: bool = Form(
        default=False, description="Whether this resume becomes the master profile"
    ),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Uploads, validates, parses, and creates a new Resume record with Version 1."""
    content = await file.read()
    resume, _ = await ParserService.parse_and_create_resume(
        db=db,
        user_id=current_user.id,
        file_bytes=content,
        filename=file.filename or "resume.pdf",
        content_type=file.content_type,
        custom_title=title,
        is_master=is_master,
    )
    return ResumeService.to_response_dto(resume)


@router.get(
    "/{resume_id}",
    response_model=ResumeResponse,
    status_code=status.HTTP_200_OK,
    summary="Get resume document details",
)
async def get_resume(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Fetches full structured resume details with zero-trust IDOR ownership verification."""
    resume = await ResumeService.get_resume_by_id(
        db=db, resume_id=resume_id, user_id=current_user.id
    )
    return ResumeService.to_response_dto(resume)


@router.put(
    "/{resume_id}",
    response_model=ResumeResponse,
    status_code=status.HTTP_200_OK,
    summary="Update resume structured content",
)
async def update_resume(
    resume_id: uuid.UUID,
    req: ResumeUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    """Updates resume sections and automatically increments revision version number."""
    updated = await ResumeService.update_resume(
        db=db, resume_id=resume_id, user_id=current_user.id, req=req
    )
    return ResumeService.to_response_dto(updated)


@router.delete(
    "/{resume_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a resume document",
)
async def delete_resume(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Permanently deletes a resume and its revision versions with ownership check."""
    await ResumeService.delete_resume(db=db, resume_id=resume_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _render_export_response(
    structured_data: dict[str, Any],
    title: str,
    export_format: Literal["pdf", "docx", "print"],
) -> Response:
    if export_format == "pdf":
        content = ResumeExportService.export_pdf(structured_data)
        fname = ResumeExportService.safe_download_filename(title, "pdf")
        return Response(
            content=content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{fname}"',
                "X-Content-Type-Options": "nosniff",
            },
        )
    if export_format == "docx":
        content = ResumeExportService.export_docx(structured_data)
        fname = ResumeExportService.safe_download_filename(title, "docx")
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": f'attachment; filename="{fname}"',
                "X-Content-Type-Options": "nosniff",
            },
        )
    html_out = ResumeExportService.export_print_html(structured_data)
    return Response(
        content=html_out,
        media_type="text/html; charset=utf-8",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get(
    "/{resume_id}/export",
    status_code=status.HTTP_200_OK,
    summary="Export a saved resume as ATS-safe PDF, DOCX, or Print HTML",
)
async def export_resume(
    resume_id: uuid.UUID,
    format: Literal["pdf", "docx", "print"] = Query(default="pdf"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Exports an owned resume into clean ATS-safe PDF, DOCX, or print HTML."""
    resume = await ResumeService.get_resume_by_id(
        db=db, resume_id=resume_id, user_id=current_user.id
    )
    return _render_export_response(resume.structured_data, resume.title, format)


@router.post(
    "/export-preview",
    status_code=status.HTTP_200_OK,
    summary="Export structured resume draft as ATS-safe PDF, DOCX, or Print HTML",
)
async def export_resume_preview(
    format: Literal["pdf", "docx", "print"] = Query(default="pdf"),
    payload: dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_active_user),
) -> Response:
    """Exports an in-progress structured resume payload from the Builder UI."""
    title = str(payload.get("title") or "ats_resume")
    raw_sd = payload.get("structured_data") if "structured_data" in payload else payload
    structured_data: dict[str, Any] = dict(raw_sd) if isinstance(raw_sd, dict) else {}
    return _render_export_response(structured_data, title, format)
