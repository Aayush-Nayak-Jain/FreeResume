"""Resume Optimization ORM Model (Module 7 / Phase 6)."""

import uuid
from typing import Any

from sqlalchemy import JSON, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.encryption import EncryptedJSON
from app.models.base import Base, TimestampMixin


class ResumeOptimization(Base, TimestampMixin):
    """Stores fact-grounded optimization suggestions and explicit human approval state."""

    __tablename__ = "resume_optimizations"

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
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    job_description_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("job_descriptions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    evaluation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("evaluations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_role: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="Target Role",
    )
    original_snapshot: Mapped[dict[str, Any]] = mapped_column(
        EncryptedJSON,
        default=dict,
        nullable=False,
    )
    suggestions: Mapped[list[Any]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )
    reordering_plan: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    integrity_report: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="pending_review",
        nullable=False,
    )
    applied_resume_version: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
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
    user = relationship("User", backref="optimizations")
    resume = relationship("Resume", backref="optimizations")
    job_description = relationship("JobDescription", backref="optimizations")
    evaluation = relationship("Evaluation", backref="optimizations")

    def __repr__(self) -> str:
        return f"<ResumeOptimization(id={self.id}, status='{self.status}', user_id={self.user_id})>"
