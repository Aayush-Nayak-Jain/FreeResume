"""Evaluation ORM Model (Module 6)."""

import uuid
from typing import Any

from sqlalchemy import JSON, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Evaluation(Base, TimestampMixin):
    """AI Evaluation Model storing compatibility score, skill gap, evidence quality, and heatmap."""

    __tablename__ = "evaluations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    job_description_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("job_descriptions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    composite_score: Mapped[float] = mapped_column(
        Numeric(5, 2),
        nullable=False,
    )
    scores_breakdown: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    skill_gap_analysis: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    evidence_quality_analysis: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    attention_heatmap: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    recommendations: Mapped[list[Any]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )
    explanation: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    llm_provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="ollama",
    )
    llm_model: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    # Relationships
    user = relationship("User", backref="evaluations")
    resume = relationship("Resume", backref="evaluations")
    job_description = relationship("JobDescription", backref="evaluations")

    def __repr__(self) -> str:
        return f"<Evaluation(id={self.id}, score={self.composite_score}, user_id={self.user_id})>"
