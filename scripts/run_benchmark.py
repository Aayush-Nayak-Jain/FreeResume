"""CLI Runner for Phase 11 AI Benchmark Evaluation (Section 10.3).

Executes the 15-pair synthetic labeled benchmark against configured providers
(deterministic baseline, and optionally live Ollama / Azure OpenAI) and writes:
- docs/benchmarks/benchmark_results.json
- docs/benchmarks/benchmark_report.md
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.services.ai.benchmark import BenchmarkRunner  # noqa: E402


def render_markdown_report(runs: list[dict]) -> str:
    lines = [
        "# AI Resume Intelligence Platform — Benchmark Report (Phase 11)",
        "",
        "> Synthetic labeled benchmark (15 resume/JD pairs, zero third-party PII) per Section 10.3.",
        "",
        "## Summary by Provider",
        "",
        "| Provider | Precision@K | Recall@K | Ranking Consistency | Fact Preservation | Hallucination Rate | Usable Parse Rate |",
        "|---|---|---|---|---|---|---|",
    ]

    for r in runs:
        m = r["matching_quality"]
        rec = r["recommendation_quality"]
        p = r["parsing_quality"]
        lines.append(
            f"| `{r['provider']}` | {m['precision_at_k']:.2%} (K={m['k']}) | "
            f"{m['recall_at_k']:.2%} | {m['ranking_consistency']:.2%} | "
            f"{rec['fact_preservation_rate']:.2%} | {rec['hallucination_rate']:.2%} | "
            f"{p['usable_output_rate']:.2%} |"
        )

    for r in runs:
        m = r["matching_quality"]
        p = r["parsing_quality"]
        lines.extend(
            [
                "",
                f"## Provider Detail: `{r['provider']}`",
                "",
                f"- **Mean Score by Tier:** Strong = `{m['mean_score_by_tier']['Strong']}`, "
                f"Medium = `{m['mean_score_by_tier']['Medium']}`, "
                f"Weak = `{m['mean_score_by_tier']['Weak']}`",
                f"- **Parsing Quality:** Section Accuracy = `{p['section_detection_accuracy']:.2%}`, "
                f"Skill Precision = `{p['skill_extraction_precision']:.2%}`, "
                f"Skill Recall = `{p['skill_extraction_recall']:.2%}`",
                "",
                "| ID | Target Role | Expected Tier | Composite Score | Req Coverage % | Grounded |",
                "|---|---|---|---|---|---|",
            ]
        )
        for pr in r["pair_results"]:
            lines.append(
                f"| {pr['id']} | {pr['target_role']} | {pr['expected_tier']} | "
                f"{pr['composite_score']:.1f} | {pr['required_coverage_pct']:.1f}% | "
                f"{'Yes' if pr['all_grounded'] else 'No'} |"
            )

    return "\n".join(lines) + "\n"


async def main_async(providers: list[str]) -> int:
    runs = []
    for prov in providers:
        if prov == "nlp_deterministic":
            runs.append(
                await BenchmarkRunner.run(provider_label="nlp_deterministic", force_nlp_only=True)
            )
        elif prov in ("ollama", "azure_openai"):
            settings.llm_provider = prov  # type: ignore[assignment]
            runs.append(await BenchmarkRunner.run(provider_label=prov, force_nlp_only=False))

    out_dir = ROOT_DIR / "docs" / "benchmarks"
    out_dir.mkdir(parents=True, exist_ok=True)
    results_file = out_dir / "benchmark_results.json"
    report_file = out_dir / "benchmark_report.md"

    results_file.write_text(json.dumps({"runs": runs}, indent=2), encoding="utf-8")
    report_file.write_text(render_markdown_report(runs), encoding="utf-8")

    print(f"Benchmark complete. Results written to {results_file} and {report_file}")
    for r in runs:
        print(
            f"[{r['provider']}] P@K={r['matching_quality']['precision_at_k']:.2%}, "
            f"Ranking={r['matching_quality']['ranking_consistency']:.2%}, "
            f"FactPres={r['recommendation_quality']['fact_preservation_rate']:.2%}, "
            f"Halluc={r['recommendation_quality']['hallucination_rate']:.2%}, "
            f"UsableParse={r['parsing_quality']['usable_output_rate']:.2%}"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 11 AI Benchmark")
    parser.add_argument(
        "--providers",
        nargs="+",
        default=["nlp_deterministic"],
        choices=["nlp_deterministic", "ollama", "azure_openai"],
        help="Providers to benchmark",
    )
    args = parser.parse_args()
    return asyncio.run(main_async(args.providers))


if __name__ == "__main__":
    sys.exit(main())
