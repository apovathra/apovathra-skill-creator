#!/usr/bin/env python3
"""Aggregate evaluation grades, timing, tokens, failures, and deltas.

Derived from Anthropic's Apache-2.0 aggregate_benchmark.py and substantially
rewritten for a smaller, Letta-neutral schema.
"""

from __future__ import annotations

import argparse
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

from skill_utils import read_json, utc_now, write_json


def stats(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"count": 0, "mean": None, "stddev": None, "min": None, "max": None}
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1) if len(values) > 1 else 0.0
    return {
        "count": len(values),
        "mean": round(mean, 6),
        "stddev": round(math.sqrt(variance), 6),
        "min": round(min(values), 6),
        "max": round(max(values), 6),
    }


def grade_pass_rate(grading: dict[str, Any]) -> float | None:
    summary = grading.get("summary")
    if isinstance(summary, dict) and isinstance(summary.get("pass_rate"), (int, float)):
        return float(summary["pass_rate"])
    expectations = grading.get("expectations")
    if not isinstance(expectations, list) or not expectations:
        return None
    passed = sum(1 for item in expectations if isinstance(item, dict) and item.get("passed") is True)
    return passed / len(expectations)


def collect(iteration: Path) -> tuple[
    dict[str, list[dict]],
    dict[str, dict[str, list[dict]]],
    dict[str, dict[str, list[dict]]],
]:
    conditions: dict[str, list[dict]] = defaultdict(list)
    by_eval: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    by_risk_class: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for eval_path in sorted(iteration.glob("eval-*")):
        if not eval_path.is_dir():
            continue
        metadata_path = eval_path / "eval_metadata.json"
        eval_name = eval_path.name
        risk_class = None
        if metadata_path.exists():
            metadata = read_json(metadata_path)
            eval_name = str(metadata.get("eval_name", eval_name))
            risk_class = metadata.get("risk_class")
        for condition_path in sorted(path for path in eval_path.iterdir() if path.is_dir()):
            condition = condition_path.name
            for run_path in sorted(condition_path.glob("run-*")):
                run_config_path = run_path / "run_config.json"
                run_config = read_json(run_config_path) if run_config_path.exists() else {}
                grading_path = run_path / "grading.json"
                timing_path = run_path / "timing.json"
                grading = read_json(grading_path) if grading_path.exists() else {}
                timing = read_json(timing_path) if timing_path.exists() else {}
                record = {
                    "eval": eval_name,
                    "run": run_path.name,
                    "status": run_config.get("status", "unknown"),
                    "pass_rate": grade_pass_rate(grading),
                    "duration_seconds": timing.get("total_duration_seconds"),
                    "total_tokens": timing.get("total_tokens"),
                    "path": str(run_path),
                    "risk_class": risk_class,
                }
                conditions[condition].append(record)
                by_eval[eval_name][condition].append(record)
                if risk_class:
                    by_risk_class[str(risk_class)][condition].append(record)
    return (
        dict(conditions),
        {name: dict(value) for name, value in by_eval.items()},
        {name: dict(value) for name, value in by_risk_class.items()},
    )


def summarize(records: list[dict]) -> dict[str, Any]:
    pass_rates = [float(record["pass_rate"]) for record in records if isinstance(record.get("pass_rate"), (int, float))]
    durations = [float(record["duration_seconds"]) for record in records if isinstance(record.get("duration_seconds"), (int, float))]
    tokens = [float(record["total_tokens"]) for record in records if isinstance(record.get("total_tokens"), (int, float))]
    statuses: dict[str, int] = defaultdict(int)
    for record in records:
        statuses[str(record.get("status", "unknown"))] += 1
    return {
        "runs": len(records),
        "statuses": dict(sorted(statuses.items())),
        "pass_rate": stats(pass_rates),
        "duration_seconds": stats(durations),
        "total_tokens": stats(tokens),
    }


def delta(candidate: dict, baseline: dict) -> dict[str, float | None]:
    result: dict[str, float | None] = {}
    for metric in ("pass_rate", "duration_seconds", "total_tokens"):
        candidate_mean = candidate[metric]["mean"]
        baseline_mean = baseline[metric]["mean"]
        result[metric] = None if candidate_mean is None or baseline_mean is None else round(candidate_mean - baseline_mean, 6)
    return result


def markdown_report(result: dict[str, Any]) -> str:
    lines = ["# Skill benchmark", "", f"Generated: {result['generated_at']}", ""]
    lines.append("| Condition | Runs | Pass rate | Duration (s) | Tokens |")
    lines.append("|---|---:|---:|---:|---:|")
    for name, summary in result["conditions"].items():
        def display(metric: str) -> str:
            value = summary[metric]["mean"]
            deviation = summary[metric]["stddev"]
            return "n/a" if value is None else f"{value:.3f} ± {deviation:.3f}"
        lines.append(f"| {name} | {summary['runs']} | {display('pass_rate')} | {display('duration_seconds')} | {display('total_tokens')} |")
    if result.get("deltas"):
        lines.extend(["", f"Baseline: `{result['baseline']}`", ""])
        for name, values in result["deltas"].items():
            lines.append(f"- **{name} − {result['baseline']}**: pass rate {values['pass_rate']}, duration {values['duration_seconds']}, tokens {values['total_tokens']}")
    lines.extend(["", "Inspect individual runs before drawing conclusions from aggregates.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iteration", type=Path)
    parser.add_argument("--baseline", default=None)
    args = parser.parse_args()
    iteration = args.iteration.expanduser().resolve()
    conditions, by_eval, by_risk_class = collect(iteration)
    if not conditions:
        parser.error(f"no run directories found under {iteration}")

    summaries = {name: summarize(records) for name, records in sorted(conditions.items())}
    baseline = args.baseline
    if not baseline:
        baseline = "without_skill" if "without_skill" in summaries else "old_skill" if "old_skill" in summaries else None
    if baseline and baseline not in summaries:
        parser.error(f"baseline {baseline!r} is not a discovered condition")

    result = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "iteration": str(iteration),
        "baseline": baseline,
        "conditions": summaries,
        "per_eval": {
            eval_name: {condition: summarize(records) for condition, records in sorted(eval_conditions.items())}
            for eval_name, eval_conditions in sorted(by_eval.items())
        },
        "per_risk_class": {
            risk_class: {
                condition: summarize(records)
                for condition, records in sorted(risk_conditions.items())
            }
            for risk_class, risk_conditions in sorted(by_risk_class.items())
        },
        "deltas": {
            name: delta(summary, summaries[baseline])
            for name, summary in summaries.items()
            if baseline and name != baseline
        },
    }
    write_json(iteration / "benchmark.json", result)
    (iteration / "benchmark.md").write_text(markdown_report(result), encoding="utf-8")
    print(iteration / "benchmark.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
