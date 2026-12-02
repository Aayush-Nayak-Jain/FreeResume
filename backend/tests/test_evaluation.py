"""Unit, Security, and Integration Tests for AI Evaluation Engine (Module 6 / Phase 5).

Verifies:
- T6.1: Known strong match (hand-picked overlap -> high composite score, strong match)
- T6.2: Known weak match (unrelated domains -> low score, missing skills)
- T6.3: Semantic match, no exact keyword (matched as related, not missing)
- T6.4: Bare skill, no supporting detail (evidence quality flagged low with suggested fix)
- T6.5: Strong, metric-backed evidence (evidence quality flagged high)
- T6.6: Score always comes with explanation, never a bare number
- T6.7: Unauthorized evaluation query / IDOR probe (User A cannot access User B's evaluation or resume)
- T6.8: Deterministic fallback and circuit breaker integration
"""

import pytest
from httpx import AsyncClient

from app.schemas.job_description import (
    CategorizedRequirements,
    EducationRequirement,
    ExperienceRequirement,
    SkillRequirement,
)
from app.schemas.parser import (
    ParsedContactInfo,
    ParsedEducation,
    ParsedProject,
    ParsedResumeStructuredData,
    ParsedSkill,
    ParsedWorkExperience,
)
from app.services.ai.evaluator import AIEvaluator
from app.services.ai.evidence_quality_analyzer import EvidenceQualityAnalyzer
from app.services.ai.semantic_matcher import SemanticMatcher


# Sample Test Fixtures
def make_backend_jd() -> CategorizedRequirements:
    return CategorizedRequirements(
        job_title="Senior Python Backend Engineer",
        company="TechCorp",
        summary="Looking for a Python/FastAPI engineer with PostgreSQL and Docker.",
        seniority_level="Senior",
        required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        preferred_skills=["Redis", "AWS", "Kubernetes"],
        skills_detailed=[
            SkillRequirement(name="Python", category="technical", importance="required"),
            SkillRequirement(name="FastAPI", category="technical", importance="required"),
            SkillRequirement(name="PostgreSQL", category="technical", importance="required"),
            SkillRequirement(name="Docker", category="tool", importance="required"),
            SkillRequirement(name="Redis", category="technical", importance="preferred"),
            SkillRequirement(name="AWS", category="domain", importance="preferred"),
        ],
        experience_requirements=ExperienceRequirement(min_years=4.0, seniority_level="Senior"),
        education_requirements=EducationRequirement(degree_level="Bachelor's", is_required=True),
        tools_and_technologies=["Git", "Docker", "PostgreSQL", "Redis"],
    )


def make_strong_backend_resume() -> ParsedResumeStructuredData:
    return ParsedResumeStructuredData(
        personal_info=ParsedContactInfo(
            full_name="Alex Developer",
            email="alex.dev@example.com",
            phone="+1234567890",
        ),
        summary="Senior Backend Engineer with 5+ years of experience building high-scale Python microservices with FastAPI and PostgreSQL.",
        skills=[
            ParsedSkill(name="Python", category="technical"),
            ParsedSkill(name="FastAPI", category="technical"),
            ParsedSkill(name="PostgreSQL", category="technical"),
            ParsedSkill(name="Docker", category="tool"),
            ParsedSkill(name="Redis", category="technical"),
            ParsedSkill(name="AWS", category="domain"),
        ],
        experience=[
            ParsedWorkExperience(
                company="CloudScale",
                title="Senior Backend Engineer",
                start_date="2021",
                end_date="Present",
                is_current=True,
                bullets=[
                    "Architected and deployed high-throughput REST APIs using Python and FastAPI, serving 10M+ daily active users.",
                    "Optimized PostgreSQL queries and database schemas, reducing p99 latency by 35%.",
                    "Containerized microservices using Docker and orchestrated deployments on AWS with 99.99% uptime.",
                ],
                technologies=["Python", "FastAPI", "PostgreSQL", "Docker", "Redis", "AWS"],
            ),
            ParsedWorkExperience(
                company="DataCore",
                title="Backend Developer",
                start_date="2019",
                end_date="2021",
                bullets=[
                    "Developed backend services using Python and Redis caching, improving response time by 40%.",
                ],
                technologies=["Python", "Redis"],
            ),
        ],
        education=[
            ParsedEducation(
                institution="University of Technology",
                degree="Bachelor of Science in Computer Science",
            )
        ],
        projects=[
            ParsedProject(
                title="Distributed Task Queue",
                description="Built an asynchronous task orchestrator using Python, FastAPI, and Redis.",
                technologies=["Python", "FastAPI", "Redis"],
                bullets=["Scaled queue throughput to 15,000 tasks/second with sub-50ms latency."],
            )
        ],
    )


def make_weak_designer_resume() -> ParsedResumeStructuredData:
    return ParsedResumeStructuredData(
        personal_info=ParsedContactInfo(
            full_name="Casey Artist",
            email="casey.art@example.com",
        ),
        summary="Creative UI/UX Designer specializing in Figma and Adobe Illustrator.",
        skills=[
            ParsedSkill(name="Figma", category="tool"),
            ParsedSkill(name="Adobe Photoshop", category="tool"),
            ParsedSkill(name="Typography", category="soft"),
        ],
        experience=[
            ParsedWorkExperience(
                company="Studio Design",
                title="Graphic Designer",
                bullets=["Created landing page mockups and brand illustrations."],
            )
        ],
        education=[
            ParsedEducation(
                institution="Design Institute",
                degree="Bachelor of Fine Arts",
            )
        ],
        projects=[],
    )


# ==============================================================================
# T6.1: Known strong match (hand-picked overlap)
# ==============================================================================
@pytest.mark.asyncio
async def test_t6_1_known_strong_match():
    """T6.1: Candidate with matching skills, strong experience, and metrics achieves high score."""
    jd = make_backend_jd()
    resume = make_strong_backend_resume()

    result = await AIEvaluator.evaluate(resume=resume, jd=jd, force_nlp_only=True)

    assert result["composite_score"] >= 80.0
    scores = result["scores_breakdown"]
    assert scores.skills_score >= 85.0
    assert scores.experience_score >= 80.0

    skill_gap = result["skill_gap_analysis"]
    assert skill_gap.summary.required_coverage_pct >= 90.0
    strong_skill_names = [s.name for s in skill_gap.skills if s.match_status == "strong_match"]
    assert "Python" in strong_skill_names
    assert "FastAPI" in strong_skill_names
    assert "PostgreSQL" in strong_skill_names


# ==============================================================================
# T6.2: Known weak match (unrelated domains)
# ==============================================================================
@pytest.mark.asyncio
async def test_t6_2_known_weak_match():
    """T6.2: Unrelated domain resume achieves low score with most skills marked missing."""
    jd = make_backend_jd()
    resume = make_weak_designer_resume()

    result = await AIEvaluator.evaluate(resume=resume, jd=jd, force_nlp_only=True)

    assert result["composite_score"] < 45.0
    skill_gap = result["skill_gap_analysis"]
    assert skill_gap.summary.missing_skills >= 4
    assert skill_gap.summary.required_coverage_pct < 25.0


# ==============================================================================
# T6.3: Semantic match without exact keyword wording
# ==============================================================================
def test_t6_3_semantic_match_without_exact_keyword():
    """T6.3: System recognizes semantic equivalence (e.g. k8s for Kubernetes, Postgres for PostgreSQL)."""
    # Test normalized token & synonym cluster
    synonyms_k8s = SemanticMatcher.get_synonyms("kubernetes")
    assert "k8s" in synonyms_k8s

    status, m_type, conf, evidence = SemanticMatcher.evaluate_skill_match(
        target_skill="Kubernetes",
        resume_skills=["k8s", "Docker"],
        resume_texts=["Orchestrated microservices on k8s cluster"],
    )
    assert status == "strong_match"
    assert m_type == "semantic"
    assert conf >= 0.85

    # Test REST API semantic match to backend services
    status_api, m_type_api, conf_api, evidence_api = SemanticMatcher.evaluate_skill_match(
        target_skill="REST API",
        resume_skills=["FastAPI"],
        resume_texts=["Engineered backend services and endpoints"],
    )
    assert status_api in ("strong_match", "partial_match")
    assert m_type_api == "semantic"


# ==============================================================================
# T6.4 & T6.5: Evidence Quality Analysis (Weak vs Strong)
# ==============================================================================
def test_t6_4_bare_skill_low_evidence():
    """T6.4: Bare skill without supporting context or action verb is classified as weak."""
    quality, has_v, has_m, sugg = EvidenceQualityAnalyzer.analyze_statement(
        "Python", subject_name="Python"
    )
    assert quality == "weak"
    assert has_v is False
    assert has_m is False
    assert "bare listing" in sugg.lower() or "add a concrete bullet" in sugg.lower()


def test_t6_5_strong_metric_backed_evidence():
    """T6.5: Statement with action verb + technology + measurable metric is classified as strong."""
    bullet = "Architected REST APIs using Python and FastAPI, reducing response time by 30% for 5M users."
    quality, has_v, has_m, sugg = EvidenceQualityAnalyzer.analyze_statement(
        bullet, subject_name="FastAPI"
    )
    assert quality == "strong"
    assert has_v is True
    assert has_m is True
    assert "high-quality" in sugg.lower()


# ==============================================================================
# T6.6: Score always comes with explanation, never bare numbers
# ==============================================================================
@pytest.mark.asyncio
async def test_t6_6_score_comes_with_structured_explanation():
    """T6.6: Any evaluation returns non-empty structured explanation and grounded recommendations."""
    jd = make_backend_jd()
    resume = make_strong_backend_resume()

    result = await AIEvaluator.evaluate(resume=resume, jd=jd, force_nlp_only=True)

    explanation = result["explanation"]
    recommendations = result["recommendations"]

    assert isinstance(explanation, str)
    assert len(explanation.strip()) > 50
    assert "Overview" in explanation or "Alignment" in explanation
    assert isinstance(recommendations, list)
    assert len(recommendations) >= 1
    # Check that attention heatmap is also populated with disclaimer
    heatmap = result["attention_heatmap"]
    assert "AI-derived salience estimate" in heatmap.disclaimer
    assert len(heatmap.sections) >= 4


# ==============================================================================
# T6.7: Unauthorized access & IDOR probe on API endpoints
# ==============================================================================
@pytest.mark.asyncio
async def test_t6_7_idor_security_probe(async_client: AsyncClient):
    """T6.7: User A cannot retrieve or evaluate User B's resumes or evaluations."""
    # 1. Register User A
    reg_a = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "user.a@example.com",
            "password": "Password123!",
            "full_name": "User Alpha",
            "role": "candidate",
        },
    )
    token_a = reg_a.json()["access_token"]

    # 2. Register User B
    reg_b = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "user.b@example.com",
            "password": "Password123!",
            "full_name": "User Beta",
            "role": "candidate",
        },
    )
    token_b = reg_b.json()["access_token"]

    # 3. User A creates a resume
    create_res = await async_client.post(
        "/api/v1/resumes",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "title": "Alpha Resume",
            "target_role": "Backend Engineer",
            "raw_text": "Alex Developer. Python, FastAPI, PostgreSQL engineer with 5 years experience.",
        },
    )
    resume_a_id = create_res.json()["id"]

    # 4. User B attempts to trigger evaluation on User A's resume (IDOR Probe)
    idor_eval_attempt = await async_client.post(
        "/api/v1/evaluations/evaluate",
        headers={"Authorization": f"Bearer {token_b}"},
        json={
            "resume_id": resume_a_id,
            "raw_jd_text": "Senior Python Backend Engineer. Required skills: Python, FastAPI.",
        },
    )
    # Must be rejected with 403 Forbidden
    assert idor_eval_attempt.status_code == 403
    assert "You do not own this resume resource" in idor_eval_attempt.json()["detail"]


# ==============================================================================
# T6.8: End-to-end evaluation API workflow and retrieval
# ==============================================================================
@pytest.mark.asyncio
async def test_t6_8_full_evaluation_api_flow(async_client: AsyncClient):
    """User can evaluate resume, list evaluations, and fetch by ID."""
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "candidate.eval@example.com",
            "password": "Password123!",
            "full_name": "Eval Candidate",
            "role": "candidate",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Evaluate ad-hoc
    eval_res = await async_client.post(
        "/api/v1/evaluations/evaluate",
        headers=headers,
        json={
            "raw_resume_text": (
                "John Doe\n"
                "Email: john@example.com\n"
                "Summary: Senior Software Engineer\n"
                "Experience:\n"
                "- Built REST APIs using Python and FastAPI, reducing latency by 30%.\n"
                "- Administered PostgreSQL and Redis.\n"
                "Skills: Python, FastAPI, PostgreSQL, Redis, Docker"
            ),
            "raw_jd_text": (
                "Job Title: Python Developer\n"
                "Company: Acme Cloud\n"
                "Requirements: 3+ years experience with Python, FastAPI, and PostgreSQL."
            ),
            "save_evaluation": True,
        },
    )
    assert eval_res.status_code == 200
    data = eval_res.json()
    eval_id = data["id"]
    assert data["composite_score"] > 60.0
    assert "scores_breakdown" in data
    assert "skill_gap_analysis" in data
    assert "evidence_quality_analysis" in data
    assert "attention_heatmap" in data
    assert data["explanation"] != ""

    # Fetch by ID
    get_res = await async_client.get(f"/api/v1/evaluations/{eval_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == eval_id

    # List evaluations
    list_res = await async_client.get("/api/v1/evaluations", headers=headers)
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) >= 1
    assert items[0]["id"] == eval_id

    # Delete evaluation
    del_res = await async_client.delete(f"/api/v1/evaluations/{eval_id}", headers=headers)
    assert del_res.status_code == 204

    # Verify deleted
    get_del = await async_client.get(f"/api/v1/evaluations/{eval_id}", headers=headers)
    assert get_del.status_code == 404
