"""Compare Mirador multi-agent coverage against a single-prompt baseline.

Runs both strategies over every benchmark architecture, prints a
comparison table, and writes ``docs/EVAL_RESULTS.md``. This is the
script behind the README metrics — run it with a live model:

    python -m scripts.compare_baseline            # real LLM (default)
    python -m scripts.compare_baseline --mock     # offline, no API key

Real mode needs ``OPENAI_API_KEY`` and Postgres up with the pattern library
ingested (``scripts/ingest_patterns.py``). Mock mode uses the deterministic eval fakes and is
what CI exercises via ``tests/eval/test_harness.py``.
"""

# ruff: noqa: T201 — print() is the intended output channel for this CLI.

from __future__ import annotations

import argparse
import asyncio
import json
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mirador.settings import get_settings
from tests.eval.architectures import ARCHITECTURES, Architecture
from tests.eval.harness import (
    CoverageResult,
    _run_mirador,
    _score_mirador,
    pattern_library_pool,
    run_single_prompt_baseline,
)

EVAL_RESULTS_PATH = Path(__file__).resolve().parent.parent / "docs" / "EVAL_RESULTS.md"


async def _mirador_result(
    arch: Architecture,
    *,
    use_real_llm: bool,
    pg_pool: Any,  # noqa: ANN401 — asyncpg ships no type stubs.
) -> CoverageResult:
    import time

    start = time.perf_counter()
    report = await _run_mirador(arch, use_real_llm=use_real_llm, pg_pool=pg_pool)
    latency = time.perf_counter() - start
    return _score_mirador(arch, report, latency)


async def _baseline_result(arch: Architecture, *, use_mock: bool) -> CoverageResult:
    if use_mock:
        from tests.eval.fakes import baseline_mock_llm

        return await run_single_prompt_baseline(arch, llm=baseline_mock_llm())
    return await run_single_prompt_baseline(arch)


def _average(results: list[CoverageResult]) -> CoverageResult:
    """Collapse repeated runs of one architecture into their mean coverage."""
    n = len(results)
    return results[0].model_copy(
        update={
            "owasp_coverage": sum(r.owasp_coverage for r in results) / n,
            "surface_coverage": sum(r.surface_coverage for r in results) / n,
        }
    )


def _pct(value: float) -> str:
    return f"{value * 100:5.1f}%"


def _render_table(rows: list[tuple[CoverageResult, CoverageResult]]) -> str:
    lines = [
        "| Architecture | Mirador OWASP% | Baseline OWASP% | Δ OWASP | "
        "Mirador Surface% | Baseline Surface% | Δ Surface |",
        "|---|---|---|---|---|---|---|",
    ]
    for mirador, base in rows:
        d_owasp = mirador.owasp_coverage - base.owasp_coverage
        d_surface = mirador.surface_coverage - base.surface_coverage
        lines.append(
            f"| `{mirador.architecture_id}` | {_pct(mirador.owasp_coverage)} | "
            f"{_pct(base.owasp_coverage)} | {d_owasp * 100:+5.1f} | "
            f"{_pct(mirador.surface_coverage)} | {_pct(base.surface_coverage)} | "
            f"{d_surface * 100:+5.1f} |"
        )
    return "\n".join(lines)


def _render_markdown(
    rows: list[tuple[CoverageResult, CoverageResult]], *, used_real_llm: bool, runs: int = 1
) -> str:
    n = len(rows) or 1
    mirador_owasp = sum(r[0].owasp_coverage for r in rows) / n
    base_owasp = sum(r[1].owasp_coverage for r in rows) / n
    mirador_surface = sum(r[0].surface_coverage for r in rows) / n
    base_surface = sum(r[1].surface_coverage for r in rows) / n
    mode = (
        f"live LLM ({get_settings().llm_model})"
        if used_real_llm
        else "offline mock (deterministic)"
    )
    return (
        "# Mirador Evaluation Results\n\n"
        f"_Generated {datetime.now(UTC).isoformat(timespec='seconds')} "
        f"— mode: {mode}, mean of {runs} run(s)._\n\n"
        "Multi-agent Mirador vs. a single-prompt baseline across "
        f"{len(rows)} benchmark architectures. Coverage = fraction of the "
        "expected OWASP LLM Top 10 categories / threat surfaces found.\n\n"
        f"{_render_table(rows)}\n\n"
        "## Aggregate\n\n"
        "| Metric | Mirador | Baseline | Delta |\n"
        "|---|---|---|---|\n"
        f"| Mean OWASP coverage | {_pct(mirador_owasp)} | {_pct(base_owasp)} | "
        f"{(mirador_owasp - base_owasp) * 100:+.1f} |\n"
        f"| Mean surface coverage | {_pct(mirador_surface)} | {_pct(base_surface)} | "
        f"{(mirador_surface - base_surface) * 100:+.1f} |\n"
    )


def _write_text(path: Path, text: str) -> None:
    """Sync helper: keeps file IO out of the async ``main`` scope (ASYNC240)."""
    path.write_text(text, encoding="utf-8")


async def main(*, use_mock: bool, output: Path = EVAL_RESULTS_PATH, runs: int = 1) -> None:
    use_real_llm = not use_mock
    rows: list[tuple[CoverageResult, CoverageResult]] = []
    details: list[dict[str, Any]] = []
    async with nullcontext() if use_mock else pattern_library_pool() as pool:
        for arch in ARCHITECTURES:
            print(f">>> {arch.id}: {arch.description[:70]}…")
            pairs: list[tuple[CoverageResult, CoverageResult]] = []
            for run in range(1, runs + 1):
                mirador = await _mirador_result(arch, use_real_llm=use_real_llm, pg_pool=pool)
                base = await _baseline_result(arch, use_mock=use_mock)
                pairs.append((mirador, base))
                details += [{"run": run, **r.model_dump(mode="json")} for r in (mirador, base)]
                print(
                    f"    run {run}  Mirador owasp={_pct(mirador.owasp_coverage)} "
                    f"surface={_pct(mirador.surface_coverage)} "
                    f"(surfaces={mirador.surface_count}, iters={mirador.iteration_count})  "
                    f"baseline owasp={_pct(base.owasp_coverage)} "
                    f"surface={_pct(base.surface_coverage)}"
                )
            rows.append((_average([m for m, _ in pairs]), _average([b for _, b in pairs])))

    print("\n" + _render_table(rows))
    markdown = _render_markdown(rows, used_real_llm=use_real_llm, runs=runs)
    _write_text(output, markdown)
    # Names and codes behind every score, so a run can be checked by hand.
    details_path = output.with_suffix(".json")
    _write_text(details_path, json.dumps(details, indent=2))
    print(f"\nWrote {output} and {details_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use deterministic offline fakes instead of a live LLM.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=EVAL_RESULTS_PATH,
        help="Where to write the results (default: docs/EVAL_RESULTS.md).",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=1,
        help="Repeat every architecture this many times and report the mean.",
    )
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    asyncio.run(main(use_mock=args.mock, output=args.output, runs=args.runs))
