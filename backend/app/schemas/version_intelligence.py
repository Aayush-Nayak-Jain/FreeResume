"""Multi-Version Resume Intelligence Schemas (Module 10 / Phase 7)."""

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.job_description import CategorizedRequirements, WeightsConfig
from app.schemas.resume import ResumeResponse, ResumeVersionResponse


class VersionGenerateRequest(BaseModel):
    """Request to generate a role-specific resume version from the candidate's master profile."""

    target_role: str = Field(..., min_length=2, max_length=255)
    title: str | None = Field(default=None, max_length=255)
    job_description_id: uuid.UUID | None = Field(default=None)
    raw_jd_text: str | None = Field(default=None, max_length=50000)
    structured_jd: CategorizedRequirements | None = Field(default=None)
    master_resume_id: uuid.UUID | None = Field(
        default=None,
        description="Optional explicit master Resume ID; defaults to CandidateProfile or user's master Resume",
    )
    weights_config: WeightsConfig | None = Field(default=None)


class ConsistencyViolation(BaseModel):
    """Represents a factual contradiction between a resume version and the master profile."""

    resume_id: uuid.UUID | None = None
    version_label: str
    field: Literal["employer", "employment_dates", "education", "skill_technology", "certification"]
    master_value: str
    version_value: str
    severity: Literal["critical", "warning"] = Field(default="critical")
    message: str


class ConsistencyReport(BaseModel):
    """Result of cross-version factual consistency verification (T10.5)."""

    is_consistent: bool
    checked_versions_count: int
    contradictions: list[ConsistencyViolation] = Field(default_factory=list)
    verified_facts_summary: dict[str, int] = Field(default_factory=dict)


class VersionGenerateResponse(BaseModel):
    """Result of generating a role-specific version grounded in master profile facts."""

    resume: ResumeResponse
    consistency_report: ConsistencyReport
    tailored_highlights: list[str] = Field(default_factory=list)
    initial_match_score: float | None = None
    initial_skill_coverage_pct: float | None = None


class VersionCompareRequest(BaseModel):
    """Request to compare existing resume versions against a target JD (T10.2–T10.4)."""

    job_description_id: uuid.UUID | None = Field(default=None)
    raw_jd_text: str | None = Field(default=None, max_length=50000)
    structured_jd: CategorizedRequirements | None = Field(default=None)
    resume_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Specific resume version IDs to compare; defaults to all active user resumes",
    )
    weights_config: WeightsConfig | None = Field(default=None)
    fit_threshold: float = Field(
        default=70.0,
        ge=0.0,
        le=100.0,
        description="Minimum composite match score to consider an existing version a good fit",
    )


class VersionMatchEntry(BaseModel):
    """Evaluation summary for a single resume version against the target JD."""

    resume_id: uuid.UUID
    title: str
    target_role: str | None = ""
    is_master: bool = False
    version_number: int = 1
    match_score: float = Field(..., ge=0.0, le=100.0)
    required_skill_coverage_pct: float = Field(..., ge=0.0, le=100.0)
    overall_skill_coverage_pct: float = Field(..., ge=0.0, le=100.0)
    strong_matched_skills: list[str] = Field(default_factory=list)
    partial_matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    gap_closing_changes: list[str] = Field(default_factory=list)
    is_good_fit: bool = False


class VersionCompareResponse(BaseModel):
    """Multi-version comparison and closest-fit vs. new-version recommendation."""

    target_job_title: str
    company: str | None = None
    compared_count: int
    fit_threshold: float
    recommendation_action: Literal["use_existing_version", "create_new_version"]
    no_good_fit: bool
    recommended_resume_id: uuid.UUID | None = None
    recommended_title: str | None = None
    recommended_match_score: float | None = None
    recommendation_reason: str
    gap_closing_changes: list[str] = Field(default_factory=list)
    versions: list[VersionMatchEntry] = Field(default_factory=list)


class ConsistencyCheckRequest(BaseModel):
    """Request to verify factual consistency across versions."""

    resume_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Specific resume IDs to audit; defaults to all active user resumes",
    )


class VersionDiffRequest(BaseModel):
    """Request to diff two resume documents or two versions of a resume."""

    left_resume_id: uuid.UUID
    right_resume_id: uuid.UUID | None = Field(
        default=None,
        description="Optional second resume ID; if omitted, diffs two version_numbers of left_resume_id",
    )
    left_version_number: int | None = Field(default=None, ge=1)
    right_version_number: int | None = Field(default=None, ge=1)


class VersionDiffResponse(BaseModel):
    """Structured diff between two resume snapshots."""

    left_label: str
    right_label: str
    summary_changed: bool
    left_summary: str
    right_summary: str
    added_skills: list[str] = Field(default_factory=list)
    removed_skills: list[str] = Field(default_factory=list)
    added_projects: list[str] = Field(default_factory=list)
    removed_projects: list[str] = Field(default_factory=list)
    experience_changes: list[str] = Field(default_factory=list)
    section_order_changed: bool = False
    left_section_order: list[str] = Field(default_factory=list)
    right_section_order: list[str] = Field(default_factory=list)


class ResumeHistoryResponse(BaseModel):
    """Immutable revision history for a resume document."""

    resume_id: uuid.UUID
    title: str
    target_role: str | None = ""
    current_version: int
    versions: list[ResumeVersionResponse] = Field(default_factory=list)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)
