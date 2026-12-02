"""Evidence Quality Analysis Service (Section 5.5).

Evaluates whether resume statements provide credible proof of skill application:
- Weak: Bare keyword or unsupported claim (e.g., "Python")
- Better: Action + technology context (e.g., "Developed REST APIs using Python and FastAPI")
- Strong: Action + technology + quantifiable impact/metrics (e.g., "Developed and deployed REST APIs using Python and FastAPI, reducing response time by 30%")

Strictly adheres to AI Integrity Rules (Section 7): never hallucinates metrics or experiences.
"""

import re
from typing import Literal

from app.schemas.evaluation import EvidenceItem, EvidenceQualityAnalysis
from app.schemas.parser import ParsedResumeStructuredData

# Action verbs commonly associated with strong engineering and technical contributions
STRONG_ACTION_VERBS: set[str] = {
    "architected",
    "architecting",
    "built",
    "building",
    "designed",
    "designing",
    "developed",
    "developing",
    "deployed",
    "deploying",
    "implemented",
    "implementing",
    "engineered",
    "engineering",
    "optimized",
    "optimizing",
    "orchestrated",
    "orchestrating",
    "automated",
    "automating",
    "refactored",
    "refactoring",
    "migrated",
    "migrating",
    "reduced",
    "reducing",
    "increased",
    "increasing",
    "accelerated",
    "accelerating",
    "scaled",
    "scaling",
    "decreased",
    "decreasing",
    "launched",
    "launching",
    "spearheaded",
    "spearheading",
    "integrated",
    "integrating",
    "constructed",
    "configured",
    "configuring",
    "mentored",
    "mentoring",
    "led",
    "leading",
    "improved",
    "improving",
}

# Regex to detect measurable metrics, performance indicators, and outcomes
METRIC_PATTERNS = [
    re.compile(r"\b\d+(?:\.\d+)?%"),  # e.g., 30%, 4.5%
    re.compile(r"\b\$\s*\d+(?:[,\.]\d+)?(?:\s*[kKmMbB])?\b"),  # e.g., $50k, $1.2M
    re.compile(
        r"\b\d+\s*[kKmMbB]?\+?\s*(?:users|daily active users|dau|requests|rps|tps|transactions|customers|clients)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b\d+\s*(?:ms|milliseconds|seconds|minutes|hours)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:reduced|improved|increased|cut|boosted|saved|accelerated)\s+(?:.*?)\s+by\s+\d+",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:top\s*\d+|rank\s*\d+|first\s*place)\b", re.IGNORECASE),
    re.compile(r"\b\d+\s*(?:engineers|developers|members|teams|projects)\b", re.IGNORECASE),
]


class EvidenceQualityAnalyzer:
    """Analyzes evidence strength across resume bullets, projects, and skills."""

    @classmethod
    def analyze_statement(
        cls, statement: str, subject_name: str | None = None
    ) -> tuple[Literal["weak", "better", "strong"], bool, bool, str]:
        """
        Classifies a single statement or bullet point into weak, better, or strong.
        """
        text = statement.strip()
        words = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))

        # Check for action verb
        has_verb = any(v in words for v in STRONG_ACTION_VERBS)

        # Check for metrics
        has_metrics = any(pat.search(text) for pat in METRIC_PATTERNS)

        # Word count & descriptive depth
        word_count = len(text.split())

        target = subject_name or "this skill"

        if has_metrics and has_verb:
            quality: Literal["weak", "better", "strong"] = "strong"
            suggestion = "High-quality statement. Quantifiable metrics and active verbs clearly demonstrate verified application."
        elif has_verb or (
            word_count >= 8
            and any(tech in text.lower() for tech in ["using", "with", "via", "through"])
        ):
            quality = "better"
            suggestion = (
                f"Good contextual description for {target}. To elevate to 'Strong', add a measurable impact, "
                f"scale metric (e.g. latency reduction, user volume, or test coverage), if you achieved one."
            )
        else:
            quality = "weak"
            suggestion = (
                f"Low-evidence claim for {target}. Bare listing detected. Add a concrete bullet point explaining "
                f"how you applied {target} in a project or work experience."
            )

        return quality, has_verb, has_metrics, suggestion

    @classmethod
    def evaluate_resume(cls, resume: ParsedResumeStructuredData) -> EvidenceQualityAnalysis:
        """
        Evaluates full resume evidence quality across skills, experience, and projects.
        """
        items: list[EvidenceItem] = []
        strong_count = 0
        better_count = 0
        weak_count = 0

        # 1. Analyze skills in skills list (check if supported by experience)
        all_experience_bullets: list[str] = []
        for exp in resume.experience:
            all_experience_bullets.extend(exp.bullets)

        all_project_bullets: list[str] = []
        for proj in resume.projects:
            if proj.description:
                all_project_bullets.append(proj.description)
            all_project_bullets.extend(proj.bullets)

        for skill in resume.skills[:15]:  # Focus on key listed skills
            s_name = skill.name
            s_lower = s_name.lower()

            # Find best supporting bullet
            matching_bullet: str | None = None
            for b in all_experience_bullets + all_project_bullets:
                if re.search(r"\b" + re.escape(s_lower) + r"\b", b.lower()):
                    matching_bullet = b
                    break

            if matching_bullet:
                quality, has_v, has_m, sugg = cls.analyze_statement(
                    matching_bullet, subject_name=s_name
                )
                context_str = matching_bullet
            else:
                quality = "weak"
                has_v = False
                has_m = False
                context_str = "Listed only in Skills section without supporting bullet point"
                sugg = (
                    f"'{s_name}' is listed as a skill but never referenced in your project or experience bullets. "
                    f"Add a bullet describing how you used {s_name}."
                )

            if quality == "strong":
                strong_count += 1
            elif quality == "better":
                better_count += 1
            else:
                weak_count += 1

            items.append(
                EvidenceItem(
                    skill_or_claim=s_name,
                    quality_level=quality,
                    context_found=context_str,
                    has_action_verb=has_v,
                    has_metrics=has_m,
                    suggestion=sugg,
                )
            )

        # 2. Also analyze standalone experience bullets to highlight great achievements or weak bullets
        for exp in resume.experience:
            for b in exp.bullets:
                if len(b.strip()) > 5:
                    q, v, m, sugg = cls.analyze_statement(b, subject_name=f"{exp.company} bullet")
                    if m and v and not any(it.context_found == b for it in items):
                        strong_count += 1
                        items.append(
                            EvidenceItem(
                                skill_or_claim=f"{exp.title} ({exp.company})",
                                quality_level="strong",
                                context_found=b,
                                has_action_verb=v,
                                has_metrics=m,
                                suggestion=sugg,
                            )
                        )

        total = len(items)
        if total == 0:
            score = 50.0
        else:
            # Strong = 100%, Better = 70%, Weak = 20%
            score = round(
                ((strong_count * 100.0 + better_count * 70.0 + weak_count * 20.0) / total), 1
            )

        return EvidenceQualityAnalysis(
            overall_score=score,
            strong_count=strong_count,
            better_count=better_count,
            weak_count=weak_count,
            items=items,
        )
