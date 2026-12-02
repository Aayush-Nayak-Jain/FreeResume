"""AI Resume Evaluation Orchestrator (Module 6).

Coordinates:
- Skill Gap Analysis
- Evidence Quality Analysis
- Recruiter Attention Heatmap
- Composite Weighted Scoring
- Dual-Mode AI Explanation & Recommendations (Ollama / Azure OpenAI with NLP fallback)
- AI Integrity Rules enforcement (Section 7)
"""

import time
from typing import Any

from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.logging import logger
from app.schemas.evaluation import (
    EvidenceQualityAnalysis,
    ScoreBreakdown,
    SkillGapAnalysis,
)
from app.schemas.job_description import CategorizedRequirements, WeightsConfig
from app.schemas.parser import ParsedResumeStructuredData
from app.services.ai.attention_heatmap import AttentionHeatmapService
from app.services.ai.evidence_quality_analyzer import EvidenceQualityAnalyzer
from app.services.ai.exceptions import AIUnavailableException
from app.services.ai.gateway import ai_gateway
from app.services.ai.prompt_guard import PromptGuard
from app.services.ai.scoring_engine import ScoringEngine
from app.services.ai.skill_gap_analyzer import SkillGapAnalyzer

EVAL_SYSTEM_PROMPT = """You are an elite ATS intelligence evaluator and senior technical talent screener.
You analyze the compatibility between a candidate's verified resume profile and a target Job Description.

STRICT INTEGRITY RULES (NON-NEGOTIABLE):
1. Never invent or hallucinate candidate employment history, companies, dates, degrees, certifications, or metrics.
2. Every recommendation must be fact-grounded: suggest where the candidate can clarify or quantify REAL accomplishments they already performed.
3. If a skill or metric is missing, explicitly advise the candidate to add it IF they have actual experience — do NOT fabricate bullet points.
4. Provide a coherent, detailed, structured explanation covering:
   - Overall role alignment & key strengths
   - Critical skill gaps and areas needing clarification
   - Evidence quality assessment (moving from bare keywords to quantifiable proof)
5. Return ONLY a valid JSON object matching the requested schema.
"""


class AIEvaluationOutput(BaseModel):
    """Schema expected from LLM explanation generation."""

    explanation: str = Field(..., description="Comprehensive multi-paragraph analysis")
    recommendations: list[str] = Field(
        ..., description="Prioritized list of fact-grounded recommendations"
    )


class AIEvaluator:
    """End-to-end AI Resume Evaluation Service."""

    @classmethod
    async def evaluate(
        cls,
        resume: ParsedResumeStructuredData,
        jd: CategorizedRequirements,
        weights: WeightsConfig | None = None,
        force_nlp_only: bool = False,
    ) -> dict[str, Any]:
        """
        Executes complete multi-dimensional evaluation.
        """
        start_time = time.perf_counter()

        # 1. Skill Gap Analysis
        skill_gap = SkillGapAnalyzer.analyze_gaps(resume=resume, jd=jd)

        # 2. Evidence Quality Analysis
        evidence_quality = EvidenceQualityAnalyzer.evaluate_resume(resume=resume)

        # 3. Recruiter Attention Heatmap
        heatmap = AttentionHeatmapService.generate_heatmap(resume=resume, jd=jd)

        # 4. Multi-Dimensional Scoring
        scores = ScoringEngine.calculate_scores(
            resume=resume,
            jd=jd,
            skill_gap=skill_gap,
            evidence_quality_score=evidence_quality.overall_score,
            weights=weights,
        )

        # 5. Narrative Explanation & Recommendations (AI with deterministic fallback)
        explanation: str
        recommendations: list[str] = []
        provider_used: str = settings.llm_provider
        model_used: str = (
            settings.ollama_model
            if settings.llm_provider == "ollama"
            else settings.azure_openai_deployment_name
        )

        if force_nlp_only or settings.app_env == "test":
            explanation, recommendations = cls._generate_deterministic_explanation(
                scores, skill_gap, evidence_quality, jd
            )
            provider_used = "nlp_deterministic"
            model_used = "eval_rules_v1"
        else:
            try:
                # Build concise context for LLM prompt
                user_prompt = (
                    f"TARGET JOB: {jd.job_title} ({jd.seniority_level})\n"
                    f"COMPANY: {jd.company or 'Not specified'}\n"
                    f"MATCH SCORE: {scores.job_match_score}/100\n"
                    f"SKILLS SCORE: {scores.skills_score}/100 (Coverage: {skill_gap.summary.required_coverage_pct}% required)\n"
                    f"EVIDENCE QUALITY: {scores.evidence_quality_score}/100\n"
                    f"STRONG MATCHES: {', '.join([s.name for s in skill_gap.skills if s.match_status == 'strong_match'][:8]) or 'None'}\n"
                    f"MISSING SKILLS: {', '.join([s.name for s in skill_gap.skills if s.match_status == 'missing'][:6]) or 'None'}\n"
                    f"WEAK EVIDENCE SKILLS: {', '.join([it.skill_or_claim for it in evidence_quality.items if it.quality_level == 'weak'][:5]) or 'None'}\n\n"
                    f"Please generate a comprehensive narrative explanation and 3 to 5 prioritized, fact-grounded recommendations."
                )

                safe_user_prompt = PromptGuard.wrap_in_secure_boundary(user_prompt)

                ai_output = await ai_gateway.generate_json(
                    system_prompt=EVAL_SYSTEM_PROMPT,
                    user_prompt=safe_user_prompt,
                    schema_class=AIEvaluationOutput,
                )
                explanation = ai_output.get("explanation", "")
                recommendations = ai_output.get("recommendations", [])

                if not explanation:
                    explanation, recommendations = cls._generate_deterministic_explanation(
                        scores, skill_gap, evidence_quality, jd
                    )
            except (AIUnavailableException, Exception) as exc:
                logger.warning(
                    "AI explanation generation unavailable, using deterministic evaluator: %s",
                    str(exc),
                )
                explanation, recommendations = cls._generate_deterministic_explanation(
                    scores, skill_gap, evidence_quality, jd
                )
                provider_used = "nlp_fallback"
                model_used = "eval_rules_v1"

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.info(
            "Completed resume evaluation [score=%.1f, elapsed_ms=%.1f, provider=%s]",
            scores.job_match_score,
            elapsed_ms,
            provider_used,
        )

        return {
            "composite_score": scores.job_match_score,
            "scores_breakdown": scores,
            "skill_gap_analysis": skill_gap,
            "evidence_quality_analysis": evidence_quality,
            "attention_heatmap": heatmap,
            "recommendations": recommendations,
            "explanation": explanation,
            "llm_provider": provider_used,
            "llm_model": model_used,
        }

    @classmethod
    def _generate_deterministic_explanation(
        cls,
        scores: ScoreBreakdown,
        skill_gap: SkillGapAnalysis,
        evidence: EvidenceQualityAnalysis,
        jd: CategorizedRequirements,
    ) -> tuple[str, list[str]]:
        """Generates structured, explainable narrative without requiring external LLM."""
        score = scores.job_match_score
        target_role = jd.job_title or "Target Role"

        # Fit classification
        if score >= 80:
            fit_summary = f"Strong overall alignment ({score}% match) with the requirements for {target_role}."
        elif score >= 60:
            fit_summary = f"Moderate alignment ({score}% match) with core qualifications present for {target_role}, alongside several addressable skill gaps."
        else:
            fit_summary = f"Limited alignment ({score}% match) detected between the current candidate profile and {target_role}."

        # Skills details
        strong_skills = [s.name for s in skill_gap.skills if s.match_status == "strong_match"]
        missing_skills = [s.name for s in skill_gap.skills if s.match_status == "missing"]
        weak_evidence_items = [
            it.skill_or_claim for it in evidence.items if it.quality_level == "weak"
        ]

        paragraphs = [
            f"### Overview\n{fit_summary}",
            f"### Skill Alignment\n"
            f"The candidate profile covers {skill_gap.summary.required_coverage_pct}% of the required competencies and "
            f"{skill_gap.summary.overall_coverage_pct}% of total skills mentioned. "
            + (
                f"Key confirmed strengths include: {', '.join(strong_skills[:6])}. "
                if strong_skills
                else ""
            )
            + (
                f"Notable gaps or unverified technologies include: {', '.join(missing_skills[:6])}."
                if missing_skills
                else "No critical skill omissions detected."
            ),
            f"### Evidence Quality & ATS Salience\n"
            f"Evidence Quality is rated at {scores.evidence_quality_score}/100. "
            f"Found {evidence.strong_count} statements with measurable outcomes, {evidence.better_count} contextual bullets, "
            f"and {evidence.weak_count} skills listed without supporting project detail. "
            f"Strengthening bare keyword entries with verified metrics will significantly increase recruiter interest.",
        ]

        explanation = "\n\n".join(paragraphs)

        # Prioritized recommendations
        recommendations: list[str] = []
        if missing_skills:
            recommendations.append(
                f"Address primary skill gaps in {', '.join(missing_skills[:3])} by highlighting relevant coursework, personal projects, or transferable experience if you have applied them."
            )
        if weak_evidence_items:
            recommendations.append(
                f"Elevate evidence for '{weak_evidence_items[0]}': replace bare skill listing with an action-driven bullet point demonstrating real application."
            )
        if scores.achievement_strength_score < 70:
            recommendations.append(
                "Incorporate quantifiable metrics (e.g. % performance increase, latency reduction, user volume) into your experience bullet points where factual data is available."
            )
        if not recommendations:
            recommendations.append(
                "Ensure your most relevant projects and leadership contributions are placed prominently at the top of your resume."
            )

        return explanation, recommendations
