"""AI Evaluation Schemas for Module 6."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.job_description import CategorizedRequirements, WeightsConfig
from app.schemas.parser import ParsedResumeStructuredData


class ScoreBreakdown(BaseModel):
    """Detailed multi-dimensional score breakdown (Section 5.3 & 5.7)."""

    job_match_score: float = Field(
        ..., ge=0.0, le=100.0, description="Overall weighted match score"
    )
    skills_score: float = Field(..., ge=0.0, le=100.0, description="Skill alignment score")
    experience_score: float = Field(
        ..., ge=0.0, le=100.0, description="Experience/seniority match score"
    )
    projects_score: float = Field(..., ge=0.0, le=100.0, description="Project relevance score")
    education_score: float = Field(
        ..., ge=0.0, le=100.0, description="Education requirement match score"
    )
    semantic_similarity_score: float = Field(
        ..., ge=0.0, le=100.0, description="Embedding-based semantic similarity score"
    )
    certifications_score: float = Field(
        ..., ge=0.0, le=100.0, description="Certifications alignment score"
    )
    evidence_quality_score: float = Field(
        ..., ge=0.0, le=100.0, description="Quality of supporting proof across statements"
    )
    achievement_strength_score: float = Field(
        ..., ge=0.0, le=100.0, description="Presence of measurable metrics & outcomes"
    )
    completeness_score: float = Field(
        ..., ge=0.0, le=100.0, description="Resume section and profile completeness"
    )
    ats_compatibility_score: float = Field(
        ..., ge=0.0, le=100.0, description="ATS scan friendliness & format hygiene"
    )
    weights_applied: dict[str, float] = Field(
        default_factory=lambda: {
            "skills": 0.40,
            "experience": 0.20,
            "projects": 0.15,
            "education": 0.10,
            "semantic_similarity": 0.10,
            "certifications": 0.05,
        }
    )


class SkillMatchItem(BaseModel):
    """Detailed skill match classification against JD requirement (Section 5.4)."""

    name: str = Field(..., min_length=1, max_length=100)
    category: str = Field(default="technical")
    importance: Literal["required", "preferred", "bonus"] = Field(default="required")
    match_status: Literal["strong_match", "partial_match", "missing"] = Field(...)
    match_type: Literal["exact", "semantic", "none"] = Field(default="none")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    candidate_evidence: str | None = Field(
        default=None,
        description="Verifiable excerpt or bullet point found in resume",
    )
    recommendation: str | None = Field(
        default=None,
        description="Grounded suggestion to highlight evidence without fabricating",
    )


class SkillGapSummary(BaseModel):
    """Aggregated skill gap metrics."""

    total_jd_skills: int = Field(default=0)
    strong_matches: int = Field(default=0)
    partial_matches: int = Field(default=0)
    missing_skills: int = Field(default=0)
    required_coverage_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    overall_coverage_pct: float = Field(default=0.0, ge=0.0, le=100.0)


class SkillGapAnalysis(BaseModel):
    """Comprehensive skill gap evaluation (Section 5.4)."""

    summary: SkillGapSummary = Field(default_factory=SkillGapSummary)
    skills: list[SkillMatchItem] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    """Evidence quality assessment for a specific skill or resume claim (Section 5.5)."""

    skill_or_claim: str
    quality_level: Literal["weak", "better", "strong"]
    context_found: str | None = None
    has_action_verb: bool = False
    has_metrics: bool = False
    suggestion: str = Field(
        ...,
        description="Actionable suggestion to strengthen proof without inventing claims",
    )


class EvidenceQualityAnalysis(BaseModel):
    """Resume-wide evidence quality analysis (Section 5.5)."""

    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    strong_count: int = Field(default=0)
    better_count: int = Field(default=0)
    weak_count: int = Field(default=0)
    items: list[EvidenceItem] = Field(default_factory=list)


class SectionAttention(BaseModel):
    """Salience and visual heatmap representation for a resume section (Section 5.6)."""

    section: str
    salience_pct: float = Field(..., ge=0.0, le=100.0)
    visual_bar: str = Field(..., description="ASCII representation, e.g. ██████████")
    factors: list[str] = Field(default_factory=list)


class AttentionHeatmap(BaseModel):
    """Recruiter Attention Heatmap (Section 5.6)."""

    disclaimer: str = Field(
        default=(
            "AI-derived salience estimate based on section placement, JD skill density, "
            "and measurable achievements. Not a claim of real human eye-tracking. "
            "Protected attributes are never used."
        )
    )
    sections: list[SectionAttention] = Field(default_factory=list)
    top_focal_points: list[str] = Field(default_factory=list)


class EvaluationCreateRequest(BaseModel):
    """Request payload to trigger an evaluation between a resume and a job description."""

    resume_id: uuid.UUID | None = Field(
        default=None,
        description="ID of existing saved Resume entity",
    )
    job_description_id: uuid.UUID | None = Field(
        default=None,
        description="ID of existing saved Job Description entity",
    )
    raw_resume_text: str | None = Field(
        default=None,
        description="Raw resume text for ad-hoc evaluation without saving",
    )
    structured_resume: ParsedResumeStructuredData | None = Field(
        default=None,
        description="Structured resume data if already parsed",
    )
    raw_jd_text: str | None = Field(
        default=None,
        description="Raw pasted JD text for ad-hoc evaluation without saving",
    )
    structured_jd: CategorizedRequirements | None = Field(
        default=None,
        description="Structured JD requirements if already extracted",
    )
    weights_config: WeightsConfig | None = Field(
        default=None,
        description="Optional custom scoring weights",
    )
    save_evaluation: bool = Field(
        default=True,
        description="Whether to persist the evaluation result to the database",
    )


class EvaluationResponse(BaseModel):
    """Complete evaluation report response."""

    id: uuid.UUID
    user_id: uuid.UUID
    resume_id: uuid.UUID | None = None
    job_description_id: uuid.UUID | None = None
    composite_score: float = Field(..., ge=0.0, le=100.0)
    scores_breakdown: ScoreBreakdown
    skill_gap_analysis: SkillGapAnalysis
    evidence_quality_analysis: EvidenceQualityAnalysis
    attention_heatmap: AttentionHeatmap
    recommendations: list[str] = Field(default_factory=list)
    explanation: str
    llm_provider: str
    llm_model: str | None = None
    created_at: datetime


class EvaluationSummaryResponse(BaseModel):
    """Condensed evaluation summary for list views."""

    id: uuid.UUID
    user_id: uuid.UUID
    resume_id: uuid.UUID | None = None
    resume_title: str | None = None
    job_description_id: uuid.UUID | None = None
    job_title: str | None = None
    company: str | None = None
    composite_score: float
    skills_score: float
    evidence_quality_score: float
    created_at: datetime
