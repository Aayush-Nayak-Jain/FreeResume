"""Evaluation Service managing DB persistence, authorization (IDOR protection), and orchestration."""

import uuid
from datetime import UTC

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.evaluation import Evaluation
from app.models.job_description import JobDescription
from app.models.resume import Resume
from app.schemas.evaluation import (
    AttentionHeatmap,
    EvaluationCreateRequest,
    EvaluationResponse,
    EvaluationSummaryResponse,
    EvidenceQualityAnalysis,
    ScoreBreakdown,
    SkillGapAnalysis,
)
from app.schemas.job_description import CategorizedRequirements, WeightsConfig
from app.schemas.parser import ParsedResumeStructuredData
from app.services.ai.evaluator import AIEvaluator
from app.services.ai.jd_analyzer import JobDescriptionAnalyzer
from app.services.parser_service import ParserService


class EvaluationService:
    """Provides business logic and IDOR-safe database operations for AI Evaluations."""

    @classmethod
    async def run_evaluation(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        request: EvaluationCreateRequest,
        force_nlp_only: bool = False,
    ) -> EvaluationResponse:
        """
        Executes evaluation between a resume and a job description.
        Protects against IDOR: checks ownership if IDs are provided.
        """
        # 1. Resolve Resume
        structured_resume: ParsedResumeStructuredData | None = request.structured_resume
        resume_entity: Resume | None = None

        if request.resume_id:
            query = select(Resume).where(
                Resume.id == request.resume_id, Resume.deleted_at.is_(None)
            )
            res = await db.execute(query)
            resume_entity = res.scalar_one_or_none()

            if not resume_entity:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Resume not found",
                )
            if resume_entity.user_id != user_id:
                # Security IDOR protection
                logger.warning(
                    "Unauthorized evaluation attempt: User %s attempted to access resume %s belonging to %s",
                    user_id,
                    request.resume_id,
                    resume_entity.user_id,
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access forbidden: You do not own this resume resource",
                )

            if not structured_resume and resume_entity.structured_data:
                try:
                    structured_resume = ParsedResumeStructuredData.model_validate(
                        resume_entity.structured_data
                    )
                except Exception:
                    pass

            if not structured_resume and resume_entity.raw_text:
                parsed_res = await ParserService.parse_text(resume_entity.raw_text)
                structured_resume = parsed_res.structured_data

        elif request.raw_resume_text:
            parsed_res = await ParserService.parse_text(request.raw_resume_text)
            structured_resume = parsed_res.structured_data

        if not structured_resume:
            structured_resume = ParsedResumeStructuredData()

        # 2. Resolve Job Description
        structured_jd: CategorizedRequirements | None = request.structured_jd
        jd_entity: JobDescription | None = None

        if request.job_description_id:
            query_jd = select(JobDescription).where(JobDescription.id == request.job_description_id)
            res_jd = await db.execute(query_jd)
            jd_entity = res_jd.scalar_one_or_none()

            if not jd_entity:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Job Description not found",
                )
            if jd_entity.user_id != user_id:
                logger.warning(
                    "Unauthorized evaluation attempt: User %s attempted to access JD %s belonging to %s",
                    user_id,
                    request.job_description_id,
                    jd_entity.user_id,
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access forbidden: You do not own this job description resource",
                )

            if not structured_jd and jd_entity.structured_requirements:
                try:
                    structured_jd = CategorizedRequirements.model_validate(
                        jd_entity.structured_requirements
                    )
                except Exception:
                    pass

            if not structured_jd and jd_entity.raw_text:
                analysis = await JobDescriptionAnalyzer.analyze_job_description(
                    raw_text=jd_entity.raw_text,
                    title=jd_entity.title,
                    company=jd_entity.company,
                    force_nlp_only=force_nlp_only,
                )
                structured_jd = analysis.structured_requirements

        elif request.raw_jd_text:
            analysis = await JobDescriptionAnalyzer.analyze_job_description(
                raw_text=request.raw_jd_text,
                custom_weights=request.weights_config,
                force_nlp_only=force_nlp_only,
            )
            structured_jd = analysis.structured_requirements

        if not structured_jd:
            structured_jd = CategorizedRequirements(job_title="Target Role")

        # 3. Execute AI Evaluation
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

        scores_breakdown = eval_result["scores_breakdown"]
        skill_gap = eval_result["skill_gap_analysis"]
        evidence_quality = eval_result["evidence_quality_analysis"]
        heatmap = eval_result["attention_heatmap"]

        eval_id = uuid.uuid4()

        # 4. Save to database if requested
        if request.save_evaluation:
            eval_record = Evaluation(
                id=eval_id,
                user_id=user_id,
                resume_id=resume_entity.id if resume_entity else None,
                job_description_id=jd_entity.id if jd_entity else None,
                composite_score=eval_result["composite_score"],
                scores_breakdown=scores_breakdown.model_dump(),
                skill_gap_analysis=skill_gap.model_dump(),
                evidence_quality_analysis=evidence_quality.model_dump(),
                attention_heatmap=heatmap.model_dump(),
                recommendations=eval_result["recommendations"],
                explanation=eval_result["explanation"],
                llm_provider=eval_result["llm_provider"],
                llm_model=eval_result["llm_model"],
            )
            db.add(eval_record)
            await db.commit()
            await db.refresh(eval_record)
            created_at = eval_record.created_at
        else:
            from datetime import datetime

            created_at = datetime.now(UTC)

        return EvaluationResponse(
            id=eval_id,
            user_id=user_id,
            resume_id=resume_entity.id if resume_entity else None,
            job_description_id=jd_entity.id if jd_entity else None,
            composite_score=eval_result["composite_score"],
            scores_breakdown=scores_breakdown,
            skill_gap_analysis=skill_gap,
            evidence_quality_analysis=evidence_quality,
            attention_heatmap=heatmap,
            recommendations=eval_result["recommendations"],
            explanation=eval_result["explanation"],
            llm_provider=eval_result["llm_provider"],
            llm_model=eval_result["llm_model"],
            created_at=created_at,
        )

    @classmethod
    async def get_evaluation(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        evaluation_id: uuid.UUID,
    ) -> EvaluationResponse:
        """Retrieves a single evaluation record with strict IDOR access control."""
        query = select(Evaluation).where(Evaluation.id == evaluation_id)
        result = await db.execute(query)
        evaluation = result.scalar_one_or_none()

        if not evaluation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Evaluation report not found",
            )

        if evaluation.user_id != user_id:
            logger.warning(
                "IDOR security violation: User %s tried to access evaluation %s owned by %s",
                user_id,
                evaluation_id,
                evaluation.user_id,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: You do not own this evaluation report",
            )

        return EvaluationResponse(
            id=evaluation.id,
            user_id=evaluation.user_id,
            resume_id=evaluation.resume_id,
            job_description_id=evaluation.job_description_id,
            composite_score=float(evaluation.composite_score),
            scores_breakdown=ScoreBreakdown.model_validate(evaluation.scores_breakdown),
            skill_gap_analysis=SkillGapAnalysis.model_validate(evaluation.skill_gap_analysis),
            evidence_quality_analysis=EvidenceQualityAnalysis.model_validate(
                evaluation.evidence_quality_analysis
            ),
            attention_heatmap=AttentionHeatmap.model_validate(evaluation.attention_heatmap),
            recommendations=evaluation.recommendations,
            explanation=evaluation.explanation,
            llm_provider=evaluation.llm_provider,
            llm_model=evaluation.llm_model,
            created_at=evaluation.created_at,
        )

    @classmethod
    async def list_evaluations(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> list[EvaluationSummaryResponse]:
        """Lists evaluations for the authenticated user."""
        query = (
            select(
                Evaluation,
                Resume.title.label("resume_title"),
                JobDescription.title.label("job_title"),
                JobDescription.company.label("company"),
            )
            .outerjoin(Resume, Evaluation.resume_id == Resume.id)
            .outerjoin(JobDescription, Evaluation.job_description_id == JobDescription.id)
            .where(Evaluation.user_id == user_id)
            .order_by(desc(Evaluation.created_at))
            .limit(limit)
            .offset(offset)
        )
        result = await db.execute(query)
        rows = result.all()

        summaries: list[EvaluationSummaryResponse] = []
        for row in rows:
            eval_item = row[0]
            r_title = row[1]
            j_title = row[2]
            j_comp = row[3]

            scores_dict = eval_item.scores_breakdown or {}
            summaries.append(
                EvaluationSummaryResponse(
                    id=eval_item.id,
                    user_id=eval_item.user_id,
                    resume_id=eval_item.resume_id,
                    resume_title=r_title,
                    job_description_id=eval_item.job_description_id,
                    job_title=j_title,
                    company=j_comp,
                    composite_score=float(eval_item.composite_score),
                    skills_score=float(scores_dict.get("skills_score", 0.0)),
                    evidence_quality_score=float(scores_dict.get("evidence_quality_score", 0.0)),
                    created_at=eval_item.created_at,
                )
            )
        return summaries

    @classmethod
    async def delete_evaluation(
        cls,
        db: AsyncSession,
        user_id: uuid.UUID,
        evaluation_id: uuid.UUID,
    ) -> None:
        """Deletes an evaluation with IDOR protection."""
        query = select(Evaluation).where(Evaluation.id == evaluation_id)
        result = await db.execute(query)
        evaluation = result.scalar_one_or_none()

        if not evaluation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Evaluation report not found",
            )

        if evaluation.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: You do not own this evaluation report",
            )

        await db.delete(evaluation)
        await db.commit()
