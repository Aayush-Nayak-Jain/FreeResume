"""Semantic Matching and ATS Term Similarity Engine (Section 5.3).

Provides:
- Exact keyword and normalized token matching
- Domain and technology synonym expansion (e.g., k8s <-> Kubernetes, FastAPI <-> REST API)
- High-efficiency n-gram TF-IDF cosine similarity computation
- Fast candidate-to-requirement relevance scoring
"""

import math
import re
from collections import defaultdict

# Technology and domain synonym / alias clusters
SYNONYM_CLUSTERS: dict[str, set[str]] = {
    "python": {"python", "python3", "py", "fastapi", "django", "flask"},
    "javascript": {"javascript", "js", "ecmascript", "es6", "node", "nodejs", "react", "vue"},
    "typescript": {"typescript", "ts"},
    "java": {"java", "jvm", "spring", "spring boot", "springboot", "hibernate"},
    "c++": {"c++", "cpp"},
    "c#": {"c#", "csharp", ".net", "dotnet"},
    "golang": {"golang", "go"},
    "sql": {"sql", "mysql", "postgresql", "postgres", "sqlite", "relational database", "rdbms"},
    "postgresql": {"postgresql", "postgres", "psql", "sql", "relational database"},
    "mongodb": {"mongodb", "mongo", "nosql", "document database"},
    "redis": {"redis", "in-memory cache", "caching", "cache"},
    "react": {"react", "react.js", "reactjs", "frontend", "next.js", "nextjs"},
    "vue": {"vue", "vue.js", "vuejs", "frontend"},
    "angular": {"angular", "angularjs", "frontend"},
    "docker": {"docker", "containerization", "containers"},
    "kubernetes": {"kubernetes", "k8s", "container orchestration"},
    "aws": {"aws", "amazon web services", "cloud", "ec2", "s3", "lambda"},
    "azure": {"azure", "microsoft azure", "cloud"},
    "gcp": {"gcp", "google cloud platform", "google cloud", "cloud"},
    "ci/cd": {"ci/cd", "continuous integration", "github actions", "gitlab ci", "jenkins"},
    "git": {"git", "github", "gitlab", "version control"},
    "rest api": {
        "rest api",
        "rest",
        "restful",
        "api development",
        "fastapi",
        "backend services",
        "endpoints",
    },
    "fastapi": {"fastapi", "python", "rest api", "backend services", "asgi"},
    "microservices": {
        "microservices",
        "distributed systems",
        "service-oriented architecture",
        "soa",
    },
    "machine learning": {
        "machine learning",
        "ml",
        "ai",
        "artificial intelligence",
        "deep learning",
        "nlp",
    },
    "nlp": {"nlp", "natural language processing", "llm", "large language models", "transformers"},
    "agile": {"agile", "scrum", "kanban", "sprints"},
    "communication": {
        "communication",
        "written communication",
        "verbal communication",
        "presentation",
    },
    "leadership": {"leadership", "mentorship", "team lead", "technical lead", "mentoring"},
}


class SemanticMatcher:
    """Calculates lexical and semantic relevance between resume entities and job requirements."""

    @staticmethod
    def normalize_token(text: str) -> str:
        """Normalizes text for robust lexical comparison."""
        cleaned = re.sub(r"[^\w\s\+\#\.\/]", " ", text.lower())
        return re.sub(r"\s+", " ", cleaned).strip()

    @staticmethod
    def get_synonyms(skill: str) -> set[str]:
        """Returns known synonyms or conceptual aliases for a given skill."""
        normalized = SemanticMatcher.normalize_token(skill)
        synonyms: set[str] = {normalized}

        for key, cluster in SYNONYM_CLUSTERS.items():
            if normalized == key or normalized in cluster:
                synonyms.update(cluster)

        return synonyms

    @staticmethod
    def _text_to_vector(text: str) -> dict[str, float]:
        """Transforms text into a sub-word and token n-gram frequency vector."""
        cleaned = SemanticMatcher.normalize_token(text)
        tokens = cleaned.split()

        # Word tokens + 3-character n-grams for typo & morphology tolerance
        vector: dict[str, float] = defaultdict(float)
        for token in tokens:
            vector[token] += 1.0
            if len(token) >= 3:
                for i in range(len(token) - 2):
                    vector[token[i : i + 3]] += 0.5
        return vector

    @classmethod
    def compute_cosine_similarity(cls, text1: str, text2: str) -> float:
        """Calculates cosine similarity between two text snippets (0.0 to 1.0)."""
        if not text1 or not text2:
            return 0.0

        v1 = cls._text_to_vector(text1)
        v2 = cls._text_to_vector(text2)

        intersection = set(v1.keys()) & set(v2.keys())
        numerator = sum(v1[k] * v2[k] for k in intersection)

        sum1 = sum(val**2 for val in v1.values())
        sum2 = sum(val**2 for val in v2.values())
        denominator = math.sqrt(sum1) * math.sqrt(sum2)

        if not denominator:
            return 0.0

        score = numerator / denominator
        return min(max(round(score, 4), 0.0), 1.0)

    @classmethod
    def evaluate_skill_match(
        cls,
        target_skill: str,
        resume_skills: list[str],
        resume_texts: list[str],
    ) -> tuple[str, str, float, str | None]:
        """
        Determines whether a JD skill is Strong Match, Partial Match, or Missing.

        Returns:
            match_status: "strong_match" | "partial_match" | "missing"
            match_type: "exact" | "semantic" | "none"
            confidence: float (0.0 - 1.0)
            candidate_evidence: excerpt from resume where matched, or None
        """
        target_norm = cls.normalize_token(target_skill)
        target_synonyms = cls.get_synonyms(target_skill)

        # 1. Exact match in explicit candidate skills list
        for cand_skill in resume_skills:
            cand_norm = cls.normalize_token(cand_skill)
            if cand_norm == target_norm:
                # Find contextual evidence in resume sentences
                evidence = cls._find_supporting_sentence(target_norm, resume_texts)
                if evidence:
                    return "strong_match", "exact", 1.0, evidence
                return "partial_match", "exact", 0.85, f"Listed in skills as '{cand_skill}'"

        # 2. Synonym / alias match in explicit candidate skills
        for cand_skill in resume_skills:
            cand_norm = cls.normalize_token(cand_skill)
            if cand_norm in target_synonyms:
                evidence = cls._find_supporting_sentence(cand_norm, resume_texts)
                if evidence:
                    return "strong_match", "semantic", 0.90, evidence
                return (
                    "partial_match",
                    "semantic",
                    0.80,
                    f"Related skill '{cand_skill}' listed in candidate profile",
                )

        # 3. Search in resume experience/project/summary text bodies
        for text in resume_texts:
            text_norm = cls.normalize_token(text)
            # Direct word boundary match
            if re.search(r"\b" + re.escape(target_norm) + r"\b", text_norm):
                sentence = cls._find_supporting_sentence(target_norm, [text])
                return "strong_match", "exact", 0.95, sentence or text[:200]

            # Synonym match in text body
            for syn in target_synonyms:
                if len(syn) > 2 and re.search(r"\b" + re.escape(syn) + r"\b", text_norm):
                    sentence = cls._find_supporting_sentence(syn, [text])
                    return (
                        "strong_match",
                        "semantic",
                        0.88,
                        sentence or f"Evidence found referencing '{syn}' in experience",
                    )

        # 4. Semantic similarity fallback against text snippets
        best_sim = 0.0
        best_snippet: str | None = None
        for text in resume_texts:
            sim = cls.compute_cosine_similarity(target_skill, text)
            if sim > best_sim:
                best_sim = sim
                best_snippet = text

        if best_sim >= 0.65 and best_snippet:
            return (
                "partial_match",
                "semantic",
                round(best_sim, 2),
                f"Semantically related: {best_snippet[:150]}...",
            )

        return "missing", "none", 0.0, None

    @classmethod
    def _find_supporting_sentence(cls, keyword: str, text_list: list[str]) -> str | None:
        """Finds the most descriptive sentence containing the keyword."""
        pattern = re.compile(r"\b" + re.escape(keyword) + r"\b", re.IGNORECASE)
        for block in text_list:
            # Split into sentence-like clauses
            clauses = re.split(r"[.\n•\r;]", block)
            for clause in clauses:
                clean_clause = clause.strip()
                if len(clean_clause) > 10 and pattern.search(clean_clause):
                    return clean_clause
        return None
