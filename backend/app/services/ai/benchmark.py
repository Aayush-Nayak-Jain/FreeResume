"""AI Benchmarking Engine for Matching, Recommendation, and Parsing Quality (Section 10.3 / Phase 11).

Evaluates the 15-pair synthetic labeled benchmark dataset (`docs/benchmarks/benchmark_dataset.json`):
- Matching quality: Precision@K, Recall@K, Pairwise Ranking Consistency, Tier Averages
- Recommendation quality: Fact-Preservation Rate, Hallucination Rate, Actionability Rate
- Parsing quality: Usable Structured Output Rate, Section Detection Accuracy, Skill Extraction Precision/Recall

Uses synthetic/sample data only — never real third-party PII.
"""

import json
from pathlib import Path
from typing import Any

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
from app.services.ai.optimizer import ResumeOptimizer
from app.services.ai.semantic_matcher import SemanticMatcher
from app.services.parser_service import ParserService


def load_benchmark_dataset(dataset_path: Path | None = None) -> dict[str, Any]:
    """Loads the labeled synthetic benchmark dataset JSON."""
    if dataset_path is None:
        dataset_path = (
            Path(__file__).resolve().parents[4] / "docs" / "benchmarks" / "benchmark_dataset.json"
        )
    with open(dataset_path, encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    return data


def _build_synthetic_pair(
    pair: dict[str, Any],
) -> tuple[str, ParsedResumeStructuredData, CategorizedRequirements]:
    """Constructs synthetic resume text, structured resume, and structured JD from a benchmark pair."""
    pair_id = pair["id"]
    tier = pair["expected_match_tier"]
    target_role = pair["target_role"]
    resume_summary = pair["resume_summary"]
    strong_skills: list[str] = list(pair.get("known_strong_skills") or [])
    jd_req_skills: list[str] = list(pair.get("jd_required_skills") or [])

    # Determine synthetic experience/skills based on expected tier
    if tier == "Strong":
        cand_skills = strong_skills[:]
        bullets = [
            f"Architected and deployed production systems using {', '.join(cand_skills[:3])}, reducing latency by 25%.",
            f"Maintained automated test suites and CI pipelines for {target_role} workloads.",
        ]
        exp_years = 4.0
    elif tier == "Medium":
        cand_skills = strong_skills[:]
        bullets = [
            f"Worked on {', '.join(cand_skills[:2]) if cand_skills else 'software modules'} for internal services.",
        ]
        exp_years = 2.0
    else:
        # Weak: unrelated domain skills from summary, none of jd_req_skills
        cand_skills = strong_skills[:] if strong_skills else ["Communication", "Documentation"]
        bullets = [
            f"Handled day-to-day operational tasks: {resume_summary}",
        ]
        exp_years = 1.0

    # Synthetic resume plain text (no real PII) for parser benchmarking
    synthetic_resume_text = (
        f"Synthetic Candidate {pair_id}\n"
        f"Email: candidate.{pair_id.lower()}@synthetic.example.com\n\n"
        f"SUMMARY\n{resume_summary}\n\n"
        f"EXPERIENCE\n"
        f"Specialist | Synthetic Corp {pair_id} | 2021 - Present\n"
        + "\n".join(f"- {b}" for b in bullets)
        + "\n\n"
        f"SKILLS\n{', '.join(cand_skills)}\n\n"
        f"EDUCATION\n"
        f"Bachelor of Science in Computer Science | Synthetic University | 2017 - 2021\n"
    )

    structured_resume = ParsedResumeStructuredData(
        personal_info=ParsedContactInfo(
            full_name=f"Synthetic Candidate {pair_id}",
            email=f"candidate.{pair_id.lower()}@synthetic.example.com",
        ),
        summary=resume_summary,
        skills=[ParsedSkill(name=s, category="technical") for s in cand_skills],
        experience=[
            ParsedWorkExperience(
                company=f"Synthetic Corp {pair_id}",
                title="Specialist" if tier != "Strong" else target_role,
                start_date="2021",
                end_date="Present",
                is_current=True,
                bullets=bullets,
                technologies=cand_skills,
            )
        ],
        education=[
            ParsedEducation(
                institution="Synthetic University",
                degree="Bachelor of Science in Computer Science",
                start_date="2017",
                end_date="2021",
            )
        ],
        projects=[
            ParsedProject(
                title=f"{pair_id} Portfolio Project",
                description=resume_summary,
                technologies=cand_skills[:3],
                bullets=[f"Built prototype using {', '.join(cand_skills[:2]) or 'core tools'}."],
            )
        ],
    )

    structured_jd = CategorizedRequirements(
        job_title=target_role,
        company="Benchmark Systems",
        summary=f"Seeking {target_role} with expertise in {', '.join(jd_req_skills)}.",
        seniority_level="Senior" if exp_years >= 4.0 else "Mid-Level",
        required_skills=jd_req_skills,
        preferred_skills=[],
        skills_detailed=[
            SkillRequirement(name=s, category="technical", importance="required")
            for s in jd_req_skills
        ],
        experience_requirements=ExperienceRequirement(
            min_years=exp_years,
            seniority_level="Senior" if exp_years >= 4.0 else "Mid-Level",
        ),
        education_requirements=EducationRequirement(
            degree_level="Bachelor's",
            is_required=True,
        ),
        tools_and_technologies=jd_req_skills,
    )

    return synthetic_resume_text, structured_resume, structured_jd


class BenchmarkRunner:
    """Computes Section 10.3 Matching, Recommendation, and Parsing metrics."""

    @classmethod
    async def run(
        cls,
        provider_label: str = "nlp_deterministic",
        force_nlp_only: bool = True,
        dataset_path: Path | None = None,
    ) -> dict[str, Any]:
        """Executes full benchmark suite and returns structured metrics."""
        dataset = load_benchmark_dataset(dataset_path)
        pairs: list[dict[str, Any]] = dataset.get("pairs", [])

        pair_results: list[dict[str, Any]] = []
        tier_scores: dict[str, list[float]] = {"Strong": [], "Medium": [], "Weak": []}

        # Parsing accumulators
        usable_parses = 0
        expected_sections = {"summary", "experience", "skills", "education"}
        section_hits = 0
        total_expected_sections = 0
        skill_tp = 0
        skill_fp = 0
        skill_fn = 0

        # Recommendation accumulators
        total_suggestions = 0
        grounded_suggestions = 0
        hallucinated_suggestions = 0
        pairs_with_actionable_recs = 0

        for pair in pairs:
            raw_text, structured_resume, structured_jd = _build_synthetic_pair(pair)

            # 1. Parsing Quality
            parsed = await ParserService.parse_text(raw_text)
            detected_lower = {sec.lower() for sec in parsed.metadata.detected_sections}
            matched_secs = len(expected_sections & detected_lower)
            section_hits += matched_secs
            total_expected_sections += len(expected_sections)

            if len(detected_lower) >= 3 and (
                parsed.structured_data.skills or parsed.structured_data.experience
            ):
                usable_parses += 1

            expected_skill_norms = {
                SemanticMatcher.normalize_token(s.name) for s in structured_resume.skills if s.name
            }
            extracted_skill_norms = {
                SemanticMatcher.normalize_token(s.name)
                for s in parsed.structured_data.skills
                if s.name
            }
            skill_tp += len(expected_skill_norms & extracted_skill_norms)
            skill_fp += len(extracted_skill_norms - expected_skill_norms)
            skill_fn += len(expected_skill_norms - extracted_skill_norms)

            # 2. Matching Quality
            eval_out = await AIEvaluator.evaluate(
                resume=structured_resume,
                jd=structured_jd,
                force_nlp_only=force_nlp_only,
            )
            score = float(eval_out["composite_score"])
            tier = pair["expected_match_tier"]
            tier_scores[tier].append(score)

            # 3. Recommendation & Integrity Quality
            opt_out = await ResumeOptimizer.optimize(
                resume=structured_resume,
                jd=structured_jd,
                skill_gap=eval_out["skill_gap_analysis"],
                evidence_quality=eval_out["evidence_quality_analysis"],
                heatmap=eval_out["attention_heatmap"],
                force_nlp_only=force_nlp_only,
            )
            integrity = opt_out["integrity_report"]
            suggs = opt_out["suggestions"]
            total_suggestions += len(suggs)
            grounded_suggestions += integrity.verified_count
            hallucinated_suggestions += len(suggs) - integrity.verified_count
            if len(suggs) >= 1 or len(eval_out.get("recommendations", [])) >= 1:
                pairs_with_actionable_recs += 1

            pair_results.append(
                {
                    "id": pair["id"],
                    "target_role": pair["target_role"],
                    "expected_tier": tier,
                    "composite_score": score,
                    "required_coverage_pct": float(
                        eval_out["skill_gap_analysis"].summary.required_coverage_pct
                    ),
                    "suggestions_count": len(suggs),
                    "hallucinations_blocked": integrity.hallucinations_blocked,
                    "all_grounded": integrity.all_suggestions_grounded,
                    "provider_used": eval_out["llm_provider"],
                }
            )

        # Compute Precision@K and Recall@K (Strong = relevant class)
        ranked = sorted(pair_results, key=lambda r: r["composite_score"], reverse=True)
        total_strong = sum(1 for r in pair_results if r["expected_tier"] == "Strong")
        k_val = min(total_strong, len(ranked)) if total_strong > 0 else 5
        top_k = ranked[:k_val]
        relevant_in_top_k = sum(1 for r in top_k if r["expected_tier"] == "Strong")
        precision_at_k = round(relevant_in_top_k / max(k_val, 1), 4)
        recall_at_k = round(relevant_in_top_k / max(total_strong, 1), 4)

        # Pairwise Ranking Consistency: Strong > Medium > Weak
        tier_rank = {"Strong": 3, "Medium": 2, "Weak": 1}
        concordant = 0
        comparable = 0
        for i in range(len(pair_results)):
            for j in range(i + 1, len(pair_results)):
                t_i = tier_rank[pair_results[i]["expected_tier"]]
                t_j = tier_rank[pair_results[j]["expected_tier"]]
                if t_i == t_j:
                    continue
                comparable += 1
                s_i = pair_results[i]["composite_score"]
                s_j = pair_results[j]["composite_score"]
                if (t_i > t_j and s_i > s_j) or (t_j > t_i and s_j > s_i):
                    concordant += 1

        ranking_consistency = round(concordant / max(comparable, 1), 4)

        # Parsing metrics
        total_pairs = max(len(pairs), 1)
        usable_output_rate = round(usable_parses / total_pairs, 4)
        section_detection_accuracy = round(section_hits / max(total_expected_sections, 1), 4)
        skill_precision = round(skill_tp / max(skill_tp + skill_fp, 1), 4)
        skill_recall = round(skill_tp / max(skill_tp + skill_fn, 1), 4)

        # Recommendation metrics
        fact_preservation_rate = round(grounded_suggestions / max(total_suggestions, 1), 4)
        hallucination_rate = round(hallucinated_suggestions / max(total_suggestions, 1), 4)
        actionability_rate = round(pairs_with_actionable_recs / total_pairs, 4)

        return {
            "provider": provider_label,
            "total_pairs": len(pairs),
            "matching_quality": {
                "k": k_val,
                "precision_at_k": precision_at_k,
                "recall_at_k": recall_at_k,
                "ranking_consistency": ranking_consistency,
                "mean_score_by_tier": {
                    t: round(sum(vals) / len(vals), 2) if vals else 0.0
                    for t, vals in tier_scores.items()
                },
            },
            "recommendation_quality": {
                "total_suggestions": total_suggestions,
                "fact_preservation_rate": fact_preservation_rate,
                "hallucination_rate": hallucination_rate,
                "actionability_rate": actionability_rate,
            },
            "parsing_quality": {
                "usable_output_rate": usable_output_rate,
                "section_detection_accuracy": section_detection_accuracy,
                "skill_extraction_precision": skill_precision,
                "skill_extraction_recall": skill_recall,
            },
            "pair_results": pair_results,
        }
