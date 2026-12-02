"""AI Integrity & Fact-Grounding Validator (Section 7 / Module 7).

Programmatically enforces non-negotiable AI Integrity Rules:
1. Never invent metrics, percentages, dollar figures, user counts, or timeframes.
2. Never invent technologies, frameworks, tools, certifications, employers, or degrees.
3. Every rewrite or tailoring suggestion must be traceable to candidate-provided facts.

Validation runs in code on structured LLM outputs — never relying on prompt wording alone.
"""

import re

from app.schemas.optimization import IntegrityCheckResult
from app.schemas.parser import ParsedResumeStructuredData
from app.services.ai.evidence_quality_analyzer import METRIC_PATTERNS
from app.services.ai.jd_extractor_nlp import TAXONOMY_SKILLS
from app.services.parser.entity_extractor import KNOWN_SKILLS

# Strict lexical equivalence aliases (does NOT conflate distinct tools like Python vs Django)
STRICT_TECH_ALIASES: list[set[str]] = [
    {"python", "python3"},
    {"javascript", "js", "ecmascript", "es6"},
    {"typescript", "ts"},
    {"c++", "cpp"},
    {"c#", "csharp"},
    {"go", "golang"},
    {"postgresql", "postgres", "psql"},
    {"mongodb", "mongo"},
    {"kubernetes", "k8s"},
    {"node.js", "nodejs", "node"},
    {"next.js", "nextjs"},
    {"react", "react.js", "reactjs"},
    {"vue", "vue.js", "vuejs"},
    {"angular", "angularjs"},
    {"express", "express.js", "expressjs"},
    {"spring boot", "springboot"},
    {"aws", "amazon web services"},
    {"gcp", "google cloud", "google cloud platform"},
    {"azure", "microsoft azure"},
    {"ci/cd", "cicd"},
    {"rest", "rest api", "restful", "restful api", "rest apis"},
    {"html", "html5"},
    {"css", "css3"},
    {"scikit-learn", "sklearn"},
]

# Additional numeric / quantifier regex beyond METRIC_PATTERNS to catch invented numbers
EXTRA_NUMERIC_PATTERNS = [
    re.compile(r"\b\d+(?:\.\d+)?\s*[xX]\b"),  # e.g., 3x, 10x
    re.compile(r"\b\d+(?:\.\d+)?\s*[kKmMbB]\+?\b"),  # e.g., 10k, 5M+
    re.compile(r"\b(?:by|over|under|than|to|from)\s+(\d+(?:[\.,]\d+)?)\b", re.IGNORECASE),
    re.compile(r"\b\d+\+?\s*(?:years?|yrs?|months?|weeks?|days?)\b", re.IGNORECASE),
]


class IntegrityValidator:
    """Validates optimization outputs against verified candidate facts."""

    @staticmethod
    def _build_known_tech_lookup() -> dict[str, str]:
        """Builds lowercase token -> canonical tech name lookup from existing taxonomies."""
        lookup: dict[str, str] = {}
        for key, (canonical, _) in KNOWN_SKILLS.items():
            # Skip ultra-short ambiguous 1-letter tokens unless explicitly matched
            if len(key) >= 2:
                lookup[key.lower()] = canonical
                lookup[canonical.lower()] = canonical
        for key, meta in TAXONOMY_SKILLS.items():
            canonical = str(meta.get("canonical", key))
            if len(key) >= 2 and meta.get("category") in ("technical", "tool", "methodology"):
                lookup[key.lower()] = canonical
                lookup[canonical.lower()] = canonical
        return lookup

    @classmethod
    def _expand_strict_aliases(cls, term: str) -> set[str]:
        """Returns strict lexical aliases for a technology term."""
        norm = term.lower().strip()
        aliases = {norm}
        for group in STRICT_TECH_ALIASES:
            if norm in group:
                aliases.update(group)
        return aliases

    @classmethod
    def collect_candidate_corpus(cls, resume: ParsedResumeStructuredData) -> str:
        """Builds full searchable text of everything the candidate actually provided."""
        parts: list[str] = []
        if resume.summary:
            parts.append(resume.summary)
        for s in resume.skills:
            if s.name:
                parts.append(s.name)
        for exp in resume.experience:
            parts.extend([exp.company, exp.title, exp.start_date, exp.end_date or ""])
            parts.extend(exp.bullets)
            parts.extend(exp.technologies)
        for proj in resume.projects:
            parts.extend([proj.title, proj.description])
            parts.extend(proj.bullets)
            parts.extend(proj.technologies)
        for edu in resume.education:
            parts.extend([edu.institution, edu.degree, edu.field_of_study or "", edu.grade or ""])
        for cert in resume.certifications:
            parts.extend([cert.name, cert.issuer])
        return "\n".join(p for p in parts if p)

    @classmethod
    def extract_metrics(cls, text: str) -> list[str]:
        """Extracts quantifiable metrics and numeric claims from text."""
        if not text:
            return []
        found: list[str] = []
        for pat in METRIC_PATTERNS + EXTRA_NUMERIC_PATTERNS:
            for match in pat.finditer(text):
                token = match.group(0).strip()
                if token and token not in found:
                    found.append(token)
        return found

    @classmethod
    def extract_numbers(cls, text: str) -> set[str]:
        """Extracts normalized digit sequences (e.g., '30', '4.5', '100') from text."""
        if not text:
            return set()
        return set(re.findall(r"\b\d+(?:\.\d+)?\b", text))

    @classmethod
    def extract_technologies(cls, text: str) -> set[str]:
        """Extracts canonical technologies mentioned in text."""
        if not text:
            return set()
        lookup = cls._build_known_tech_lookup()
        text_lower = text.lower()
        found: set[str] = set()
        for key, canonical in lookup.items():
            # Word-boundary-aware check handling C++, C#, Node.js, CI/CD
            pattern = r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])"
            if re.search(pattern, text_lower):
                found.add(canonical)
        return found

    @classmethod
    def collect_verified_technologies(cls, resume: ParsedResumeStructuredData) -> set[str]:
        """Collects all technologies verified across candidate skills, experience, projects, and summary."""
        corpus = cls.collect_candidate_corpus(resume)
        verified = cls.extract_technologies(corpus)
        for s in resume.skills:
            if s.name:
                verified.add(s.name)
                for alias in cls._expand_strict_aliases(s.name):
                    verified.add(alias)
        for exp in resume.experience:
            for tech in exp.technologies:
                verified.add(tech)
                for alias in cls._expand_strict_aliases(tech):
                    verified.add(alias)
        for proj in resume.projects:
            for tech in proj.technologies:
                verified.add(tech)
                for alias in cls._expand_strict_aliases(tech):
                    verified.add(alias)
        return {v.lower() for v in verified if v}

    @classmethod
    def validate_rewrite(
        cls,
        suggested_text: str | None,
        original_text: str | None,
        resume: ParsedResumeStructuredData,
        scope_corpus: str | None = None,
        traceable_source: str | None = None,
    ) -> IntegrityCheckResult:
        """
        Validates that a suggested rewrite introduces ZERO fabricated metrics or technologies.

        Args:
            suggested_text: Proposed rewritten bullet or summary.
            original_text: Original bullet or summary text.
            resume: Full verified structured candidate resume.
            scope_corpus: Allowed source text for numeric/metric grounding (defaults to original_text
                for bullet rewrites, or full resume corpus for summary tailoring).
            traceable_source: Human-readable provenance label.
        """
        if not suggested_text:
            return IntegrityCheckResult(
                is_grounded=True,
                traceable_source=traceable_source or "Candidate profile",
            )

        allowed_metric_corpus = scope_corpus if scope_corpus is not None else (original_text or "")
        allowed_numbers = cls.extract_numbers(allowed_metric_corpus)
        suggested_metrics = cls.extract_metrics(suggested_text)
        suggested_numbers = cls.extract_numbers(suggested_text)

        unverified_metrics: list[str] = []
        # Check if any metric token introduces a number not present in allowed_numbers
        for m in suggested_metrics:
            m_nums = cls.extract_numbers(m)
            if not m_nums.issubset(allowed_numbers):
                unverified_metrics.append(m)

        # Also catch bare new numbers introduced by rewrite
        new_numbers = suggested_numbers - allowed_numbers
        for n in sorted(new_numbers):
            if not any(n in um for um in unverified_metrics):
                unverified_metrics.append(n)

        # Check technologies against candidate's full verified technologies + original_text
        verified_techs = cls.collect_verified_technologies(resume)
        if original_text:
            for t in cls.extract_technologies(original_text):
                verified_techs.add(t.lower())

        suggested_techs = cls.extract_technologies(suggested_text)
        unverified_techs: list[str] = []
        for tech in sorted(suggested_techs):
            aliases = cls._expand_strict_aliases(tech)
            if not (aliases & verified_techs):
                unverified_techs.append(tech)

        is_grounded = len(unverified_metrics) == 0 and len(unverified_techs) == 0
        reasons: list[str] = []
        if unverified_metrics:
            reasons.append(f"Unverified metrics blocked: {', '.join(unverified_metrics)}")
        if unverified_techs:
            reasons.append(f"Unverified technologies blocked: {', '.join(unverified_techs)}")

        return IntegrityCheckResult(
            is_grounded=is_grounded,
            unverified_metrics=unverified_metrics,
            unverified_technologies=unverified_techs,
            traceable_source=traceable_source or "Candidate profile",
            sanitized_or_rejected=not is_grounded,
            violation_reason="; ".join(reasons) if reasons else None,
        )
