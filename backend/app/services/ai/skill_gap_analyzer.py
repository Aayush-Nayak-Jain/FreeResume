"""Skill Gap Analysis Service (Section 5.4).

Evaluates JD required and preferred skills against candidate qualifications,
identifying strong matches, partial matches, and critical skill deficits.
"""

from app.schemas.evaluation import SkillGapAnalysis, SkillGapSummary, SkillMatchItem
from app.schemas.job_description import CategorizedRequirements
from app.schemas.parser import ParsedResumeStructuredData
from app.services.ai.semantic_matcher import SemanticMatcher


class SkillGapAnalyzer:
    """Analyzes and classifies skill gaps between candidate profile and job requirements."""

    @classmethod
    def analyze_gaps(
        cls,
        resume: ParsedResumeStructuredData,
        jd: CategorizedRequirements,
    ) -> SkillGapAnalysis:
        """
        Executes granular skill-by-skill evaluation.
        """
        # Collect all candidate skill names
        cand_skills = [s.name for s in resume.skills if s.name]

        # Collect all textual content blocks for contextual search
        resume_texts: list[str] = []
        if resume.summary:
            resume_texts.append(resume.summary)

        for exp in resume.experience:
            if exp.title:
                resume_texts.append(f"{exp.title} at {exp.company}")
            resume_texts.extend(exp.bullets)
            if exp.technologies:
                resume_texts.append(", ".join(exp.technologies))

        for proj in resume.projects:
            if proj.title:
                resume_texts.append(proj.title)
            if proj.description:
                resume_texts.append(proj.description)
            resume_texts.extend(proj.bullets)
            if proj.technologies:
                resume_texts.append(", ".join(proj.technologies))

        for cert in resume.certifications:
            if cert.name:
                resume_texts.append(f"{cert.name} ({cert.issuer})")

        # Compile list of JD skills to evaluate
        jd_skills_to_check: list[dict[str, str]] = []
        seen_skills: set[str] = set()

        # Detailed skills if available
        if jd.skills_detailed:
            for skill_req in jd.skills_detailed:
                norm = SemanticMatcher.normalize_token(skill_req.name)
                if norm and norm not in seen_skills:
                    seen_skills.add(norm)
                    jd_skills_to_check.append(
                        {
                            "name": skill_req.name,
                            "category": skill_req.category,
                            "importance": skill_req.importance,
                        }
                    )

        # Fallback to required and preferred string lists if detailed list is sparse
        for req_skill in jd.required_skills:
            norm = SemanticMatcher.normalize_token(req_skill)
            if norm and norm not in seen_skills:
                seen_skills.add(norm)
                jd_skills_to_check.append(
                    {"name": req_skill, "category": "technical", "importance": "required"}
                )

        for pref_skill in jd.preferred_skills:
            norm = SemanticMatcher.normalize_token(pref_skill)
            if norm and norm not in seen_skills:
                seen_skills.add(norm)
                jd_skills_to_check.append(
                    {"name": pref_skill, "category": "technical", "importance": "preferred"}
                )

        # Add tools/technologies if not seen
        for tool in jd.tools_and_technologies:
            norm = SemanticMatcher.normalize_token(tool)
            if norm and norm not in seen_skills:
                seen_skills.add(norm)
                jd_skills_to_check.append(
                    {"name": tool, "category": "tool", "importance": "preferred"}
                )

        # Sort priority: required first, then preferred, then bonus
        priority_map = {"required": 0, "preferred": 1, "bonus": 2}
        jd_skills_to_check.sort(key=lambda x: priority_map.get(x["importance"], 3))

        match_items: list[SkillMatchItem] = []
        strong_count = 0
        partial_count = 0
        missing_count = 0
        required_total = 0
        required_matched: float = 0.0

        for item in jd_skills_to_check:
            skill_name = item["name"]
            category = item["category"]
            importance = item["importance"]  # required, preferred, bonus

            status, m_type, confidence, evidence = SemanticMatcher.evaluate_skill_match(
                target_skill=skill_name,
                resume_skills=cand_skills,
                resume_texts=resume_texts,
            )

            is_req = importance == "required"
            if is_req:
                required_total += 1

            recommendation: str | None = None
            if status == "strong_match":
                strong_count += 1
                if is_req:
                    required_matched += 1
                recommendation = (
                    f"Strong alignment for '{skill_name}'. Maintain prominent placement."
                )
            elif status == "partial_match":
                partial_count += 1
                if is_req:
                    required_matched += 0.5
                recommendation = (
                    f"Mentioned in resume, but lacks quantified evidence or clear context. "
                    f"Consider adding a specific project or responsibility demonstrating how you applied '{skill_name}'."
                )
            else:
                missing_count += 1
                if is_req:
                    recommendation = (
                        f"Target role marks '{skill_name}' as essential. If you have experience with this "
                        f"skill or related tools, add verified projects or coursework to your profile."
                    )
                else:
                    recommendation = f"Bonus/preferred skill '{skill_name}' not detected. Add if you have hands-on familiarity."

            match_items.append(
                SkillMatchItem(
                    name=skill_name,
                    category=category,
                    importance=importance,  # type: ignore[arg-type]
                    match_status=status,  # type: ignore[arg-type]
                    match_type=m_type,  # type: ignore[arg-type]
                    confidence=confidence,
                    candidate_evidence=evidence,
                    recommendation=recommendation,
                )
            )

        total_skills = len(jd_skills_to_check)
        overall_cov = round(((strong_count + 0.5 * partial_count) / max(total_skills, 1)) * 100, 1)
        req_cov = (
            round((required_matched / max(required_total, 1)) * 100, 1)
            if required_total > 0
            else 100.0
        )

        return SkillGapAnalysis(
            summary=SkillGapSummary(
                total_jd_skills=total_skills,
                strong_matches=strong_count,
                partial_matches=partial_count,
                missing_skills=missing_count,
                required_coverage_pct=req_cov,
                overall_coverage_pct=overall_cov,
            ),
            skills=match_items,
        )
