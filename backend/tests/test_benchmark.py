"""Automated AI Benchmark Regression Tests (Section 10.3 / Phase 11)."""

import pytest

from app.services.ai.benchmark import BenchmarkRunner


@pytest.mark.asyncio
async def test_phase_11_benchmark_quality_thresholds():
    """
    Runs the 15-pair synthetic labeled benchmark and verifies:
    - Matching: Precision@K >= 0.85, Recall@K >= 0.85, Ranking Consistency >= 0.90
    - Recommendation: Fact-preservation == 1.0, Hallucination rate == 0.0
    - Parsing: Usable structured output >= 0.90 (Section 10.3)
    """
    results = await BenchmarkRunner.run(
        provider_label="nlp_deterministic",
        force_nlp_only=True,
    )

    assert results["total_pairs"] == 15

    matching = results["matching_quality"]
    assert matching["precision_at_k"] >= 0.85
    assert matching["recall_at_k"] >= 0.85
    assert matching["ranking_consistency"] >= 0.90
    assert (
        matching["mean_score_by_tier"]["Strong"]
        > matching["mean_score_by_tier"]["Medium"]
        > matching["mean_score_by_tier"]["Weak"]
    )

    rec = results["recommendation_quality"]
    assert rec["fact_preservation_rate"] == 1.0
    assert rec["hallucination_rate"] == 0.0
    assert rec["actionability_rate"] >= 0.90

    parsing = results["parsing_quality"]
    assert parsing["usable_output_rate"] >= 0.90
    assert parsing["section_detection_accuracy"] >= 0.90
