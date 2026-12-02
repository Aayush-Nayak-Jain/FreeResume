"""Scoring Engine for Multi-Dimensional Resume-JD Alignment (Section 5.3 & 5.7).

Calculates configurable weighted match scores:
- 40% Skills (exact + synonym alignment)
- 20% Experience (seniority, years of work, relevance)
- 15% Projects (technologies applied, complexity)
- 10% Education (degree level & field alignment)
- 10% Semantic Similarity (embedding / n-gram TF-IDF cosine similarity)
- 5% Certifications (credential alignment)

Along with Evidence Quality, Achievement Strength, Completeness, and ATS Compatibility.
"""

from app.schemas.evaluation import ScoreBreakdown, SkillGapAnalysis
from app.schemas.job_description import CategorizedRequirements, WeightsConfig
from app.schemas.parser import ParsedResumeStructuredData
from app.services.ai.evidence_quality_analyzer import METRIC_PATTERNS
from app.services.ai.semantic_matcher import SemanticMatcher


class ScoringEngine:
    """Computes weighted multi-dimensional evaluation scores."""

    @classmethod
    def calculate_scores(
        cls,
        resume: ParsedResumeStructuredData,
        jd: CategorizedRequirements,
        skill_gap: SkillGapAnalysis,
        evidence_quality_score: float,
        weights: WeightsConfig | None = None,
    ) -> ScoreBreakdown:
        """
        Calculates all sub-scores and composite weighted score.
        """
        active_weights = weights or WeightsConfig()

        # 1. Skills Score (0 - 100)
        # Based on required coverage (65% weight) and overall skill coverage (35% weight)
        skills_score = round(
            (0.65 * skill_gap.summary.required_coverage_pct)
            + (0.35 * skill_gap.summary.overall_coverage_pct),
            1,
        )

        # 2. Experience Score (0 - 100)
        experience_score = cls._score_experience(resume, jd)

        # 3. Projects Score (0 - 100)
        projects_score = cls._score_projects(resume, jd)

        # 4. Education Score (0 - 100)
        education_score = cls._score_education(resume, jd)

        # 5. Semantic Similarity Score (0 - 100)
        semantic_sim_score = cls._score_semantic_similarity(resume, jd)

        # 6. Certifications Score (0 - 100)
        certifications_score = cls._score_certifications(resume, jd)

        # Weighted Job Match Score
        weighted_sum = (
            (skills_score * active_weights.skills)
            + (experience_score * active_weights.experience)
            + (projects_score * active_weights.projects)
            + (education_score * active_weights.education)
            + (semantic_sim_score * active_weights.semantic_similarity)
            + (certifications_score * active_weights.certifications)
        )
        job_match_score = min(max(round(weighted_sum, 1), 0.0), 100.0)

        # Achievement Strength (Metrics density across bullets)
        all_bullets = []
        for exp in resume.experience:
            all_bullets.extend(exp.bullets)
        for proj in resume.projects:
            all_bullets.extend(proj.bullets)

        metric_count = sum(1 for b in all_bullets if any(pat.search(b) for pat in METRIC_PATTERNS))
        total_bullets = max(len(all_bullets), 1)
        metric_ratio = metric_count / total_bullets
        achievement_strength = min(
            round((metric_ratio * 160.0) + (10.0 if metric_count > 0 else 0.0), 1), 100.0
        )
        if metric_count >= 3:
            achievement_strength = max(achievement_strength, 75.0)

        # Section Completeness Score (0 - 100)
        completeness_parts = [
            bool(resume.personal_info.full_name and resume.personal_info.email),
            bool(resume.summary),
            bool(resume.experience),
            bool(resume.education),
            bool(resume.skills),
            bool(resume.projects),
        ]
        completeness_score = round((sum(completeness_parts) / len(completeness_parts)) * 100.0, 1)

        # ATS Compatibility Score (0 - 100)
        # Factors: clean contact info, standardized sections, good length, strong keywords
        ats_factors = 100.0
        if not resume.personal_info.email:
            ats_factors -= 20.0
        if not resume.experience and not resume.projects:
            ats_factors -= 30.0
        if len(resume.skills) < 3:
            ats_factors -= 15.0
        ats_score = max(ats_factors, 20.0)

        return ScoreBreakdown(
            job_match_score=job_match_score,
            skills_score=skills_score,
            experience_score=experience_score,
            projects_score=projects_score,
            education_score=education_score,
            semantic_similarity_score=semantic_sim_score,
            certifications_score=certifications_score,
            evidence_quality_score=evidence_quality_score,
            achievement_strength_score=achievement_strength,
            completeness_score=completeness_score,
            ats_compatibility_score=ats_score,
            weights_applied={
                "skills": active_weights.skills,
                "experience": active_weights.experience,
                "projects": active_weights.projects,
                "education": active_weights.education,
                "semantic_similarity": active_weights.semantic_similarity,
                "certifications": active_weights.certifications,
            },
        )

    @classmethod
    def _score_experience(
        cls, resume: ParsedResumeStructuredData, jd: CategorizedRequirements
    ) -> float:
        """Evaluates experience relevance and seniority alignment."""
        if not resume.experience:
            return 25.0 if resume.projects else 10.0

        score = 50.0  # Base for having verified experience

        # Estimated candidate years of experience based on entry count and date mentions
        cand_exp_count = len(resume.experience)
        if cand_exp_count >= 1:
            score += 15.0
        if cand_exp_count >= 3:
            score += 10.0

        # Check keyword presence in titles and companies
        req_skills_lower = {s.lower() for s in jd.required_skills}
        title_matches = 0
        for exp in resume.experience:
            exp_text = f"{exp.title} {' '.join(exp.bullets)}".lower()
            if any(skill in exp_text for skill in req_skills_lower):
                title_matches += 1

        if title_matches > 0:
            score += min(title_matches * 10.0, 25.0)

        # Check seniority alignment
        req_min_years = jd.experience_requirements.min_years or 0.0
        if req_min_years <= 1.0:
            score = max(score, 75.0)
        elif req_min_years <= 3.0 and cand_exp_count >= 1:
            score = max(score, 70.0)

        return min(max(round(score, 1), 0.0), 100.0)

    @classmethod
    def _score_projects(
        cls, resume: ParsedResumeStructuredData, jd: CategorizedRequirements
    ) -> float:
        """Evaluates project portfolio relevance."""
        if not resume.projects:
            return 40.0 if resume.experience else 15.0

        score = 40.0 + min(len(resume.projects) * 15.0, 30.0)

        # Check tech overlap in projects
        jd_techs = {s.lower() for s in jd.required_skills + jd.tools_and_technologies}
        overlap_count = 0
        for proj in resume.projects:
            proj_text = f"{proj.title} {proj.description} {' '.join(proj.technologies)} {' '.join(proj.bullets)}".lower()
            if any(t in proj_text for t in jd_techs):
                overlap_count += 1

        score += min(overlap_count * 15.0, 30.0)
        return min(max(round(score, 1), 0.0), 100.0)

    @classmethod
    def _score_education(
        cls, resume: ParsedResumeStructuredData, jd: CategorizedRequirements
    ) -> float:
        """Evaluates education requirements."""
        if not resume.education:
            return 40.0

        req_degree = (jd.education_requirements.degree_level or "").lower()
        if not req_degree or "not specified" in req_degree:
            return 85.0  # No hard education requirement

        # Hierarchy: high school < diploma < bachelor < master < phd
        degree_levels: dict[str, int] = {
            "high school": 1,
            "diploma": 1,
            "bachelor": 2,
            "master": 3,
            "phd": 4,
            "doctorate": 4,
        }

        req_val = 2  # default bachelor
        for k, v in degree_levels.items():
            if k in req_degree:
                req_val = v
                break

        cand_max_val = 1
        for edu in resume.education:
            deg = (edu.degree or "").lower()
            for k, v in degree_levels.items():
                if k in deg:
                    cand_max_val = max(cand_max_val, v)

        if cand_max_val >= req_val:
            return 95.0
        elif cand_max_val == req_val - 1:
            return 75.0
        else:
            return 60.0

    @classmethod
    def _score_semantic_similarity(
        cls, resume: ParsedResumeStructuredData, jd: CategorizedRequirements
    ) -> float:
        """Calculates embedding/n-gram cosine similarity between full candidate text and JD."""
        # Build comprehensive candidate representation
        cand_corpus = [
            resume.summary,
            " ".join([s.name for s in resume.skills]),
            " ".join([f"{e.title} {e.company} {' '.join(e.bullets)}" for e in resume.experience]),
            " ".join([f"{p.title} {p.description} {' '.join(p.bullets)}" for p in resume.projects]),
        ]
        cand_text = " ".join([c for c in cand_corpus if c])

        jd_corpus = [
            jd.job_title,
            jd.summary,
            " ".join(jd.required_skills),
            " ".join(jd.preferred_skills),
            " ".join(jd.responsibilities),
            " ".join(jd.tools_and_technologies),
        ]
        jd_text = " ".join([j for j in jd_corpus if j])

        sim = SemanticMatcher.compute_cosine_similarity(cand_text, jd_text)
        # Scale typical cosine range (0.15 - 0.75) to (30 - 95)
        scaled_score = min(max(round((sim * 110.0) + 15.0, 1), 10.0), 98.0)
        return scaled_score

    @classmethod
    def _score_certifications(
        cls, resume: ParsedResumeStructuredData, jd: CategorizedRequirements
    ) -> float:
        """Evaluates certification relevance."""
        if not resume.certifications:
            return 50.0  # Neutral baseline

        score = 60.0 + min(len(resume.certifications) * 15.0, 40.0)
        return min(round(score, 1), 100.0)
