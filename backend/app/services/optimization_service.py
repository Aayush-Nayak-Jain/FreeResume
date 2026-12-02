"""Optimization Service managing DB persistence, IDOR security, and Human Approval Gate (Module 7)."""

import copy
import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.evaluation import Evaluation
from app.models.job_description import JobDescription
from app.models.optimization import ResumeOptimization
from app.models.resume import Resume, ResumeVersion
from app.schemas.evaluation import (
    AttentionHeatmap,
    EvidenceQualityAnalysis,
    SkillGapAnalysis,
)
from app.schemas.job_description import CategorizedRequirements, WeightsConfig
from app.schemas.optimization import (
    IntegritySummaryReport,
    OptimizationApplyRequest,
    OptimizationApplyResponse,
    OptimizationGenerateRequest,
    OptimizationResponse,
    OptimizationReviewRequest,
    OptimizationSuggestion,
    OptimizationSummaryResponse,
    ReorderingRecommendation,
)
from app.schemas.parser import ParsedResumeStructuredData
from app.services.ai.evaluator import AIEvaluator
from app.services.ai.jd_analyzer import JobDescriptionAnalyzer
from app.services.ai.optimizer import ResumeOptimizer
from app.services.ai.prompt_guard import PromptGuard
from app.services.parser_service import ParserService


class OptimizationService:
    """Provides fact-grounded optimization workflows with mandatory human approval."""

    @classmethod
    async def generate_optimization(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        request: OptimizationGenerateRequest,
        force_nlp_only: bool = False,
    ) -> OptimizationResponse:
        """
        Generates optimization suggestions from an existing evaluation or fresh resume + JD.
        Never mutates any Resume record; all suggestions require explicit approval.
        """
        resume_id = request.resume_id
        jd_id = request.job_description_id
        eval_id = request.evaluation_id

        eval_record: Evaluation | None = None
        if eval_id:
            eval_record = await db.scalar(select(Evaluation).where(Evaluation.id == eval_id))
            if not eval_record:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Evaluation report not found",
                )
            if eval_record.user_id != user_id:
                logger.warning(
                    "IDOR security violation: User %s tried to optimize using evaluation %s owned by %s",
                    user_id,
                    eval_id,
                    eval_record.user_id,
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access forbidden: You do not own this evaluation report",
                )
            resume_id = resume_id or eval_record.resume_id
            jd_id = jd_id or eval_record.job_description_id

        # 1. Resolve Resume with IDOR protection
        structured_resume, resume_entity = await cls._resolve_resume(
            db=db,
            user_id=user_id,
            resume_id=resume_id,
            structured_resume=request.structured_resume,
            raw_resume_text=request.raw_resume_text,
        )

        # 2. Resolve Job Description with IDOR protection
        structured_jd, jd_entity = await cls._resolve_jd(
            db=db,
            user_id=user_id,
            jd_id=jd_id,
            structured_jd=request.structured_jd,
            raw_jd_text=request.raw_jd_text,
            weights_config=request.weights_config,
            force_nlp_only=force_nlp_only,
        )

        # 3. Obtain Phase 5 evaluation artifacts (reuse if provided, else run Phase 5 evaluator)
        if eval_record is not None:
            skill_gap = SkillGapAnalysis.model_validate(eval_record.skill_gap_analysis)
            evidence_quality = EvidenceQualityAnalysis.model_validate(
                eval_record.evidence_quality_analysis
            )
            heatmap = AttentionHeatmap.model_validate(eval_record.attention_heatmap)
        else:
            weights_to_use = request.weights_config
            if not weights_to_use and jd_entity and jd_entity.weights_config:
                try:
                    weights_to_use = WeightsConfig.model_validate(jd_entity.weights_config)
                except Exception:
                    pass
            eval_result = await AIEvaluator.evaluate(
                resume=structured_resume,
                jd=structured_jd,
                weights=weights_to_use,
                force_nlp_only=force_nlp_only,
            )
            skill_gap = eval_result["skill_gap_analysis"]
            evidence_quality = eval_result["evidence_quality_analysis"]
            heatmap = eval_result["attention_heatmap"]

        # 4. Run Phase 6 Resume Optimizer
        opt_result = await ResumeOptimizer.optimize(
            resume=structured_resume,
            jd=structured_jd,
            skill_gap=skill_gap,
            evidence_quality=evidence_quality,
            heatmap=heatmap,
            force_nlp_only=force_nlp_only,
        )

        suggestions: list[OptimizationSuggestion] = opt_result["suggestions"]
        reordering_plan: ReorderingRecommendation = opt_result["reordering_plan"]
        integrity_report: IntegritySummaryReport = opt_result["integrity_report"]
        original_snapshot = structured_resume.model_dump()
        target_role = structured_jd.job_title or "Target Role"

        opt_id = uuid.uuid4()
        if request.save_session:
            record = ResumeOptimization(
                id=opt_id,
                user_id=user_id,
                resume_id=resume_entity.id if resume_entity else None,
                job_description_id=jd_entity.id if jd_entity else None,
                evaluation_id=eval_record.id if eval_record else None,
                target_role=target_role,
                original_snapshot=original_snapshot,
                suggestions=[s.model_dump() for s in suggestions],
                reordering_plan=reordering_plan.model_dump(),
                integrity_report=integrity_report.model_dump(),
                status="pending_review",
                applied_resume_version=None,
                llm_provider=opt_result["llm_provider"],
                llm_model=opt_result["llm_model"],
            )
            db.add(record)
            await db.commit()
            await db.refresh(record)
            return cls._to_response(record)

        from datetime import UTC, datetime

        now = datetime.now(UTC)
        return OptimizationResponse(
            id=opt_id,
            user_id=user_id,
            resume_id=resume_entity.id if resume_entity else None,
            job_description_id=jd_entity.id if jd_entity else None,
            evaluation_id=eval_record.id if eval_record else None,
            target_role=target_role,
            original_snapshot=original_snapshot,
            suggestions=suggestions,
            reordering_plan=reordering_plan,
            integrity_report=integrity_report,
            status="pending_review",
            applied_resume_version=None,
            llm_provider=opt_result["llm_provider"],
            llm_model=opt_result["llm_model"],
            created_at=now,
            updated_at=now,
        )

    @classmethod
    async def review_suggestions(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        optimization_id: uuid.UUID,
        request: OptimizationReviewRequest,
    ) -> OptimizationResponse:
        """Records explicit human approval/rejection decisions on suggestions without applying yet."""
        record = await cls._get_owned_optimization(db, user_id, optimization_id)

        decision_map = {d.suggestion_id: d for d in request.decisions}
        updated_suggestions: list[dict[str, Any]] = []
        matched_ids: set[str] = set()

        for raw_s in record.suggestions:
            s = OptimizationSuggestion.model_validate(raw_s)
            if s.id in decision_map:
                matched_ids.add(s.id)
                dec = decision_map[s.id]
                if s.status != "applied":
                    s.status = dec.decision
                if dec.custom_text is not None:
                    s.user_edited_text = PromptGuard.sanitize_input_text(
                        dec.custom_text, max_chars=2000
                    )
            updated_suggestions.append(s.model_dump())

        unknown_ids = set(decision_map.keys()) - matched_ids
        if unknown_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown suggestion IDs: {', '.join(sorted(unknown_ids))}",
            )

        record.suggestions = updated_suggestions
        await db.commit()
        await db.refresh(record)
        return cls._to_response(record)

    @classmethod
    async def apply_optimizations(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        optimization_id: uuid.UUID,
        request: OptimizationApplyRequest,
    ) -> OptimizationApplyResponse:
        """
        Human Approval Gate (Section 7):
        Applies ONLY explicitly approved suggestions to a new ResumeVersion,
        preserving the original content in version history.
        """
        record = await cls._get_owned_optimization(db, user_id, optimization_id)
        suggestions = [OptimizationSuggestion.model_validate(s) for s in record.suggestions]

        explicit_ids = (
            set(request.approved_suggestion_ids)
            if request.approved_suggestion_ids is not None
            else None
        )
        if explicit_ids is not None:
            known_ids = {s.id for s in suggestions}
            unknown = explicit_ids - known_ids
            if unknown:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unknown suggestion IDs: {', '.join(sorted(unknown))}",
                )
            for s in suggestions:
                if s.id in explicit_ids and s.status != "applied":
                    s.status = "approved"

        # Apply any custom user edits supplied at apply time
        for s in suggestions:
            if s.id in request.custom_texts:
                s.user_edited_text = PromptGuard.sanitize_input_text(
                    request.custom_texts[s.id], max_chars=2000
                )

        # Enforce Human Approval Gate: must have >= 1 approved actionable suggestion
        approved_suggestions = [
            s
            for s in suggestions
            if s.status == "approved" and (s.user_edited_text or s.suggested_text)
        ]
        if not approved_suggestions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Human approval required: at least one optimization suggestion with replacement "
                    "content must be explicitly approved before modifying the resume."
                ),
            )

        # Resolve or initialize target Resume while preserving original snapshot
        source_resume: Resume | None = None
        if record.resume_id:
            source_resume = await db.scalar(select(Resume).where(Resume.id == record.resume_id))
            if source_resume and source_resume.user_id != user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access forbidden: You do not own the target resume",
                )

        if source_resume is None:
            # Create baseline Resume preserving Version 1 = original_snapshot
            source_resume = Resume(
                id=uuid.uuid4(),
                user_id=user_id,
                title=request.new_resume_title or f"Resume - {record.target_role}",
                target_role=record.target_role,
                is_master=False,
                version_number=1,
                structured_data=copy.deepcopy(record.original_snapshot),
                status="evaluated",
            )
            db.add(source_resume)
            await db.flush()
            db.add(
                ResumeVersion(
                    id=uuid.uuid4(),
                    resume_id=source_resume.id,
                    user_id=user_id,
                    version_number=1,
                    role_name=record.target_role,
                    structured_data=copy.deepcopy(record.original_snapshot),
                    diff_summary={"action": "original_preserved", "version": 1},
                )
            )
            record.resume_id = source_resume.id

        # Base data to mutate into the NEW version (never mutating historical snapshots)
        base_data = copy.deepcopy(source_resume.structured_data or record.original_snapshot)
        updated_data, applied_ids = cls._apply_suggestions_to_dict(
            base_data=base_data,
            approved_suggestions=approved_suggestions,
            reordering_plan=ReorderingRecommendation.model_validate(record.reordering_plan),
        )

        if not applied_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No approved suggestions could be matched against the resume structure.",
            )

        if request.create_new_resume:
            preserved_version = source_resume.version_number
            tailored_resume = Resume(
                id=uuid.uuid4(),
                user_id=user_id,
                title=(request.new_resume_title or f"{source_resume.title} ({record.target_role})")[
                    :255
                ],
                target_role=record.target_role,
                is_master=False,
                parent_version_id=source_resume.id,
                version_number=1,
                structured_data=updated_data,
                status="optimized",
            )
            db.add(tailored_resume)
            await db.flush()
            db.add(
                ResumeVersion(
                    id=uuid.uuid4(),
                    resume_id=tailored_resume.id,
                    user_id=user_id,
                    version_number=1,
                    role_name=record.target_role,
                    structured_data=updated_data,
                    diff_summary={
                        "action": "optimization_applied_new_resume",
                        "optimization_id": str(record.id),
                        "parent_resume_id": str(source_resume.id),
                        "applied_suggestion_ids": applied_ids,
                    },
                )
            )
            target_resume = tailored_resume
            new_version_num = 1
        else:
            preserved_version = source_resume.version_number
            new_version_num = source_resume.version_number + 1
            source_resume.structured_data = updated_data
            source_resume.version_number = new_version_num
            source_resume.status = "optimized"

            db.add(
                ResumeVersion(
                    id=uuid.uuid4(),
                    resume_id=source_resume.id,
                    user_id=user_id,
                    version_number=new_version_num,
                    role_name=record.target_role,
                    structured_data=updated_data,
                    diff_summary={
                        "action": "optimization_applied",
                        "optimization_id": str(record.id),
                        "applied_suggestion_ids": applied_ids,
                    },
                )
            )
            target_resume = source_resume

        # Update suggestion statuses
        applied_set = set(applied_ids)
        for s in suggestions:
            if s.id in applied_set:
                s.status = "applied"

        pending_or_approved_left = any(s.status in ("pending", "approved") for s in suggestions)
        record.suggestions = [s.model_dump() for s in suggestions]
        record.applied_resume_version = new_version_num
        record.status = "partially_applied" if pending_or_approved_left else "applied"

        await db.commit()
        await db.refresh(record)

        logger.info(
            "Applied %d approved optimizations [opt_id=%s, resume_id=%s, new_v=%d]",
            len(applied_ids),
            record.id,
            target_resume.id,
            new_version_num,
        )

        return OptimizationApplyResponse(
            optimization_id=record.id,
            resume_id=target_resume.id,
            new_version_number=new_version_num,
            applied_suggestion_ids=applied_ids,
            preserved_previous_version=preserved_version,
            updated_structured_data=updated_data,
            status=record.status,
        )

    @classmethod
    def _apply_suggestions_to_dict(
        cls,
        base_data: dict[str, Any],
        approved_suggestions: list[OptimizationSuggestion],
        reordering_plan: ReorderingRecommendation,
    ) -> tuple[dict[str, Any], list[str]]:
        """Applies approved suggestions cleanly to structured resume dict."""
        data = copy.deepcopy(base_data)
        applied_ids: list[str] = []

        for s in approved_suggestions:
            replacement = (s.user_edited_text or s.suggested_text or "").strip()
            if not replacement:
                continue

            if s.suggestion_type == "bullet_rewrite":
                sec = s.target_section
                entries = data.get(sec)
                if (
                    isinstance(entries, list)
                    and s.target_entry_index is not None
                    and 0 <= s.target_entry_index < len(entries)
                ):
                    bullets = entries[s.target_entry_index].get("bullets")
                    if (
                        isinstance(bullets, list)
                        and s.target_bullet_index is not None
                        and 0 <= s.target_bullet_index < len(bullets)
                    ):
                        bullets[s.target_bullet_index] = replacement
                        applied_ids.append(s.id)

            elif s.suggestion_type == "skill_surfacing":
                if s.target_section == "skills":
                    skills = data.setdefault("skills", [])
                    existing_names = {
                        str(item.get("name", "")).lower()
                        for item in skills
                        if isinstance(item, dict)
                    }
                    if replacement.lower() not in existing_names:
                        skills.append(
                            {
                                "name": replacement,
                                "category": "technical",
                                "proficiency": "intermediate",
                            }
                        )
                    applied_ids.append(s.id)
                elif s.target_section in ("experience", "projects"):
                    entries = data.get(s.target_section)
                    if isinstance(entries, list) and entries:
                        idx = s.target_entry_index or 0
                        if 0 <= idx < len(entries):
                            entries[idx].setdefault("bullets", []).append(replacement)
                            applied_ids.append(s.id)

            elif s.suggestion_type == "summary_tailoring":
                data["summary"] = replacement
                applied_ids.append(s.id)

            elif s.suggestion_type == "section_reorder":
                data["section_order"] = reordering_plan.recommended_section_order
                applied_ids.append(s.id)

            elif s.suggestion_type == "evidence_prompt" and s.user_edited_text:
                # Candidate manually supplied real missing evidence!
                if s.target_section == "skills":
                    skills = data.setdefault("skills", [])
                    skills.append(
                        {
                            "name": replacement,
                            "category": "technical",
                            "proficiency": "intermediate",
                        }
                    )
                    applied_ids.append(s.id)

        return data, applied_ids

    @classmethod
    async def get_optimization(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        optimization_id: uuid.UUID,
    ) -> OptimizationResponse:
        """Retrieves an optimization session with IDOR defense."""
        record = await cls._get_owned_optimization(db, user_id, optimization_id)
        return cls._to_response(record)

    @classmethod
    async def list_optimizations(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> list[OptimizationSummaryResponse]:
        """Lists optimization sessions strictly scoped to the authenticated user."""
        stmt = (
            select(ResumeOptimization)
            .where(ResumeOptimization.user_id == user_id)
            .order_by(desc(ResumeOptimization.created_at))
            .limit(limit)
            .offset(offset)
        )
        result = await db.execute(stmt)
        records = result.scalars().all()

        summaries: list[OptimizationSummaryResponse] = []
        for rec in records:
            suggs = rec.suggestions or []
            approved_count = sum(
                1
                for s in suggs
                if isinstance(s, dict) and s.get("status") in ("approved", "applied")
            )
            summaries.append(
                OptimizationSummaryResponse(
                    id=rec.id,
                    resume_id=rec.resume_id,
                    job_description_id=rec.job_description_id,
                    target_role=rec.target_role,
                    total_suggestions=len(suggs),
                    approved_count=approved_count,
                    status=rec.status,
                    applied_resume_version=rec.applied_resume_version,
                    llm_provider=rec.llm_provider,
                    created_at=rec.created_at,
                )
            )
        return summaries

    @classmethod
    async def delete_optimization(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        optimization_id: uuid.UUID,
    ) -> None:
        """Deletes an optimization session with IDOR defense."""
        record = await cls._get_owned_optimization(db, user_id, optimization_id)
        await db.delete(record)
        await db.commit()

    @classmethod
    async def _get_owned_optimization(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        optimization_id: uuid.UUID,
    ) -> ResumeOptimization:
        """Fetches optimization record and enforces strict user ownership."""
        record = await db.scalar(
            select(ResumeOptimization).where(ResumeOptimization.id == optimization_id)
        )
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Optimization session not found",
            )
        if record.user_id != user_id:
            logger.warning(
                "IDOR security violation: User %s tried to access optimization %s owned by %s",
                user_id,
                optimization_id,
                record.user_id,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: You do not own this optimization session",
            )
        return record

    @classmethod
    async def _resolve_resume(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        resume_id: uuid.UUID | None,
        structured_resume: ParsedResumeStructuredData | None,
        raw_resume_text: str | None,
    ) -> tuple[ParsedResumeStructuredData, Resume | None]:
        """Resolves structured resume from saved entity or raw text with IDOR checks."""
        resume_entity: Resume | None = None
        resolved = structured_resume

        if resume_id:
            resume_entity = await db.scalar(
                select(Resume).where(Resume.id == resume_id, Resume.deleted_at.is_(None))
            )
            if not resume_entity:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Resume not found",
                )
            if resume_entity.user_id != user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access forbidden: You do not own this resume resource",
                )
            if not resolved and resume_entity.structured_data:
                try:
                    resolved = ParsedResumeStructuredData.model_validate(
                        resume_entity.structured_data
                    )
                except Exception:
                    pass
            if not resolved and resume_entity.raw_text:
                parsed = await ParserService.parse_text(resume_entity.raw_text)
                resolved = parsed.structured_data

        elif raw_resume_text:
            parsed = await ParserService.parse_text(raw_resume_text)
            resolved = parsed.structured_data

        return resolved or ParsedResumeStructuredData(), resume_entity

    @classmethod
    async def _resolve_jd(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        jd_id: uuid.UUID | None,
        structured_jd: CategorizedRequirements | None,
        raw_jd_text: str | None,
        weights_config: WeightsConfig | None,
        force_nlp_only: bool,
    ) -> tuple[CategorizedRequirements, JobDescription | None]:
        """Resolves structured JD from saved entity or raw text with IDOR checks."""
        jd_entity: JobDescription | None = None
        resolved = structured_jd

        if jd_id:
            jd_entity = await db.scalar(select(JobDescription).where(JobDescription.id == jd_id))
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
            if not resolved and jd_entity.structured_requirements:
                try:
                    resolved = CategorizedRequirements.model_validate(
                        jd_entity.structured_requirements
                    )
                except Exception:
                    pass
            if not resolved and jd_entity.raw_text:
                analysis = await JobDescriptionAnalyzer.analyze_job_description(
                    raw_text=jd_entity.raw_text,
                    title=jd_entity.title,
                    company=jd_entity.company,
                    force_nlp_only=force_nlp_only,
                )
                resolved = analysis.structured_requirements

        elif raw_jd_text:
            analysis = await JobDescriptionAnalyzer.analyze_job_description(
                raw_text=raw_jd_text,
                custom_weights=weights_config,
                force_nlp_only=force_nlp_only,
            )
            resolved = analysis.structured_requirements

        return resolved or CategorizedRequirements(job_title="Target Role"), jd_entity

    @staticmethod
    def _to_response(record: ResumeOptimization) -> OptimizationResponse:
        """Converts ORM model to response DTO."""
        return OptimizationResponse(
            id=record.id,
            user_id=record.user_id,
            resume_id=record.resume_id,
            job_description_id=record.job_description_id,
            evaluation_id=record.evaluation_id,
            target_role=record.target_role,
            original_snapshot=record.original_snapshot,
            suggestions=[
                OptimizationSuggestion.model_validate(s) for s in (record.suggestions or [])
            ],
            reordering_plan=ReorderingRecommendation.model_validate(record.reordering_plan or {}),
            integrity_report=IntegritySummaryReport.model_validate(record.integrity_report or {}),
            status=record.status,
            applied_resume_version=record.applied_resume_version,
            llm_provider=record.llm_provider,
            llm_model=record.llm_model,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
