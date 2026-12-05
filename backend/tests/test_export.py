"""Export-Fidelity, Re-Parse, and Security Tests (Module 9 / Phase 9)."""

import io

import docx
import pymupdf
import pytest
from httpx import AsyncClient

from app.services.parser_service import ParserService


def sample_export_resume() -> dict:
    return {
        "title": "Backend Engineer Export Resume",
        "target_role": "Backend Engineer",
        "structured_data": {
            "personal_info": {
                "full_name": "Morgan Taylor",
                "email": "morgan.taylor@example.com",
                "phone": "+1-555-321-7654",
                "location": "Seattle, WA",
            },
            "summary": "Backend Engineer building scalable Python and FastAPI microservices.",
            "skills": [
                {"name": "Python", "category": "technical"},
                {"name": "FastAPI", "category": "technical"},
                {"name": "PostgreSQL", "category": "technical"},
                {"name": "Docker", "category": "tool"},
            ],
            "experience": [
                {
                    "company": "CloudScale Corp",
                    "title": "Software Engineer",
                    "start_date": "2022",
                    "end_date": "Present",
                    "bullets": [
                        "Engineered REST APIs using Python and FastAPI, reducing latency by 30%."
                    ],
                }
            ],
            "education": [
                {
                    "institution": "State Tech University",
                    "degree": "Bachelor of Science in Computer Science",
                    "start_date": "2018",
                    "end_date": "2022",
                }
            ],
            "projects": [
                {
                    "title": "Vector Search Engine",
                    "description": "Built semantic search with PostgreSQL.",
                    "technologies": ["Python", "PostgreSQL"],
                    "bullets": [],
                }
            ],
        },
    }


@pytest.mark.asyncio
async def test_t9_1_pdf_export_metadata_stripped_and_reparse(async_client: AsyncClient):
    """T9.1: Exported PDF strips metadata and cleanly re-parses via Module 4 Parser."""
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "export.pdf@example.com",
            "password": "Password123!",
            "full_name": "Morgan Taylor",
            "role": "candidate",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    create_res = await async_client.post(
        "/api/v1/resumes",
        headers=headers,
        json=sample_export_resume(),
    )
    resume_id = create_res.json()["id"]

    exp_res = await async_client.get(
        f"/api/v1/resumes/{resume_id}/export?format=pdf",
        headers=headers,
    )
    assert exp_res.status_code == 200
    assert exp_res.headers["content-type"] == "application/pdf"
    assert exp_res.headers.get("X-Content-Type-Options") == "nosniff"
    pdf_bytes = exp_res.content
    assert pdf_bytes.startswith(b"%PDF-")

    # Verify stripped metadata
    pdf_doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    meta = pdf_doc.metadata or {}
    assert not meta.get("author")
    assert not meta.get("title")
    assert not meta.get("keywords")
    pdf_doc.close()

    # Re-parse exported PDF through Module 4 ParserService
    reparsed = ParserService.parse_document_bytes(
        file_bytes=pdf_bytes,
        filename="exported.pdf",
        content_type="application/pdf",
    )
    assert reparsed.structured_data.personal_info.email == "morgan.taylor@example.com"
    reparsed_skills = {s.name.lower() for s in reparsed.structured_data.skills}
    assert "python" in reparsed_skills
    assert "fastapi" in reparsed_skills
    assert "postgresql" in reparsed_skills


@pytest.mark.asyncio
async def test_t9_2_docx_export_metadata_stripped_and_reparse(async_client: AsyncClient):
    """T9.2: Exported DOCX strips core_properties and cleanly re-parses via Module 4 Parser."""
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "export.docx@example.com",
            "password": "Password123!",
            "full_name": "Morgan Taylor",
            "role": "candidate",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    create_res = await async_client.post(
        "/api/v1/resumes",
        headers=headers,
        json=sample_export_resume(),
    )
    resume_id = create_res.json()["id"]

    exp_res = await async_client.get(
        f"/api/v1/resumes/{resume_id}/export?format=docx",
        headers=headers,
    )
    assert exp_res.status_code == 200
    docx_bytes = exp_res.content
    assert docx_bytes.startswith(b"PK\x03\x04")

    # Verify stripped core_properties metadata
    doc = docx.Document(io.BytesIO(docx_bytes))
    assert doc.core_properties.author == ""
    assert doc.core_properties.title == ""
    assert doc.core_properties.comments == ""

    # Re-parse exported DOCX through Module 4 ParserService
    reparsed = ParserService.parse_document_bytes(
        file_bytes=docx_bytes,
        filename="exported.docx",
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert reparsed.structured_data.personal_info.email == "morgan.taylor@example.com"
    reparsed_skills = {s.name.lower() for s in reparsed.structured_data.skills}
    assert "python" in reparsed_skills
    assert "docker" in reparsed_skills


@pytest.mark.asyncio
async def test_t9_3_and_t9_4_print_xss_escape_preview_and_idor(async_client: AsyncClient):
    """T9.3 & T9.4: Escapes XSS payloads in Print HTML, supports preview export, and enforces IDOR."""
    reg_a = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "export.owner@example.com",
            "password": "Password123!",
            "full_name": "Owner",
            "role": "candidate",
        },
    )
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    # Preview export with XSS payload in summary
    xss_payload = {
        "title": "XSS Test",
        "structured_data": {
            "personal_info": {"full_name": "<script>alert(1)</script>"},
            "summary": "Developer <img src=x onerror=alert(1)> using Python.",
            "skills": [{"name": "Python"}],
        },
    }
    print_res = await async_client.post(
        "/api/v1/resumes/export-preview?format=print",
        headers=headers_a,
        json=xss_payload,
    )
    assert print_res.status_code == 200
    assert "<script>" not in print_res.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in print_res.text

    # Preview PDF export
    pdf_prev = await async_client.post(
        "/api/v1/resumes/export-preview?format=pdf",
        headers=headers_a,
        json=sample_export_resume(),
    )
    assert pdf_prev.status_code == 200
    assert pdf_prev.content.startswith(b"%PDF-")

    # IDOR check: User B cannot export User A's saved resume
    create_a = await async_client.post(
        "/api/v1/resumes",
        headers=headers_a,
        json=sample_export_resume(),
    )
    resume_a_id = create_a.json()["id"]

    reg_b = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "export.attacker@example.com",
            "password": "Password123!",
            "full_name": "Attacker",
            "role": "candidate",
        },
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    idor_res = await async_client.get(
        f"/api/v1/resumes/{resume_a_id}/export?format=pdf",
        headers=headers_b,
    )
    assert idor_res.status_code == 404
