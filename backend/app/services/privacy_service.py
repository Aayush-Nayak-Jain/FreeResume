"""Privacy & Cascading Data Erasure Service (Module 8 / Section 9 & Section 7.1)."""

import os
import shutil
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import delete, func, inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.models.audit import AuditEvent
from app.models.candidate_profile import CandidateProfile
from app.models.evaluation import Evaluation
from app.models.job_description import JobDescription
from app.models.optimization import ResumeOptimization
from app.models.resume import Resume, ResumeVersion
from app.models.user import User
from app.schemas.privacy import DataDeletionResponse, PrivacySummaryResponse


class PrivacyService:
    """Handles privacy inspection and full GDPR-style 'Delete My Data' erasure."""

    @classmethod
    async def get_privacy_summary(cls, db: AsyncSession, user: User) -> PrivacySummaryResponse:
        """Returns counts of all data artifacts stored for the authenticated user."""
        uid = user.id
        resumes_count = int(
            await db.scalar(select(func.count()).select_from(Resume).where(Resume.user_id == uid))
            or 0
        )
        versions_count = int(
            await db.scalar(
                select(func.count()).select_from(ResumeVersion).where(ResumeVersion.user_id == uid)
            )
            or 0
        )
        jds_count = int(
            await db.scalar(
                select(func.count())
                .select_from(JobDescription)
                .where(JobDescription.user_id == uid)
            )
            or 0
        )
        evals_count = int(
            await db.scalar(
                select(func.count()).select_from(Evaluation).where(Evaluation.user_id == uid)
            )
            or 0
        )
        opts_count = int(
            await db.scalar(
                select(func.count())
                .select_from(ResumeOptimization)
                .where(ResumeOptimization.user_id == uid)
            )
            or 0
        )
        profile_exists = (
            await db.scalar(select(CandidateProfile.id).where(CandidateProfile.user_id == uid))
            is not None
        )

        return PrivacySummaryResponse(
            user_id=str(uid),
            email=user.email,
            counts={
                "candidate_profiles": 1 if profile_exists else 0,
                "resumes": resumes_count,
                "resume_versions": versions_count,
                "job_descriptions": jds_count,
                "evaluations": evals_count,
                "optimizations": opts_count,
            },
        )

    @classmethod
    async def delete_all_user_data(
        cls,
        db: AsyncSession,
        user: User,
        confirm: bool,
        client_ip: str | None = None,
    ) -> DataDeletionResponse:
        """
        Permanently erases all user data:
        - Uploaded / temp files tied to user_id
        - Vector embeddings (if embeddings table exists)
        - Optimizations, evaluations, resume versions, resumes (incl. soft-deleted), JDs, profile, and user account
        - Logs an anonymized AuditEvent (user_id=None, zero PII)
        """
        if not confirm:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Confirmation required: confirm_permanent_deletion must be true.",
            )

        uid = user.id

        # 1. Remove any temporary files scoped to this user
        deleted_files = cls._purge_user_temp_files(uid)

        # 2. Remove vector embeddings if pgvector embeddings table exists
        deleted_embeddings = 0
        conn = await db.connection()
        has_embeddings = await conn.run_sync(
            lambda sync_conn: inspect(sync_conn).has_table("embeddings")
        )
        if has_embeddings:
            res_emb = await db.execute(
                text("DELETE FROM embeddings WHERE user_id = :uid"),
                {"uid": str(uid)},
            )
            deleted_embeddings = int(getattr(res_emb, "rowcount", 0) or 0)

        # 3. Hard-delete all dependent entities & account
        opt_res = await db.execute(
            delete(ResumeOptimization).where(ResumeOptimization.user_id == uid)
        )
        eval_res = await db.execute(delete(Evaluation).where(Evaluation.user_id == uid))
        ver_res = await db.execute(delete(ResumeVersion).where(ResumeVersion.user_id == uid))
        res_res = await db.execute(delete(Resume).where(Resume.user_id == uid))
        jd_res = await db.execute(delete(JobDescription).where(JobDescription.user_id == uid))
        prof_res = await db.execute(delete(CandidateProfile).where(CandidateProfile.user_id == uid))
        user_res = await db.execute(delete(User).where(User.id == uid))

        counts = {
            "users": int(getattr(user_res, "rowcount", 0) or 0),
            "candidate_profiles": int(getattr(prof_res, "rowcount", 0) or 0),
            "resumes": int(getattr(res_res, "rowcount", 0) or 0),
            "resume_versions": int(getattr(ver_res, "rowcount", 0) or 0),
            "job_descriptions": int(getattr(jd_res, "rowcount", 0) or 0),
            "evaluations": int(getattr(eval_res, "rowcount", 0) or 0),
            "optimizations": int(getattr(opt_res, "rowcount", 0) or 0),
            "embeddings": deleted_embeddings,
            "temp_files": deleted_files,
        }

        # 4. Record anonymized AuditEvent (user_id=None, zero PII)
        audit = AuditEvent(
            id=uuid.uuid4(),
            user_id=None,
            event_type="DataDeleted",
            payload={"deleted_counts": counts},
            ip_address=client_ip,
        )
        db.add(audit)
        await db.commit()

        logger.info("Completed full GDPR user data deletion [counts=%s]", counts)
        return DataDeletionResponse(
            status="deleted",
            deleted_counts=counts,
            audit_event_recorded=True,
            deleted_at=datetime.now(UTC),
        )

    @staticmethod
    def _purge_user_temp_files(user_id: uuid.UUID) -> int:
        """Removes any ephemeral files in upload_temp_dir associated with user_id."""
        removed = 0
        temp_dir = settings.upload_temp_dir
        if not os.path.isdir(temp_dir):
            return 0

        user_prefix = str(user_id)
        for entry in os.listdir(temp_dir):
            if user_prefix in entry:
                full_path = os.path.join(temp_dir, entry)
                try:
                    if os.path.isdir(full_path):
                        shutil.rmtree(full_path)
                    else:
                        os.remove(full_path)
                    removed += 1
                except OSError:
                    pass
        return removed
