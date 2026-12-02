"""Privacy & Data Erasure Schemas (Module 8 / Phase 8)."""

from datetime import datetime

from pydantic import BaseModel, Field


class PrivacySummaryResponse(BaseModel):
    """Summary of user's stored personal data and active security controls."""

    user_id: str
    email: str
    encryption_at_rest: str = Field(
        default="Fernet (AES-128-CBC + HMAC-SHA256)",
    )
    pii_log_redaction: bool = True
    counts: dict[str, int]


class DataDeletionRequest(BaseModel):
    """Explicit confirmation payload for permanent account & data erasure."""

    confirm_permanent_deletion: bool = Field(
        ...,
        description="Must be explicitly true to execute irreversible data erasure.",
    )


class DataDeletionResponse(BaseModel):
    """Confirmation of complete personal data deletion across DB, embeddings, and files."""

    status: str = "deleted"
    deleted_counts: dict[str, int]
    audit_event_recorded: bool = True
    deleted_at: datetime
