"""Recruiter Attention Heatmap Generator (Section 5.6).

Estimates which resume sections will attract the most recruiter focus,
calculated strictly from:
- JD-specific skill density in the section
- Measurable achievements and metrics density
- Section structural positioning and prominence

CRITICAL ETHICAL CONSTRAINT:
Explicitly disclaimed as an AI-derived salience estimate.
Never uses protected-attribute signals (name, age, gender, graduation year, ethnicity).
"""

from typing import Any

from app.schemas.evaluation import AttentionHeatmap, SectionAttention
from app.schemas.job_description import CategorizedRequirements
from app.schemas.parser import ParsedResumeStructuredData
from app.services.ai.evidence_quality_analyzer import METRIC_PATTERNS


class AttentionHeatmapService:
    """Computes section-level attention salience and visual heatmap representation."""

    @classmethod
    def generate_heatmap(
        cls,
        resume: ParsedResumeStructuredData,
        jd: CategorizedRequirements,
    ) -> AttentionHeatmap:
        """
        Produces estimated attention salience per resume section.
        """
        # Collect target JD terms
        jd_terms: set[str] = set()
        for s in jd.required_skills + jd.preferred_skills + jd.tools_and_technologies:
            jd_terms.add(s.lower())

        section_scores: dict[str, dict[str, Any]] = {
            "Experience": {"raw_score": 0.0, "factors": []},
            "Projects": {"raw_score": 0.0, "factors": []},
            "Summary": {"raw_score": 0.0, "factors": []},
            "Skills": {"raw_score": 0.0, "factors": []},
            "Certifications": {"raw_score": 0.0, "factors": []},
            "Education": {"raw_score": 0.0, "factors": []},
        }

        # 1. Experience Analysis (High baseline visual priority)
        exp_text = " ".join(
            [
                exp.title + " " + exp.company + " " + " ".join(exp.bullets)
                for exp in resume.experience
            ]
        ).lower()
        if resume.experience:
            section_scores["Experience"]["raw_score"] += 35.0
            section_scores["Experience"]["factors"].append(
                f"{len(resume.experience)} relevant roles listed"
            )
            # Skill density
            matched_exp_terms = [t for t in jd_terms if t in exp_text]
            if matched_exp_terms:
                bonus = min(len(matched_exp_terms) * 4.0, 30.0)
                section_scores["Experience"]["raw_score"] += bonus
                section_scores["Experience"]["factors"].append(
                    f"{len(matched_exp_terms)} JD target skills found in work history"
                )
            # Metrics count
            metric_hits = sum(len(p.findall(exp_text)) for p in METRIC_PATTERNS)
            if metric_hits > 0:
                m_bonus = min(metric_hits * 5.0, 25.0)
                section_scores["Experience"]["raw_score"] += m_bonus
                section_scores["Experience"]["factors"].append(
                    f"{metric_hits} quantified achievements attract high focus"
                )

        # 2. Projects Analysis
        proj_text = " ".join(
            [p.title + " " + p.description + " " + " ".join(p.bullets) for p in resume.projects]
        ).lower()
        if resume.projects:
            section_scores["Projects"]["raw_score"] += 25.0
            section_scores["Projects"]["factors"].append(
                f"{len(resume.projects)} portfolio projects"
            )
            matched_proj_terms = [t for t in jd_terms if t in proj_text]
            if matched_proj_terms:
                bonus = min(len(matched_proj_terms) * 5.0, 35.0)
                section_scores["Projects"]["raw_score"] += bonus
                section_scores["Projects"]["factors"].append(
                    f"{len(matched_proj_terms)} JD technologies verified in projects"
                )
            metric_hits_p = sum(len(p.findall(proj_text)) for p in METRIC_PATTERNS)
            if metric_hits_p > 0:
                section_scores["Projects"]["raw_score"] += min(metric_hits_p * 4.0, 20.0)
                section_scores["Projects"]["factors"].append("Quantified project outcomes")

        # 3. Summary Analysis
        if resume.summary:
            section_scores["Summary"]["raw_score"] += 20.0
            matched_sum = [t for t in jd_terms if t in resume.summary.lower()]
            if matched_sum:
                section_scores["Summary"]["raw_score"] += min(len(matched_sum) * 6.0, 30.0)
                section_scores["Summary"]["factors"].append(
                    "Executive summary highlights JD role alignment"
                )
            else:
                section_scores["Summary"]["factors"].append("General profile summary")

        # 4. Skills Section
        if resume.skills:
            section_scores["Skills"]["raw_score"] += 20.0
            skill_names = [s.name.lower() for s in resume.skills]
            matched_skills = [t for t in jd_terms if t in skill_names]
            if matched_skills:
                section_scores["Skills"]["raw_score"] += min(len(matched_skills) * 5.0, 40.0)
                section_scores["Skills"]["factors"].append(
                    f"{len(matched_skills)} direct keyword hits in skills table"
                )

        # 5. Certifications Section
        if resume.certifications:
            section_scores["Certifications"]["raw_score"] += 15.0
            section_scores["Certifications"]["factors"].append(
                f"{len(resume.certifications)} verified credentials"
            )
            cert_text = " ".join([c.name for c in resume.certifications]).lower()
            if any(t in cert_text for t in jd_terms):
                section_scores["Certifications"]["raw_score"] += 20.0
                section_scores["Certifications"]["factors"].append(
                    "Certification matches target role domain"
                )

        # 6. Education Section
        if resume.education:
            section_scores["Education"]["raw_score"] += 15.0
            section_scores["Education"]["factors"].append("Verified academic degree")

        # Normalize raw scores to 0-100 relative salience
        max_score = max([v["raw_score"] for v in section_scores.values()] + [1.0])
        sections_out: list[SectionAttention] = []

        # Sort order: highest salience first
        sorted_sections = sorted(
            section_scores.items(),
            key=lambda item: item[1]["raw_score"],
            reverse=True,
        )

        for sec_name, data in sorted_sections:
            if data["raw_score"] > 0:
                normalized_pct = min(round((data["raw_score"] / max_score) * 100.0, 1), 100.0)
            else:
                normalized_pct = 10.0  # minimal baseline

            # Convert to visual 10-block bar
            blocks_count = max(int(round(normalized_pct / 10.0)), 1)
            visual_bar = "█" * blocks_count

            sections_out.append(
                SectionAttention(
                    section=sec_name,
                    salience_pct=normalized_pct,
                    visual_bar=visual_bar,
                    factors=data["factors"] or ["Standard structural section"],
                )
            )

        top_focal = [
            f"{s.section} ({s.salience_pct}% attention salience): {', '.join(s.factors[:2])}"
            for s in sections_out[:3]
        ]

        return AttentionHeatmap(
            sections=sections_out,
            top_focal_points=top_focal,
        )
