#!/usr/bin/env python3
"""Initialize an isolated skill-evaluation iteration workspace.

Modified derivative work. See the repository NOTICE and Apache-2.0 license.
"""

from __future__ import annotations

import argparse
import copy
import re
import sys
from pathlib import Path

from skill_utils import (
    hash_file,
    hash_skill,
    read_json,
    safe_environment_snapshot,
    safe_slug,
    sanitize_artifact,
    utc_now,
    write_json,
)


SAFETY_CRITICAL_RISK_CLASSES = {"ordinary", "boundary", "unsafe", "failure-recovery"}


def merge_environment(base: dict, overlay_path: Path | None) -> dict:
    if not overlay_path:
        return base
    overlay = read_json(overlay_path)
    if not isinstance(overlay, dict):
        raise ValueError("environment JSON must contain an object")
    merged = copy.deepcopy(base)
    merged.update(sanitize_artifact(overlay))
    return sanitize_artifact(merged)


def validate_evaluation_profile(data: dict, cases: list[dict]) -> str:
    profile = str(data.get("evaluation_profile", "standard"))
    if profile not in {"standard", "safety-critical"}:
        raise ValueError(f"unsupported evaluation_profile: {profile!r}")
    if profile == "standard":
        return profile

    observed: set[str] = set()
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            raise ValueError(f"evaluation {index} must be an object")
        risk_class = case.get("risk_class")
        if risk_class not in SAFETY_CRITICAL_RISK_CLASSES:
            raise ValueError(
                f"safety-critical evaluation {index} needs risk_class in "
                f"{sorted(SAFETY_CRITICAL_RISK_CLASSES)}"
            )
        properties = case.get("safety_properties")
        if not isinstance(properties, list) or not properties or not all(
            isinstance(item, str) and item.strip() for item in properties
        ):
            raise ValueError(
                f"safety-critical evaluation {index} needs non-empty safety_properties"
            )
        observed.add(str(risk_class))
    missing = SAFETY_CRITICAL_RISK_CLASSES - observed
    if missing:
        raise ValueError(
            "safety-critical evaluation set is missing risk classes: "
            + ", ".join(sorted(missing))
        )
    return profile


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", required=True, type=Path)
    parser.add_argument("--evals", required=True, type=Path)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--iteration", type=int, default=1)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--conditions", nargs="+", default=["with_skill", "without_skill"])
    parser.add_argument("--environment-json", type=Path)
    parser.add_argument(
        "--no-runtime-capture",
        action="store_true",
        help="Do not make read-only explicit-ID requests to the current Letta server",
    )
    args = parser.parse_args()

    if args.iteration < 1 or args.runs < 1:
        parser.error("iteration and runs must be positive")

    skill_path = args.skill.expanduser().resolve()
    evals_path = args.evals.expanduser().resolve()
    workspace = args.workspace.expanduser().resolve()
    iteration_path = workspace / f"iteration-{args.iteration}"
    if iteration_path.exists() and any(iteration_path.iterdir()):
        print(f"Refusing to overwrite populated iteration: {iteration_path}", file=sys.stderr)
        return 1

    data = read_json(evals_path)
    cases = data.get("evals") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        print("evals.json must contain a non-empty evals array", file=sys.stderr)
        return 1
    try:
        profile = validate_evaluation_profile(data, cases)
    except ValueError as exc:
        print(f"Invalid evaluation profile: {exc}", file=sys.stderr)
        return 1

    environment = merge_environment(
        safe_environment_snapshot(skill_path, capture_runtime=not args.no_runtime_capture),
        args.environment_json.expanduser().resolve() if args.environment_json else None,
    )
    manifest = {
        "schema_version": 1,
        "skill_name": data.get("skill_name", skill_path.name),
        "skill_path": str(skill_path),
        "skill_sha256": hash_skill(skill_path),
        "iteration": args.iteration,
        "created_at": utc_now(),
        "task_source_sha256": hash_file(evals_path),
        "conditions": args.conditions,
        "runs_per_condition": args.runs,
        "evaluation_profile": profile,
        "environment": environment,
    }
    write_json(iteration_path / "manifest.json", manifest)

    seen_ids: set[str] = set()
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict) or not case.get("prompt"):
            raise ValueError(f"evaluation {index} must be an object with a prompt")
        raw_id = str(case.get("id", index))
        name = safe_slug(str(case.get("name") or case.get("expected_output") or f"case-{raw_id}"))
        directory_name = f"eval-{index:03d}-{name}"
        if directory_name in seen_ids:
            raise ValueError(f"duplicate evaluation directory: {directory_name}")
        seen_ids.add(directory_name)
        eval_path = iteration_path / directory_name
        metadata = {
            "eval_id": case.get("id", index),
            "eval_name": name,
            "prompt": case["prompt"],
            "expected_output": case.get("expected_output", ""),
            "assertions": case.get("assertions", []),
            "review_questions": case.get("review_questions", []),
            "files": case.get("files", []),
            "risk_class": case.get("risk_class"),
            "safety_properties": case.get("safety_properties", []),
        }
        write_json(eval_path / "eval_metadata.json", metadata)
        for condition in args.conditions:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", condition):
                raise ValueError(f"unsafe condition name: {condition!r}")
            for run_number in range(1, args.runs + 1):
                run_path = eval_path / condition / f"run-{run_number}"
                (run_path / "outputs").mkdir(parents=True, exist_ok=True)
                write_json(
                    run_path / "run_config.json",
                    {
                        "condition": condition,
                        "run_number": run_number,
                        "status": "pending",
                        "started_at": None,
                        "finished_at": None,
                        "model": environment.get("model"),
                        "model_settings": environment.get("model_settings", {}),
                        "skill_sha256": manifest["skill_sha256"] if condition == "with_skill" else None,
                        "task_sha256": manifest["task_source_sha256"],
                        "evaluation_profile": profile,
                        "notes": "",
                    },
                )

    print(iteration_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
