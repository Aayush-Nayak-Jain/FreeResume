"""ATS-Safe Resume Export Service (Module 9 / Phase 9).

Generates:
- Single-column ATS-safe PDF (via PyMuPDF) with stripped metadata & zero embedded executables
- Single-column ATS-safe DOCX (via python-docx) with stripped core_properties & escaped text
- Self-contained print-ready HTML with strict HTML escaping

Security focus (Section 11 Phase 9):
- Escapes all generated fields
- No embedded scripts, macros, or executables
- Strips unneeded document metadata
"""

import html
import io
import re
from typing import Any

import docx
import pymupdf
from docx.shared import Inches, Pt

from app.schemas.parser import ParsedResumeStructuredData
from app.services.parser.file_validator import DocumentValidator


class ResumeExportService:
    """Renders structured resume data into ATS-safe PDF, DOCX, and Print HTML."""

    @staticmethod
    def _clean_text(value: Any) -> str:
        """Strips null bytes and non-printable control characters."""
        if value is None:
            return ""
        text = str(value)
        cleaned = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", text)
        return cleaned.strip()

    @classmethod
    def _normalize_data(cls, raw_data: dict[str, Any]) -> ParsedResumeStructuredData:
        """Normalizes builder/saved dict shapes into ParsedResumeStructuredData."""
        data = dict(raw_data or {})
        # Support frontend builder's camelCase personalInfo fallback if passed
        if "personal_info" not in data and "personalInfo" in data:
            pi = data["personalInfo"]
            data["personal_info"] = {
                "full_name": pi.get("fullName", ""),
                "email": pi.get("email", ""),
                "phone": pi.get("phone", ""),
                "location": pi.get("location", ""),
                "linkedin_url": pi.get("linkedin", ""),
                "github_url": pi.get("github", ""),
            }
        try:
            return ParsedResumeStructuredData.model_validate(data)
        except Exception:
            return ParsedResumeStructuredData(
                summary=cls._clean_text(data.get("summary", "")),
            )

    @classmethod
    def _build_section_order(cls, raw_data: dict[str, Any]) -> list[str]:
        default_order = [
            "Summary",
            "Experience",
            "Skills",
            "Education",
            "Projects",
            "Certifications",
        ]
        custom_order = raw_data.get("section_order")
        if isinstance(custom_order, list) and custom_order:
            normalized = [str(s) for s in custom_order if str(s) in default_order]
            for s in default_order:
                if s not in normalized:
                    normalized.append(s)
            return normalized
        return default_order

    @classmethod
    def export_pdf(cls, raw_data: dict[str, Any]) -> bytes:
        """Generates a single-column, selectable-text ATS-safe PDF with metadata stripped."""
        resume = cls._normalize_data(raw_data)
        section_order = cls._build_section_order(raw_data)

        doc = pymupdf.open()
        # Strip all PDF metadata for privacy
        doc.set_metadata({})

        page_width, page_height = 612.0, 792.0  # US Letter
        margin_x = 50.0
        max_width = page_width - (2 * margin_x)
        page = doc.new_page(width=page_width, height=page_height)
        y = 50.0

        def ensure_space(needed: float = 24.0) -> None:
            nonlocal page, y
            if y + needed > page_height - 45.0:
                page = doc.new_page(width=page_width, height=page_height)
                y = 50.0

        def write_wrapped(
            text: str,
            fontsize: float = 10.0,
            fontname: str = "helv",
            indent: float = 0.0,
            line_height: float = 13.5,
        ) -> None:
            nonlocal y
            clean = cls._clean_text(text)
            if not clean:
                return
            words = clean.split()
            lines: list[str] = []
            current_line = ""
            avail = max_width - indent
            for word in words:
                candidate = f"{current_line} {word}".strip()
                if (
                    pymupdf.get_text_length(candidate, fontname=fontname, fontsize=fontsize)
                    <= avail
                ):
                    current_line = candidate
                else:
                    if current_line:
                        lines.append(current_line)
                    current_line = word
            if current_line:
                lines.append(current_line)

            for line in lines:
                ensure_space(line_height)
                page.insert_text(
                    (margin_x + indent, y),
                    line,
                    fontname=fontname,
                    fontsize=fontsize,
                )
                y += line_height

        def write_section_header(title: str) -> None:
            nonlocal y
            ensure_space(28.0)
            y += 6.0
            page.insert_text((margin_x, y), title.upper(), fontname="hebo", fontsize=11.0)
            y += 4.0
            page.draw_line((margin_x, y), (page_width - margin_x, y), width=0.6)
            y += 12.0

        # Header
        pi = resume.personal_info
        name = cls._clean_text(pi.full_name) or "Candidate Resume"
        write_wrapped(name, fontsize=16.0, fontname="hebo", line_height=20.0)
        contact_parts = [
            cls._clean_text(p)
            for p in [pi.email, pi.phone, pi.location, pi.linkedin_url, pi.github_url]
            if cls._clean_text(p)
        ]
        if contact_parts:
            write_wrapped(
                " | ".join(contact_parts), fontsize=9.5, fontname="helv", line_height=13.0
            )

        for sec in section_order:
            if sec == "Summary" and cls._clean_text(resume.summary):
                write_section_header("Summary")
                write_wrapped(resume.summary, fontsize=10.0)

            elif sec == "Experience" and resume.experience:
                write_section_header("Experience")
                for exp in resume.experience:
                    date_str = f"{cls._clean_text(exp.start_date)} - {cls._clean_text(exp.end_date or 'Present')}".strip(
                        " -"
                    )
                    header_line = f"{cls._clean_text(exp.title)} | {cls._clean_text(exp.company)}"
                    if date_str:
                        header_line += f" ({date_str})"
                    write_wrapped(header_line, fontsize=10.5, fontname="hebo", line_height=14.0)
                    for b in exp.bullets:
                        write_wrapped(f"- {cls._clean_text(b)}", fontsize=9.5, indent=12.0)
                    y += 3.0

            elif sec == "Skills" and resume.skills:
                write_section_header("Skills")
                skill_line = ", ".join(
                    cls._clean_text(s.name) for s in resume.skills if cls._clean_text(s.name)
                )
                write_wrapped(skill_line, fontsize=10.0)

            elif sec == "Education" and resume.education:
                write_section_header("Education")
                for edu in resume.education:
                    edu_line = f"{cls._clean_text(edu.degree)} — {cls._clean_text(edu.institution)}"
                    dates = f"{cls._clean_text(edu.start_date)} - {cls._clean_text(edu.end_date)}".strip(
                        " -"
                    )
                    if dates:
                        edu_line += f" ({dates})"
                    if cls._clean_text(edu.grade):
                        edu_line += f" | {cls._clean_text(edu.grade)}"
                    write_wrapped(edu_line, fontsize=10.0, fontname="helv")

            elif sec == "Projects" and resume.projects:
                write_section_header("Projects")
                for proj in resume.projects:
                    title_line = cls._clean_text(proj.title)
                    if proj.technologies:
                        title_line += (
                            f" ({', '.join(cls._clean_text(t) for t in proj.technologies)})"
                        )
                    write_wrapped(title_line, fontsize=10.5, fontname="hebo")
                    if cls._clean_text(proj.description):
                        write_wrapped(proj.description, fontsize=9.5, indent=10.0)
                    for b in proj.bullets:
                        write_wrapped(f"- {cls._clean_text(b)}", fontsize=9.5, indent=12.0)

            elif sec == "Certifications" and resume.certifications:
                write_section_header("Certifications")
                for cert in resume.certifications:
                    cert_line = f"{cls._clean_text(cert.name)} — {cls._clean_text(cert.issuer)}"
                    if cls._clean_text(cert.issue_date):
                        cert_line += f" ({cls._clean_text(cert.issue_date)})"
                    write_wrapped(cert_line, fontsize=10.0)

        pdf_bytes = bytes(doc.tobytes(garbage=4, deflate=True))
        doc.close()
        return pdf_bytes

    @classmethod
    def export_docx(cls, raw_data: dict[str, Any]) -> bytes:
        """Generates a clean single-column ATS-safe DOCX with core metadata stripped."""
        resume = cls._normalize_data(raw_data)
        section_order = cls._build_section_order(raw_data)

        doc = docx.Document()
        # Strip unneeded metadata from DOCX core properties
        props = doc.core_properties
        props.author = ""
        props.title = ""
        props.subject = ""
        props.keywords = ""
        props.comments = ""
        props.last_modified_by = ""
        props.category = ""

        for section in doc.sections:
            section.top_margin = Inches(0.65)
            section.bottom_margin = Inches(0.65)
            section.left_margin = Inches(0.75)
            section.right_margin = Inches(0.75)

        pi = resume.personal_info
        name_p = doc.add_paragraph()
        name_run = name_p.add_run(cls._clean_text(pi.full_name) or "Candidate Resume")
        name_run.bold = True
        name_run.font.size = Pt(16)

        contact_parts = [
            cls._clean_text(p)
            for p in [pi.email, pi.phone, pi.location, pi.linkedin_url, pi.github_url]
            if cls._clean_text(p)
        ]
        if contact_parts:
            c_p = doc.add_paragraph(" | ".join(contact_parts))
            c_p.paragraph_format.space_after = Pt(6)

        def add_sec_heading(title: str) -> None:
            h = doc.add_paragraph()
            h.paragraph_format.space_before = Pt(8)
            h.paragraph_format.space_after = Pt(2)
            r = h.add_run(title.upper())
            r.bold = True
            r.font.size = Pt(11)

        for sec in section_order:
            if sec == "Summary" and cls._clean_text(resume.summary):
                add_sec_heading("Summary")
                doc.add_paragraph(cls._clean_text(resume.summary))

            elif sec == "Experience" and resume.experience:
                add_sec_heading("Experience")
                for exp in resume.experience:
                    date_str = f"{cls._clean_text(exp.start_date)} - {cls._clean_text(exp.end_date or 'Present')}".strip(
                        " -"
                    )
                    p = doc.add_paragraph()
                    r_title = p.add_run(
                        f"{cls._clean_text(exp.title)} — {cls._clean_text(exp.company)}"
                    )
                    r_title.bold = True
                    if date_str:
                        p.add_run(f" ({date_str})")
                    for b in exp.bullets:
                        doc.add_paragraph(cls._clean_text(b), style="List Bullet")

            elif sec == "Skills" and resume.skills:
                add_sec_heading("Skills")
                skill_line = ", ".join(
                    cls._clean_text(s.name) for s in resume.skills if cls._clean_text(s.name)
                )
                doc.add_paragraph(skill_line)

            elif sec == "Education" and resume.education:
                add_sec_heading("Education")
                for edu in resume.education:
                    dates = f"{cls._clean_text(edu.start_date)} - {cls._clean_text(edu.end_date)}".strip(
                        " -"
                    )
                    line = f"{cls._clean_text(edu.degree)}, {cls._clean_text(edu.institution)}"
                    if dates:
                        line += f" ({dates})"
                    if cls._clean_text(edu.grade):
                        line += f" — {cls._clean_text(edu.grade)}"
                    doc.add_paragraph(line)

            elif sec == "Projects" and resume.projects:
                add_sec_heading("Projects")
                for proj in resume.projects:
                    p = doc.add_paragraph()
                    r = p.add_run(cls._clean_text(proj.title))
                    r.bold = True
                    if proj.technologies:
                        p.add_run(f" ({', '.join(cls._clean_text(t) for t in proj.technologies)})")
                    if cls._clean_text(proj.description):
                        doc.add_paragraph(cls._clean_text(proj.description))
                    for b in proj.bullets:
                        doc.add_paragraph(cls._clean_text(b), style="List Bullet")

            elif sec == "Certifications" and resume.certifications:
                add_sec_heading("Certifications")
                for cert in resume.certifications:
                    line = f"{cls._clean_text(cert.name)} — {cls._clean_text(cert.issuer)}"
                    if cls._clean_text(cert.issue_date):
                        line += f" ({cls._clean_text(cert.issue_date)})"
                    doc.add_paragraph(line)

        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    @classmethod
    def export_print_html(cls, raw_data: dict[str, Any]) -> str:
        """Generates escaped, self-contained single-column print-ready HTML."""
        resume = cls._normalize_data(raw_data)
        section_order = cls._build_section_order(raw_data)

        def esc(val: Any) -> str:
            return html.escape(cls._clean_text(val), quote=True)

        pi = resume.personal_info
        contact_items = [
            esc(p)
            for p in [pi.email, pi.phone, pi.location, pi.linkedin_url, pi.github_url]
            if cls._clean_text(p)
        ]

        sections_html: list[str] = []
        for sec in section_order:
            if sec == "Summary" and cls._clean_text(resume.summary):
                sections_html.append(
                    f"<section><h2>Summary</h2><p>{esc(resume.summary)}</p></section>"
                )
            elif sec == "Experience" and resume.experience:
                items = []
                for exp in resume.experience:
                    bullets = "".join(f"<li>{esc(b)}</li>" for b in exp.bullets)
                    dates = f"{esc(exp.start_date)} - {esc(exp.end_date or 'Present')}".strip(" -")
                    items.append(
                        f"<div><strong>{esc(exp.title)}</strong> — {esc(exp.company)} "
                        f"<span>({dates})</span><ul>{bullets}</ul></div>"
                    )
                sections_html.append(f"<section><h2>Experience</h2>{''.join(items)}</section>")
            elif sec == "Skills" and resume.skills:
                sk = ", ".join(esc(s.name) for s in resume.skills if cls._clean_text(s.name))
                sections_html.append(f"<section><h2>Skills</h2><p>{sk}</p></section>")
            elif sec == "Education" and resume.education:
                items = [
                    f"<p><strong>{esc(e.degree)}</strong>, {esc(e.institution)} "
                    f"({esc(e.start_date)} - {esc(e.end_date)})</p>"
                    for e in resume.education
                ]
                sections_html.append(f"<section><h2>Education</h2>{''.join(items)}</section>")
            elif sec == "Projects" and resume.projects:
                items = [
                    f"<div><strong>{esc(p.title)}</strong>: {esc(p.description)}</div>"
                    for p in resume.projects
                ]
                sections_html.append(f"<section><h2>Projects</h2>{''.join(items)}</section>")
            elif sec == "Certifications" and resume.certifications:
                items = [f"<p>{esc(c.name)} — {esc(c.issuer)}</p>" for c in resume.certifications]
                sections_html.append(f"<section><h2>Certifications</h2>{''.join(items)}</section>")

        return (
            "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>{esc(pi.full_name) or 'Resume'}</title>"
            "<style>body{font-family:Arial,sans-serif;max-width:780px;margin:24px auto;color:#111;line-height:1.4}"
            "h1{margin:0;font-size:22px}h2{font-size:13px;text-transform:uppercase;border-bottom:1px solid #ccc;margin-top:16px}"
            "@media print{body{margin:0}}</style></head><body>"
            f"<header><h1>{esc(pi.full_name) or 'Candidate Resume'}</h1>"
            f"<p>{' | '.join(contact_items)}</p></header>"
            f"{''.join(sections_html)}</body></html>"
        )

    @staticmethod
    def safe_download_filename(title: str, ext: str) -> str:
        """Creates a sanitized download filename preventing header injection."""
        cleaned = DocumentValidator.sanitize_filename(title or "resume")
        stem = cleaned.rsplit(".", 1)[0] if "." in cleaned else cleaned
        return f"{stem[:80]}.{ext}"
