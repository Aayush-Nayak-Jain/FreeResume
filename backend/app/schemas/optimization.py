"""Resume Optimization Schemas for Module 7 (Phase 6)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.job_description import CategorizedRequirements, WeightsConfig
from app.schemas.parser import ParsedResumeStructuredData

SuggestionType = Literal[
    "bullet_rewrite",
    "skill_surfacing",
    "summary_tailoring",
    "section_reorder",
    "evidence_prompt",
]

SuggestionStatus = Literal["pending", "approved", "rejected", "applied"]


class IntegrityCheckResult(BaseModel):
    """Result of programmatic AI Integrity verification (Section 7)."""

    is_grounded: bool = Field(
        default=True,
        description="True when suggestion introduces no fabricated metrics, skills, or roles",
    )
    unverified_metrics: list[str] = Field(default_factory=list)
    unverified_technologies: list[str] = Field(default_factory=list)
    traceable_source: str | None = Field(
        default=None,
        description="Candidate fact/section from which this suggestion is derived",
    )
    sanitized_or_rejected: bool = Field(default=False)
    violation_reason: str | None = Field(default=None)


class OptimizationSuggestion(BaseModel):
    """Single actionable, fact-grounded optimization proposal requiring human approval."""

    id: str = Field(..., description="Unique suggestion identifier within optimization session")
    suggestion_type: SuggestionType
    target_section: Literal[
        "summary", "experience", "projects", "skills", "education", "certifications", "layout"
    ]
    target_entry_index: int | None = Field(
        default=None,
        description="Index into experience/projects list if applicable",
    )
    target_bullet_index: int | None = Field(
        default=None,
        description="Index into bullets list if applicable",
    )
    title: str = Field(..., max_length=200)
    original_text: str | None = Field(default=None)
    suggested_text: str | None = Field(default=None)
    rationale: str = Field(..., description="Why this change helps alignment with the target JD")
    source_evidence: str = Field(
        ...,
        description="Exact candidate-provided evidence grounding this suggestion",
    )
    missing_evidence_prompt: str | None = Field(
        default=None,
        description="Guidance for candidate to supply missing real metrics or context manually",
    )
    impact_level: Literal["high", "medium", "low"] = Field(default="medium")
    status: SuggestionStatus = Field(default="pending")
    user_edited_text: str | None = Field(
        default=None,
        description="Optional candidate-edited replacement text supplying real metrics",
    )
    integrity: IntegrityCheckResult = Field(default_factory=IntegrityCheckResult)


class ReorderingRecommendation(BaseModel):
    """Recommended section and bullet ordering tailored to JD salience."""

    current_section_order: list[str] = Field(default_factory=list)
    recommended_section_order: list[str] = Field(default_factory=list)
    rationale: str = Field(default="")
    bullet_priority_hints: list[str] = Field(default_factory=list)


class IntegritySummaryReport(BaseModel):
    """Session-level AI Integrity audit report (Section 7)."""

    all_suggestions_grounded: bool = Field(default=True)
    total_suggestions: int = Field(default=0)
    verified_count: int = Field(default=0)
    hallucinations_blocked: int = Field(default=0)
    blocked_details: list[str] = Field(default_factory=list)
    prompt_injection_detected: bool = Field(default=False)
    human_approval_required: bool = Field(default=True)


class OptimizationGenerateRequest(BaseModel):
    """Request payload to generate fact-grounded optimization suggestions."""

    resume_id: uuid.UUID | None = Field(default=None)
    job_description_id: uuid.UUID | None = Field(default=None)
    evaluation_id: uuid.UUID | None = Field(
        default=None,
        description="Optional existing evaluation ID to build optimizations from",
    )
    raw_resume_text: str | None = Field(default=None, max_length=50000)
    structured_resume: ParsedResumeStructuredData | None = Field(default=None)
    raw_jd_text: str | None = Field(default=None, max_length=50000)
    structured_jd: CategorizedRequirements | None = Field(default=None)
    weights_config: WeightsConfig | None = Field(default=None)
    save_session: bool = Field(default=True)


class SuggestionDecision(BaseModel):
    """Candidate's explicit approval or rejection decision for one suggestion."""

    suggestion_id: str
    decision: Literal["approved", "rejected", "pending"]
    custom_text: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional user-edited text (e.g. candidate filled in a real metric)",
    )


class OptimizationReviewRequest(BaseModel):
    """Batch human review decisions before applying changes."""

    decisions: list[SuggestionDecision] = Field(..., min_length=1)


class OptimizationApplyRequest(BaseModel):
    """Explicit human approval gate to materialize approved changes into a resume version."""

    approved_suggestion_ids: list[str] | None = Field(
        default=None,
        description="Explicit list of suggestion IDs to approve and apply; if omitted, uses already-approved suggestions",
    )
    custom_texts: dict[str, str] = Field(
        default_factory=dict,
        description="Optional map of suggestion_id -> candidate-edited text",
    )
    create_new_resume: bool = Field(
        default=False,
        description="If true, creates a new tailored Resume copy linked to parent_version_id instead of adding a version on the existing Resume",
    )
    new_resume_title: str | None = Field(default=None, max_length=255)


class OptimizationApplyResponse(BaseModel):
    """Result returned after candidate explicitly approves and applies optimizations."""

    optimization_id: uuid.UUID
    resume_id: uuid.UUID
    new_version_number: int
    applied_suggestion_ids: list[str]
    preserved_previous_version: int
    updated_structured_data: dict[str, Any]
    status: str


class OptimizationResponse(BaseModel):
    """Full optimization session response payload."""

    id: uuid.UUID
    user_id: uuid.UUID
    resume_id: uuid.UUID | None = None
    job_description_id: uuid.UUID | None = None
    evaluation_id: uuid.UUID | None = None
    target_role: str
    original_snapshot: dict[str, Any]
    suggestions: list[OptimizationSuggestion]
    reordering_plan: ReorderingRecommendation
    integrity_report: IntegritySummaryReport
    status: str
    applied_resume_version: int | None = None
    llm_provider: str
    llm_model: str | None = None
    created_at: datetime
    updated_at: datetime


class OptimizationSummaryResponse(BaseModel):
    """Lightweight summary for optimization history lists."""

    id: uuid.UUID
    resume_id: uuid.UUID | None = None
    job_description_id: uuid.UUID | None = None
    target_role: str
    total_suggestions: int
    approved_count: int
    status: str
    applied_resume_version: int | None = None
    llm_provider: str
    created_at: datetime
