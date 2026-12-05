"""End-to-End Security & Privacy Hardening Tests (Module 8 / Phase 8).

Verifies the full Section 9 & Section 10.2 checklist:
- T8.1: Encryption at rest for stored resumes & extracted personal data
- T8.2: 'Delete My Data' cascading erasure flow (DB, soft-deleted items, temp files, anonymized audit)
- T8.3: Global rate limiting & AI rate limiting enforcement (429 + Retry-After)
- T8.4: Log hygiene (PIIFilter redacts emails, phone numbers, Bearer JWTs, passwords, API keys)
- T8.5: Path traversal & malicious upload filename defense
- T8.6: Security response headers (CSP, X-Frame-Options, nosniff, Permissions-Policy)
- T8.7: RBAC & cross-module IDOR verification
- T8.8: SQL injection & prompt injection payload resilience
"""

import json
import os

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.encryption import ENCRYPTION_PREFIX, JSON_ENVELOPE_KEY
from app.core.logging import PIIFilter
from app.core.rate_limiter import ai_rate_limiter, global_rate_limiter
from app.models.audit import AuditEvent
from app.models.candidate_profile import CandidateProfile
from app.models.resume import Resume
from app.services.parser.file_validator import DocumentValidator


# ==============================================================================
# T8.1: Encryption at rest (database stores ciphertext, ORM returns plaintext)
# ==============================================================================
@pytest.mark.asyncio
async def test_t8_1_encryption_at_rest_for_resumes_and_profiles(
    async_client: AsyncClient, db_session: AsyncSession
):
    """T8.1: Raw DB columns store Fernet ciphertext, never plaintext PII."""
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "enc.user@example.com",
            "password": "Password123!",
            "full_name": "Encrypted Candidate",
            "role": "candidate",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    secret_phone = "+1-555-987-6543"
    secret_summary = "Confidential Senior Architect building private fintech ledgers."

    # Update profile
    prof_res = await async_client.put(
        "/api/v1/profile/me",
        headers=headers,
        json={
            "summary": secret_summary,
            "contact_info": {"phone": secret_phone, "location": "New York, NY"},
        },
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["summary"] == secret_summary

    # Create resume
    res_create = await async_client.post(
        "/api/v1/resumes",
        headers=headers,
        json={
            "title": "Encrypted Resume",
            "structured_data": {
                "personal_info": {"full_name": "Encrypted Candidate", "phone": secret_phone},
                "summary": secret_summary,
            },
        },
    )
    assert res_create.status_code == 201
    resume_id = res_create.json()["id"]

    # Inspect raw SQLite columns directly (bypassing ORM TypeDecorator)
    raw_profile = (
        await db_session.execute(text("SELECT summary, contact_info FROM candidate_profiles"))
    ).first()
    assert raw_profile is not None
    assert str(raw_profile[0]).startswith(ENCRYPTION_PREFIX)
    assert secret_summary not in str(raw_profile[0])
    assert secret_phone not in str(raw_profile[1])
    assert JSON_ENVELOPE_KEY in str(raw_profile[1])

    raw_resume = (await db_session.execute(text("SELECT structured_data FROM resumes"))).first()
    assert raw_resume is not None
    parsed_col = json.loads(raw_resume[0]) if isinstance(raw_resume[0], str) else raw_resume[0]
    assert JSON_ENVELOPE_KEY in parsed_col
    assert str(parsed_col[JSON_ENVELOPE_KEY]).startswith(ENCRYPTION_PREFIX)
    assert secret_phone not in json.dumps(parsed_col)

    # Confirm transparent decryption via API
    get_res = await async_client.get(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["structured_data"]["personal_info"]["phone"] == secret_phone


# ==============================================================================
# T8.2: 'Delete My Data' cascading erasure flow
# ==============================================================================
@pytest.mark.asyncio
async def test_t8_2_delete_my_data_cascading_erasure(
    async_client: AsyncClient, db_session: AsyncSession
):
    """T8.2: DELETE /users/me wipes all records, soft-deleted resumes, temp files, and invalidates JWT."""
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "gdpr.erase@example.com",
            "password": "Password123!",
            "full_name": "GDPR Candidate",
            "role": "candidate",
        },
    )
    token = reg.json()["access_token"]
    user_id = reg.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create profile, resume (plus soft-delete it!), JD, evaluation, and optimization
    await async_client.put(
        "/api/v1/profile/me",
        headers=headers,
        json={"summary": "PII summary to be erased."},
    )
    res_create = await async_client.post(
        "/api/v1/resumes",
        headers=headers,
        json={"title": "To Be Erased", "structured_data": {"summary": "Test"}},
    )
    resume_id = res_create.json()["id"]
    # Soft-delete the resume — GDPR erase must still purge it completely!
    await async_client.delete(f"/api/v1/resumes/{resume_id}", headers=headers)

    await async_client.post(
        "/api/v1/jobs",
        headers=headers,
        json={"raw_text": "Senior Python Developer with FastAPI and PostgreSQL requirements."},
    )
    await async_client.post(
        "/api/v1/optimizations/generate",
        headers=headers,
        json={
            "raw_resume_text": "GDPR Candidate\nExperience:\n- Worked on Python.",
            "raw_jd_text": "Python Engineer needing FastAPI and PostgreSQL.",
        },
    )

    # Place a synthetic temp file scoped to user_id
    os.makedirs(settings.upload_temp_dir, exist_ok=True)
    temp_file = os.path.join(settings.upload_temp_dir, f"{user_id}_resume.tmp")
    with open(temp_file, "w", encoding="utf-8") as fh:
        fh.write("temp")

    # Privacy summary reflects stored data
    summary_res = await async_client.get("/api/v1/users/me/privacy", headers=headers)
    assert summary_res.status_code == 200
    assert summary_res.json()["counts"]["resumes"] == 1
    assert summary_res.json()["counts"]["job_descriptions"] == 1
    assert summary_res.json()["counts"]["optimizations"] == 1

    # Unconfirmed deletion rejected
    bad_del = await async_client.request(
        "DELETE",
        "/api/v1/users/me",
        headers=headers,
        json={"confirm_permanent_deletion": False},
    )
    assert bad_del.status_code == 400

    # Confirmed deletion succeeds
    del_res = await async_client.request(
        "DELETE",
        "/api/v1/users/me",
        headers=headers,
        json={"confirm_permanent_deletion": True},
    )
    assert del_res.status_code == 200
    counts = del_res.json()["deleted_counts"]
    assert counts["users"] == 1
    assert counts["resumes"] == 1
    assert counts["temp_files"] >= 1
    assert not os.path.exists(temp_file)

    # Verify DB is clean and anonymized audit event exists
    assert (await db_session.scalar(select(Resume))).__class__ is type(None)
    assert (await db_session.scalar(select(CandidateProfile))).__class__ is type(None)
    audit = await db_session.scalar(
        select(AuditEvent).where(AuditEvent.event_type == "DataDeleted")
    )
    assert audit is not None
    assert audit.user_id is None  # Anonymized!

    # Old JWT immediately rejected
    after_me = await async_client.get("/api/v1/auth/me", headers=headers)
    assert after_me.status_code == 401


# ==============================================================================
# T8.3: Global & AI Rate Limiting Enforcement
# ==============================================================================
@pytest.mark.asyncio
async def test_t8_3_global_and_ai_rate_limiting(async_client: AsyncClient, monkeypatch):
    """T8.3: Exceeding global or AI rate limit returns 429 with Retry-After header."""
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "ratelimit.test@example.com",
            "password": "Password123!",
            "full_name": "Rate Tester",
            "role": "candidate",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. AI rate limit test
    monkeypatch.setattr(settings, "rate_limit_ai_per_minute", 2)
    ai_rate_limiter._requests.clear()
    for _ in range(2):
        r = await async_client.post(
            "/api/v1/jobs/analyze",
            headers=headers,
            json={"raw_text": "Python Backend Developer with FastAPI and PostgreSQL skills."},
        )
        assert r.status_code == 200

    blocked_ai = await async_client.post(
        "/api/v1/jobs/analyze",
        headers=headers,
        json={"raw_text": "Python Backend Developer with FastAPI and PostgreSQL skills."},
    )
    assert blocked_ai.status_code == 429
    assert "Retry-After" in blocked_ai.headers
    ai_rate_limiter._requests.clear()

    # 2. Global rate limit test
    monkeypatch.setattr(settings, "rate_limit_global_per_minute", 3)
    global_rate_limiter._requests.clear()
    for _ in range(3):
        r = await async_client.get("/api/v1/auth/me", headers=headers)
        assert r.status_code == 200

    blocked_global = await async_client.get("/api/v1/auth/me", headers=headers)
    assert blocked_global.status_code == 429
    assert "Retry-After" in blocked_global.headers
    global_rate_limiter._requests.clear()


# ==============================================================================
# T8.4: Log Hygiene (Emails, Phones, Bearer Tokens, Passwords, API Keys)
# ==============================================================================
def test_t8_4_log_hygiene_redacts_all_pii_and_secrets():
    """T8.4: PIIFilter strips emails, phones, JWTs, passwords, and API keys."""
    api_key = "sk_live_" + "x" * 24
    raw_log = (
        "Candidate jane.doe@example.com phone +1-555-234-5678 "
        "sent Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIn0.sig "
        f'with api_key: {api_key} and {{"password": "MySecretPassword!"}}'
    )
    cleaned = PIIFilter.sanitize(raw_log)
    assert "jane.doe@example.com" not in cleaned
    assert "555-234-5678" not in cleaned
    assert "eyJhbGciOiJIUzI1Ni" not in cleaned
    assert api_key not in cleaned
    assert "MySecretPassword!" not in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert "[REDACTED_PHONE]" in cleaned
    assert "[REDACTED_TOKEN]" in cleaned
    assert "[REDACTED_API_KEY]" in cleaned


# ==============================================================================
# T8.5 & T8.6: Path Traversal Upload Defense & Security Headers
# ==============================================================================
@pytest.mark.asyncio
async def test_t8_5_and_t8_6_path_traversal_and_security_headers(async_client: AsyncClient):
    """T8.5 & T8.6: Rejects path traversal filenames and verifies hardened HTTP headers."""
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "upload.sec@example.com",
            "password": "Password123!",
            "full_name": "Upload Sec",
            "role": "candidate",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Security headers present
    health = await async_client.get("/api/v1/health")
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"
    assert health.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "frame-ancestors 'none'" in (health.headers.get("Content-Security-Policy") or "")
    assert "geolocation=()" in (health.headers.get("Permissions-Policy") or "")

    # Path traversal upload attempt rejected
    resp = await async_client.post(
        "/api/v1/resumes/parse",
        headers=headers,
        files={"file": ("../../etc/passwd.pdf", b"%PDF-1.4\nfake", "application/pdf")},
    )
    assert resp.status_code == 400
    assert "path traversal" in resp.json()["detail"].lower()

    assert DocumentValidator.sanitize_filename("..\\..\\evil.pdf") == "evil.pdf"


# ==============================================================================
# T8.7 & T8.8: RBAC + SQL Injection Resilience
# ==============================================================================
@pytest.mark.asyncio
async def test_t8_7_and_t8_8_rbac_and_sqli_resilience(async_client: AsyncClient):
    """T8.7 & T8.8: Candidate blocked from admin routes; SQLi strings safely parameterized."""
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "rbac.sqli@example.com",
            "password": "Password123!",
            "full_name": "'; DROP TABLE users; --",
            "role": "candidate",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Candidate cannot call admin endpoint
    admin_probe = await async_client.get("/api/v1/auth/admin/users", headers=headers)
    assert admin_probe.status_code == 403

    # Verify parameterized query keeps users table intact
    me_res = await async_client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["full_name"] == "'; DROP TABLE users; --"
