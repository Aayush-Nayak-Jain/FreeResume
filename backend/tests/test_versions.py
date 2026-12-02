"""Unit, Security, and Integration Tests for Multi-Version Resume Intelligence (Module 10 / Phase 7).

Verifies:
- T10.1: Create role-specific version -> consistent with master profile facts
- T10.2: Compare 3+ versions -> shows match score and skill coverage per version
- T10.3: New JD close to existing version -> identifies closest version + match %, recommends using it
- T10.4: New JD unlike any version -> flags no good fit, recommends creating a new version
- T10.5: Consistency check across versions -> catches employer, date, degree, and unverified skill contradictions
- Soft-delete & restore, immutable revision history, version diffing, and IDOR defense
"""

import pytest
from httpx import AsyncClient


def sample_master_profile_payload() -> dict:
    return {
        "headline": "Full-Stack & Data Systems Engineer",
        "summary": (
            "Engineer experienced in Python backend APIs, PostgreSQL data modeling, "
            "PyTorch machine learning workflows, and React TypeScript web apps."
        ),
        "contact_info": {
            "phone": "+1-555-0100",
            "location": "Austin, TX",
            "github_url": "https://github.com/alex-master",
        },
        "skills": [
            {"name": "Python", "category": "technical", "proficiency": "expert"},
            {"name": "FastAPI", "category": "technical", "proficiency": "expert"},
            {"name": "PostgreSQL", "category": "technical", "proficiency": "expert"},
            {"name": "Docker", "category": "tool", "proficiency": "intermediate"},
            {"name": "PyTorch", "category": "technical", "proficiency": "intermediate"},
            {"name": "SQL", "category": "technical", "proficiency": "expert"},
            {"name": "Pandas", "category": "technical", "proficiency": "intermediate"},
            {"name": "React", "category": "technical", "proficiency": "intermediate"},
            {"name": "TypeScript", "category": "technical", "proficiency": "intermediate"},
        ],
        "experience": [
            {
                "company": "CloudScale Systems",
                "title": "Software Engineer",
                "location": "Austin, TX",
                "start_date": "2022-01",
                "end_date": "Present",
                "is_current": True,
                "bullets": [
                    "Built scalable REST APIs using Python, FastAPI, and PostgreSQL, cutting latency by 30%.",
                    "Trained PyTorch classification pipelines and evaluated precision/recall metrics on Pandas datasets.",
                    "Developed React and TypeScript analytics dashboards for internal stakeholders.",
                ],
                "technologies": [
                    "Python",
                    "FastAPI",
                    "PostgreSQL",
                    "PyTorch",
                    "React",
                    "TypeScript",
                ],
            }
        ],
        "education": [
            {
                "institution": "State University",
                "degree": "Master of Computer Applications",
                "field_of_study": "Computer Science",
                "start_date": "2019",
                "end_date": "2021",
                "grade": "3.9 GPA",
            }
        ],
        "projects": [
            {
                "title": "Semantic ATS Matcher",
                "description": "NLP pipeline with PyTorch embeddings and PostgreSQL pgvector.",
                "technologies": ["Python", "PyTorch", "PostgreSQL"],
                "bullets": ["Evaluated semantic matching across 100+ resume-JD pairs."],
            },
            {
                "title": "High-Throughput API Gateway",
                "description": "Containerized FastAPI microservice using Docker and PostgreSQL.",
                "technologies": ["Python", "FastAPI", "Docker", "PostgreSQL"],
                "bullets": ["Handled 5k requests/sec with automated health probes."],
            },
        ],
        "certifications": [
            {
                "name": "AWS Certified Cloud Practitioner",
                "issuer": "Amazon Web Services",
                "issue_date": "2023",
            }
        ],
    }


async def register_and_seed_profile(async_client: AsyncClient, email: str) -> str:
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Alex Master",
            "role": "candidate",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    prof_res = await async_client.put(
        "/api/v1/profile/me",
        headers=headers,
        json=sample_master_profile_payload(),
    )
    assert prof_res.status_code == 200
    return token


# ==============================================================================
# T10.1: Create role-specific version consistent with master profile facts
# ==============================================================================
@pytest.mark.asyncio
async def test_t10_1_create_role_specific_version_from_master(async_client: AsyncClient):
    """T10.1: Generates role-specific version grounded strictly in master profile facts."""
    token = await register_and_seed_profile(async_client, "t10.1@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    gen_res = await async_client.post(
        "/api/v1/versions/generate",
        headers=headers,
        json={
            "target_role": "Backend Developer",
            "title": "Backend Developer - FastAPI",
            "raw_jd_text": (
                "Backend Developer requiring Python, FastAPI, PostgreSQL, and Docker microservices."
            ),
        },
    )
    assert gen_res.status_code == 201
    data = gen_res.json()
    assert data["consistency_report"]["is_consistent"] is True
    assert data["consistency_report"]["contradictions"] == []
    assert data["resume"]["target_role"] == "Backend Developer"
    assert data["resume"]["version_number"] == 1
    assert data["initial_match_score"] >= 70.0

    # Verify employer, dates, and education preserved verbatim
    sd = data["resume"]["structured_data"]
    assert sd["experience"][0]["company"] == "CloudScale Systems"
    assert sd["experience"][0]["start_date"] == "2022-01"
    assert sd["education"][0]["institution"] == "State University"
    # Verify API Gateway project prioritized first for Backend Developer
    assert sd["projects"][0]["title"] == "High-Throughput API Gateway"


# ==============================================================================
# T10.2, T10.3, T10.4: Compare 3+ versions, closest fit vs no good fit
# ==============================================================================
@pytest.mark.asyncio
async def test_t10_2_to_t10_4_compare_three_versions_and_recommend(async_client: AsyncClient):
    """
    T10.2: Compare 3+ versions showing match score and skill coverage per version.
    T10.3: Close JD identifies best existing version without forcing a new one.
    T10.4: Unrelated JD flags no good fit and recommends creating a new version.
    """
    token = await register_and_seed_profile(async_client, "t10.compare@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Create 3 distinct role-focused resume versions
    v1_backend = await async_client.post(
        "/api/v1/resumes",
        headers=headers,
        json={
            "title": "Backend Developer Resume",
            "target_role": "Backend Developer",
            "structured_data": {
                "personal_info": {"full_name": "Alex Master", "email": "t10.compare@example.com"},
                "summary": "Backend engineer specializing in Python, FastAPI, PostgreSQL, and Docker.",
                "skills": [
                    {"name": "Python", "category": "technical"},
                    {"name": "FastAPI", "category": "technical"},
                    {"name": "PostgreSQL", "category": "technical"},
                    {"name": "Docker", "category": "tool"},
                ],
                "experience": [
                    {
                        "company": "CloudScale Systems",
                        "title": "Software Engineer",
                        "start_date": "2022-01",
                        "end_date": "Present",
                        "bullets": [
                            "Built scalable REST APIs using Python, FastAPI, and PostgreSQL, cutting latency by 30%.",
                            "Containerized services with Docker for cloud deployments.",
                        ],
                    }
                ],
                "education": [
                    {
                        "institution": "State University",
                        "degree": "Master of Computer Applications",
                        "start_date": "2019",
                        "end_date": "2021",
                    }
                ],
                "projects": [
                    {
                        "title": "High-Throughput API Gateway",
                        "description": "FastAPI and PostgreSQL microservice.",
                        "technologies": ["Python", "FastAPI", "Docker", "PostgreSQL"],
                        "bullets": ["Handled 5k requests/sec."],
                    }
                ],
            },
        },
    )
    v2_data = await async_client.post(
        "/api/v1/resumes",
        headers=headers,
        json={
            "title": "Data Scientist Resume",
            "target_role": "Data Scientist",
            "structured_data": {
                "personal_info": {"full_name": "Alex Master", "email": "t10.compare@example.com"},
                "summary": "Data Scientist focused on SQL, Pandas, and PyTorch statistical modeling.",
                "skills": [
                    {"name": "Python", "category": "technical"},
                    {"name": "SQL", "category": "technical"},
                    {"name": "Pandas", "category": "technical"},
                    {"name": "PyTorch", "category": "technical"},
                ],
                "experience": [
                    {
                        "company": "CloudScale Systems",
                        "title": "Software Engineer",
                        "start_date": "2022-01",
                        "end_date": "Present",
                        "bullets": ["Evaluated precision/recall metrics on Pandas datasets."],
                    }
                ],
                "education": [
                    {
                        "institution": "State University",
                        "degree": "Master of Computer Applications",
                        "start_date": "2019",
                        "end_date": "2021",
                    }
                ],
            },
        },
    )
    v3_frontend = await async_client.post(
        "/api/v1/resumes",
        headers=headers,
        json={
            "title": "Frontend UI Resume",
            "target_role": "Frontend Developer",
            "structured_data": {
                "personal_info": {"full_name": "Alex Master", "email": "t10.compare@example.com"},
                "summary": "Frontend Engineer building React and TypeScript interfaces.",
                "skills": [
                    {"name": "React", "category": "technical"},
                    {"name": "TypeScript", "category": "technical"},
                ],
                "experience": [
                    {
                        "company": "CloudScale Systems",
                        "title": "Software Engineer",
                        "start_date": "2022-01",
                        "end_date": "Present",
                        "bullets": ["Developed React and TypeScript analytics dashboards."],
                    }
                ],
                "education": [
                    {
                        "institution": "State University",
                        "degree": "Master of Computer Applications",
                        "start_date": "2019",
                        "end_date": "2021",
                    }
                ],
            },
        },
    )
    assert v1_backend.status_code == 201
    assert v2_data.status_code == 201
    assert v3_frontend.status_code == 201

    backend_id = v1_backend.json()["id"]

    # T10.2 & T10.3: Compare all 3 against a Backend Python/FastAPI JD
    cmp_close = await async_client.post(
        "/api/v1/versions/compare",
        headers=headers,
        json={
            "raw_jd_text": (
                "Senior Backend Engineer\n"
                "Required Qualifications:\n"
                "- 2+ years Python, FastAPI, PostgreSQL, and Docker experience.\n"
                "- Bachelor's or Master's degree in Computer Science."
            ),
            "fit_threshold": 70.0,
        },
    )
    assert cmp_close.status_code == 200
    close_data = cmp_close.json()
    assert close_data["compared_count"] == 3
    assert len(close_data["versions"]) == 3
    # Every entry reports match score & skill coverage
    for entry in close_data["versions"]:
        assert 0.0 <= entry["match_score"] <= 100.0
        assert 0.0 <= entry["required_skill_coverage_pct"] <= 100.0

    # T10.3: Correctly identifies Backend Developer Resume as closest fit, doesn't force new one
    assert close_data["recommendation_action"] == "use_existing_version"
    assert close_data["no_good_fit"] is False
    assert close_data["recommended_resume_id"] == backend_id
    assert close_data["recommended_match_score"] >= 70.0

    # T10.4: Unrelated JD (iOS Swift Developer) -> flags no good fit, recommends new version
    cmp_unlike = await async_client.post(
        "/api/v1/versions/compare",
        headers=headers,
        json={
            "raw_jd_text": (
                "Lead iOS Mobile Developer\n"
                "Required Qualifications:\n"
                "- 5+ years building native apps with Swift, SwiftUI, Xcode, and CoreData.\n"
                "- Published iOS App Store apps using Combine and UIKit."
            ),
            "fit_threshold": 70.0,
        },
    )
    assert cmp_unlike.status_code == 200
    unlike_data = cmp_unlike.json()
    assert unlike_data["compared_count"] == 3
    assert unlike_data["no_good_fit"] is True
    assert unlike_data["recommendation_action"] == "create_new_version"


# ==============================================================================
# T10.5: Consistency check across versions (catches employer/date/degree/skill lies)
# ==============================================================================
@pytest.mark.asyncio
async def test_t10_5_consistency_check_detects_contradictions(async_client: AsyncClient):
    """T10.5: Detects factual contradictions against master profile and across versions."""
    token = await register_and_seed_profile(async_client, "t10.5@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create a consistent version
    consistent_res = await async_client.post(
        "/api/v1/versions/generate",
        headers=headers,
        json={"target_role": "Backend Engineer"},
    )
    assert consistent_res.status_code == 201
    consistent_id = consistent_res.json()["resume"]["id"]

    # Audit just the consistent version -> passes
    audit_clean = await async_client.post(
        "/api/v1/versions/consistency-check",
        headers=headers,
        json={"resume_ids": [consistent_id]},
    )
    assert audit_clean.status_code == 200
    assert audit_clean.json()["is_consistent"] is True
    assert audit_clean.json()["contradictions"] == []

    # 2. Create a contradictory version (wrong dates, fake employer, wrong degree, unverified skill)
    contradictory_res = await async_client.post(
        "/api/v1/resumes",
        headers=headers,
        json={
            "title": "Contradictory Version",
            "target_role": "Staff Architect",
            "structured_data": {
                "skills": [
                    {"name": "Python", "category": "technical"},
                    {"name": "Rust", "category": "technical"},  # Not in master!
                ],
                "experience": [
                    {
                        "company": "CloudScale Systems",
                        "title": "Software Engineer",
                        "start_date": "2018-01",  # Contradicts 2022-01 in master!
                        "end_date": "Present",
                        "bullets": ["Worked on backend."],
                    },
                    {
                        "company": "Invented Corp",  # Not in master!
                        "title": "CTO",
                        "start_date": "2020",
                        "end_date": "2021",
                        "bullets": ["Led company."],
                    },
                ],
                "education": [
                    {
                        "institution": "State University",
                        "degree": "PhD in Quantum Computing",  # Contradicts MCA in master!
                        "start_date": "2019",
                        "end_date": "2021",
                    }
                ],
            },
        },
    )
    assert contradictory_res.status_code == 201

    audit_dirty = await async_client.post(
        "/api/v1/versions/consistency-check",
        headers=headers,
        json={},
    )
    assert audit_dirty.status_code == 200
    report = audit_dirty.json()
    assert report["is_consistent"] is False
    fields_flagged = {c["field"] for c in report["contradictions"]}
    assert "employment_dates" in fields_flagged
    assert "employer" in fields_flagged
    assert "education" in fields_flagged
    assert "skill_technology" in fields_flagged


# ==============================================================================
# Soft-Delete, Restore, Immutable History, Version Diff & IDOR Defense
# ==============================================================================
@pytest.mark.asyncio
async def test_version_history_diff_soft_delete_and_idor(async_client: AsyncClient):
    """Tests immutable revision history, version diffing, soft-delete/restore, and IDOR checks."""
    token_a = await register_and_seed_profile(async_client, "t10.owner@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Generate version
    gen_res = await async_client.post(
        "/api/v1/versions/generate",
        headers=headers_a,
        json={"target_role": "ML Engineer", "title": "ML Engineer Resume"},
    )
    resume_id = gen_res.json()["resume"]["id"]

    # Update resume to create Version 2 while preserving immutable Version 1
    upd_res = await async_client.put(
        f"/api/v1/resumes/{resume_id}",
        headers=headers_a,
        json={
            "structured_data": {
                "summary": "Updated ML Engineer summary focusing on PyTorch.",
                "skills": [
                    {"name": "Python", "category": "technical"},
                    {"name": "PyTorch", "category": "technical"},
                    {"name": "Docker", "category": "tool"},
                ],
                "experience": gen_res.json()["resume"]["structured_data"]["experience"],
                "education": gen_res.json()["resume"]["structured_data"]["education"],
                "projects": gen_res.json()["resume"]["structured_data"]["projects"],
            }
        },
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["version_number"] == 2

    # Fetch immutable history -> has v2 and v1
    hist_res = await async_client.get(f"/api/v1/versions/{resume_id}/history", headers=headers_a)
    assert hist_res.status_code == 200
    hist_data = hist_res.json()
    assert hist_data["current_version"] == 2
    assert len(hist_data["versions"]) == 2
    assert [v["version_number"] for v in hist_data["versions"]] == [2, 1]

    # Compute diff between v1 and v2
    diff_res = await async_client.post(
        "/api/v1/versions/diff",
        headers=headers_a,
        json={
            "left_resume_id": resume_id,
            "left_version_number": 1,
            "right_version_number": 2,
        },
    )
    assert diff_res.status_code == 200
    diff = diff_res.json()
    assert diff["summary_changed"] is True
    assert len(diff["removed_skills"]) >= 1

    # Soft-delete resume -> disappears from GET /resumes/{id} (404)
    del_res = await async_client.delete(f"/api/v1/resumes/{resume_id}", headers=headers_a)
    assert del_res.status_code == 204
    assert (
        await async_client.get(f"/api/v1/resumes/{resume_id}", headers=headers_a)
    ).status_code == 404

    # Restore soft-deleted resume -> accessible again with full history intact!
    restore_res = await async_client.post(
        f"/api/v1/versions/{resume_id}/restore", headers=headers_a
    )
    assert restore_res.status_code == 200
    assert restore_res.json()["id"] == resume_id
    assert (
        await async_client.get(f"/api/v1/resumes/{resume_id}", headers=headers_a)
    ).status_code == 200

    # IDOR Check: User B cannot access User A's history, compare, diff, or restore
    reg_b = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "t10.attacker@example.com",
            "password": "Password123!",
            "full_name": "Attacker",
            "role": "candidate",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    assert (
        await async_client.get(f"/api/v1/versions/{resume_id}/history", headers=headers_b)
    ).status_code == 404
    assert (
        await async_client.post(
            "/api/v1/versions/compare",
            headers=headers_b,
            json={"resume_ids": [resume_id], "raw_jd_text": "Python Developer with FastAPI."},
        )
    ).status_code == 403
    assert (
        await async_client.post(
            f"/api/v1/versions/{resume_id}/restore",
            headers=headers_b,
        )
    ).status_code == 403
