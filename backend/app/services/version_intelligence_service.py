"""Multi-Version Resume Intelligence Service (Module 10 / Phase 7).

Manages:
- Role-specific resume generation from the master candidate profile
- Multi-version JD comparison and closest-fit vs. new-version recommendation
- Cross-version factual consistency verification
- Immutable version history & structured diffs
- Soft-delete restoration with strict IDOR defense
"""

import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.candidate_profile import CandidateProfile
from app.models.job_description import JobDescription
from app.models.resume import Resume, ResumeVersion
from app.models.user import User
from app.schemas.job_description import CategorizedRequirements
from app.schemas.parser import ParsedResumeStructuredData
from app.schemas.resume import ResumeResponse, ResumeVersionResponse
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
from app.services.ai.evaluator import AIEvaluator
from app.services.ai.jd_analyzer import JobDescriptionAnalyzer
from app.services.ai.version_intelligence import VersionIntelligenceEngine
from app.services.resume_service import ResumeService


class VersionIntelligenceService:
    """Service coordinating Multi-Version Intelligence with IDOR isolation."""

    @classmethod
    async def generate_role_version(
        cls,
        db: AsyncSession,
        user: User,
        request: VersionGenerateRequest,
        force_nlp_only: bool = False,
    ) -> VersionGenerateResponse:
        """Generates and persists a role-specific resume version grounded in master facts."""
        master_data, master_resume = await cls._resolve_master_data(
            db=db,
            user=user,
            explicit_master_id=request.master_resume_id,
        )

        # Resolve optional target JD
        structured_jd: CategorizedRequirements | None = request.structured_jd
        if not structured_jd and request.job_description_id:
            jd_entity = await db.scalar(
                select(JobDescription).where(JobDescription.id == request.job_description_id)
            )
            if not jd_entity:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Job Description not found",
                )
            if jd_entity.user_id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access forbidden: You do not own this job description resource",
                )
            if jd_entity.structured_requirements:
                structured_jd = CategorizedRequirements.model_validate(
                    jd_entity.structured_requirements
                )
            elif jd_entity.raw_text:
                analysis = await JobDescriptionAnalyzer.analyze_job_description(
                    raw_text=jd_entity.raw_text,
                    title=jd_entity.title,
                    company=jd_entity.company,
                    force_nlp_only=force_nlp_only,
                )
                structured_jd = analysis.structured_requirements
        elif not structured_jd and request.raw_jd_text:
            analysis = await JobDescriptionAnalyzer.analyze_job_description(
                raw_text=request.raw_jd_text,
                title=request.target_role,
                force_nlp_only=force_nlp_only,
            )
            structured_jd = analysis.structured_requirements

        tailored_data, highlights = VersionIntelligenceEngine.generate_role_version(
            master=master_data,
            target_role=request.target_role.strip(),
            jd=structured_jd,
        )

        # Evaluate initial match score if JD was provided
        initial_score: float | None = None
        initial_cov: float | None = None
        if structured_jd:
            eval_out = await AIEvaluator.evaluate(
                resume=tailored_data,
                jd=structured_jd,
                weights=request.weights_config,
                force_nlp_only=True,
            )
            initial_score = float(eval_out["composite_score"])
            initial_cov = float(eval_out["skill_gap_analysis"].summary.required_coverage_pct)

        new_title = (
            request.title.strip()
            if request.title and request.title.strip()
            else f"{request.target_role.strip()} Resume"
        )
        tailored_dict = tailored_data.model_dump()

        new_resume = Resume(
            id=uuid.uuid4(),
            user_id=user.id,
            title=new_title,
            target_role=request.target_role.strip(),
            is_master=False,
            parent_version_id=master_resume.id if master_resume else None,
            version_number=1,
            structured_data=tailored_dict,
            status="evaluated" if initial_score is not None else "draft",
        )
        db.add(new_resume)
        await db.flush()

        db.add(
            ResumeVersion(
                id=uuid.uuid4(),
                resume_id=new_resume.id,
                user_id=user.id,
                version_number=1,
                role_name=request.target_role.strip(),
                structured_data=tailored_dict,
                diff_summary={
                    "action": "generated_from_master",
                    "target_role": request.target_role.strip(),
                    "target_job_title": structured_jd.job_title
                    if structured_jd
                    else request.target_role.strip(),
                    "match_score": initial_score,
                    "skill_coverage_pct": initial_cov,
                    "highlights": highlights,
                },
            )
        )

        # Run consistency audit against master profile
        consistency = VersionIntelligenceEngine.check_consistency(
            master=master_data,
            versions=[(new_resume.id, new_resume.title, tailored_data)],
        )

        await db.commit()
        await db.refresh(new_resume)

        logger.info(
            "Generated role-specific resume version [id=%s, user_id=%s, role=%s, consistent=%s]",
            new_resume.id,
            user.id,
            new_resume.target_role,
            consistency.is_consistent,
        )

        return VersionGenerateResponse(
            resume=ResumeService.to_response_dto(new_resume),
            consistency_report=consistency,
            tailored_highlights=highlights,
            initial_match_score=initial_score,
            initial_skill_coverage_pct=initial_cov,
        )

    @classmethod
    async def compare_versions(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        request: VersionCompareRequest,
        force_nlp_only: bool = False,
    ) -> VersionCompareResponse:
        """Compares user's resume versions against a target JD and recommends best fit."""
        # 1. Resolve target JD
        structured_jd = request.structured_jd
        if not structured_jd and request.job_description_id:
            jd_entity = await db.scalar(
                select(JobDescription).where(JobDescription.id == request.job_description_id)
            )
            if not jd_entity:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Job Description not found",
                )
            if jd_entity.user_id != user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access forbidden: You do not own this job description resource",
                )
            if jd_entity.structured_requirements:
                structured_jd = CategorizedRequirements.model_validate(
                    jd_entity.structured_requirements
                )
            elif jd_entity.raw_text:
                analysis = await JobDescriptionAnalyzer.analyze_job_description(
                    raw_text=jd_entity.raw_text,
                    title=jd_entity.title,
                    company=jd_entity.company,
                    force_nlp_only=force_nlp_only,
                )
                structured_jd = analysis.structured_requirements
        elif not structured_jd and request.raw_jd_text:
            analysis = await JobDescriptionAnalyzer.analyze_job_description(
                raw_text=request.raw_jd_text,
                custom_weights=request.weights_config,
                force_nlp_only=force_nlp_only,
            )
            structured_jd = analysis.structured_requirements

        if not structured_jd:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please provide a job_description_id, raw_jd_text, or structured_jd to compare against.",
            )

        # 2. Fetch candidate's active resumes (with strict IDOR ownership checks)
        resumes = await cls._fetch_user_resumes(db, user_id, request.resume_ids)
        if not resumes:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active resume versions found to compare.",
            )

        version_tuples = []
        for r in resumes:
            parsed = cls._to_parsed_resume(r.structured_data)
            version_tuples.append(
                (r.id, r.title, r.target_role, r.is_master, r.version_number, parsed)
            )

        return await VersionIntelligenceEngine.compare_versions(
            versions=version_tuples,
            jd=structured_jd,
            weights=request.weights_config,
            fit_threshold=request.fit_threshold,
        )

    @classmethod
    async def check_consistency(
        cls,
        db: AsyncSession,
        user: User,
        request: ConsistencyCheckRequest,
    ) -> ConsistencyReport:
        """Checks consistency across selected/all active versions against the master profile."""
        resumes = await cls._fetch_user_resumes(db, user.id, request.resume_ids)
        if not resumes:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active resume versions found for consistency audit.",
            )

        master_data, _ = await cls._resolve_master_data(db=db, user=user, explicit_master_id=None)

        version_tuples = [
            (r.id, f"{r.title} (v{r.version_number})", cls._to_parsed_resume(r.structured_data))
            for r in resumes
        ]

        return VersionIntelligenceEngine.check_consistency(
            master=master_data,
            versions=version_tuples,
        )

    @classmethod
    async def get_resume_history(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        resume_id: uuid.UUID,
    ) -> ResumeHistoryResponse:
        """Returns immutable revision snapshots for a single resume (IDOR protected)."""
        resume = await ResumeService.get_resume_by_id(db, resume_id, user_id)
        stmt = (
            select(ResumeVersion)
            .where(ResumeVersion.resume_id == resume.id, ResumeVersion.user_id == user_id)
            .order_by(ResumeVersion.version_number.desc())
        )
        result = await db.execute(stmt)
        versions = result.scalars().all()

        return ResumeHistoryResponse(
            resume_id=resume.id,
            title=resume.title,
            target_role=resume.target_role,
            current_version=resume.version_number,
            versions=[ResumeVersionResponse.model_validate(v) for v in versions],
        )

    @classmethod
    async def compute_diff(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        request: VersionDiffRequest,
    ) -> VersionDiffResponse:
        """Computes a structured diff between two versions or two resumes."""
        left_resume = await ResumeService.get_resume_by_id(db, request.left_resume_id, user_id)

        if request.right_resume_id and request.right_resume_id != request.left_resume_id:
            right_resume = await ResumeService.get_resume_by_id(
                db, request.right_resume_id, user_id
            )
            left_data = await cls._get_snapshot_or_current(
                db, user_id, left_resume, request.left_version_number
            )
            right_data = await cls._get_snapshot_or_current(
                db, user_id, right_resume, request.right_version_number
            )
            left_label = f"{left_resume.title} (v{request.left_version_number or left_resume.version_number})"
            right_label = f"{right_resume.title} (v{request.right_version_number or right_resume.version_number})"
        else:
            # Diff two revision snapshots of the same resume
            v_left = request.left_version_number or 1
            v_right = request.right_version_number or left_resume.version_number
            left_data = await cls._get_snapshot_or_current(db, user_id, left_resume, v_left)
            right_data = await cls._get_snapshot_or_current(db, user_id, left_resume, v_right)
            left_label = f"{left_resume.title} (v{v_left})"
            right_label = f"{left_resume.title} (v{v_right})"

        return VersionIntelligenceEngine.compute_diff(
            left_raw=left_data,
            right_raw=right_data,
            left_label=left_label,
            right_label=right_label,
        )

    @classmethod
    async def restore_resume(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        resume_id: uuid.UUID,
    ) -> ResumeResponse:
        """Restores a soft-deleted resume owned by the user."""
        resume = await db.scalar(select(Resume).where(Resume.id == resume_id))
        if not resume:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resume not found",
            )
        if resume.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: You do not own this resume resource",
            )
        if resume.deleted_at is None:
            return ResumeService.to_response_dto(resume)

        resume.deleted_at = None
        await db.commit()
        await db.refresh(resume)
        logger.info("Restored soft-deleted resume [id=%s, user_id=%s]", resume_id, user_id)
        return ResumeService.to_response_dto(resume)

    @classmethod
    async def _resolve_master_data(
        cls,
        db: AsyncSession,
        user: User,
        explicit_master_id: uuid.UUID | None,
    ) -> tuple[ParsedResumeStructuredData, Resume | None]:
        """Resolves master candidate facts from explicit master resume, CandidateProfile, or master Resume."""
        if explicit_master_id:
            explicit_resume = await ResumeService.get_resume_by_id(db, explicit_master_id, user.id)
            return cls._to_parsed_resume(explicit_resume.structured_data), explicit_resume

        # Check CandidateProfile (Module 2 single source of truth)
        profile = await db.scalar(
            select(CandidateProfile).where(CandidateProfile.user_id == user.id)
        )
        master_resume = await db.scalar(
            select(Resume)
            .where(
                Resume.user_id == user.id,
                Resume.is_master.is_(True),
                Resume.deleted_at.is_(None),
            )
            .order_by(Resume.updated_at.desc())
        )

        if profile and (
            profile.experience
            or profile.skills
            or profile.education
            or profile.projects
            or profile.summary
        ):
            return (
                VersionIntelligenceEngine.profile_to_structured_resume(
                    profile,
                    full_name=user.full_name,
                    email=user.email,
                ),
                master_resume,
            )

        if master_resume:
            return cls._to_parsed_resume(master_resume.structured_data), master_resume

        # Fallback to oldest active resume if user hasn't flagged is_master yet
        fallback_resume = await db.scalar(
            select(Resume)
            .where(Resume.user_id == user.id, Resume.deleted_at.is_(None))
            .order_by(Resume.created_at.asc())
        )
        if fallback_resume:
            return cls._to_parsed_resume(fallback_resume.structured_data), fallback_resume

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "No master candidate profile or master resume found. "
                "Please populate your Master Profile or create a resume first."
            ),
        )

    @classmethod
    async def _fetch_user_resumes(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        resume_ids: list[uuid.UUID] | None,
    ) -> list[Resume]:
        """Fetches active resumes with strict IDOR defense when explicit IDs are requested."""
        if resume_ids:
            resumes: list[Resume] = []
            for rid in resume_ids:
                r = await db.scalar(
                    select(Resume).where(Resume.id == rid, Resume.deleted_at.is_(None))
                )
                if not r:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Resume {rid} not found",
                    )
                if r.user_id != user_id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access forbidden: You do not own all requested resume versions",
                    )
                resumes.append(r)
            return resumes

        stmt = (
            select(Resume)
            .where(Resume.user_id == user_id, Resume.deleted_at.is_(None))
            .order_by(Resume.is_master.desc(), Resume.updated_at.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @classmethod
    async def _get_snapshot_or_current(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        resume: Resume,
        version_number: int | None,
    ) -> dict[str, Any]:
        """Loads a specific immutable ResumeVersion snapshot or current structured_data."""
        if version_number is None:
            return dict(resume.structured_data or {})

        ver = await db.scalar(
            select(ResumeVersion).where(
                ResumeVersion.resume_id == resume.id,
                ResumeVersion.user_id == user_id,
                ResumeVersion.version_number == version_number,
            )
        )
        if not ver:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Version {version_number} not found for resume {resume.id}",
            )
        return dict(ver.structured_data or {})

    @staticmethod
    def _to_parsed_resume(raw: dict[str, Any] | None) -> ParsedResumeStructuredData:
        if not raw:
            return ParsedResumeStructuredData()
        try:
            return ParsedResumeStructuredData.model_validate(raw)
        except Exception:
            return ParsedResumeStructuredData()
