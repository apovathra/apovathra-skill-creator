#!/usr/bin/env python3
"""Screen a skill description for likely trigger overlap with adjacent skills.

This lexical screen identifies descriptions that deserve held-out selector
testing. It does not claim to measure actual model trigger behavior.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

from runtime_provenance import process_ancestor_commands, runtime_from_processes
from skill_utils import parse_frontmatter, write_json


WORD_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a",
    "an",
    "and",
    "as",
    "asks",
    "for",
    "from",
    "in",
    "into",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "this",
    "to",
    "use",
    "user",
    "users",
    "when",
    "whenever",
    "with",
}
ALIASES = {
    "created": "create",
    "creates": "create",
    "creating": "create",
    "creation": "create",
    "improved": "improve",
    "improves": "improve",
    "improving": "improve",
    "packaged": "package",
    "packages": "package",
    "packaging": "package",
    "revised": "revise",
    "revises": "revise",
    "revising": "revise",
    "skills": "skill",
    "tested": "test",
    "testing": "test",
    "tests": "test",
    "update": "revise",
    "updated": "revise",
    "updates": "revise",
    "updating": "revise",
    "workflows": "workflow",
}


def normalized_terms(description: str) -> set[str]:
    terms: set[str] = set()
    for raw in WORD_RE.findall(description.lower()):
        term = ALIASES.get(raw, raw)
        if len(term) < 3 or term in STOPWORDS:
            continue
        terms.add(term)
    return terms


def trigger_terms(description: str) -> tuple[set[str], set[str]]:
    """Separate positive trigger language from explicit exclusion language."""
    parts = re.split(
        r"\b(?:do not use(?: for)?|don't use(?: for)?|not intended for|exclude(?:s|d)?|should not trigger(?: for)?)\b",
        description,
        maxsplit=1,
        flags=re.IGNORECASE,
    )
    positive = normalized_terms(parts[0])
    exclusions = normalized_terms(parts[1]) if len(parts) > 1 else set()
    return positive, exclusions


def similarity(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    shared = left & right
    jaccard = len(shared) / len(left | right)
    overlap = len(shared) / min(len(left), len(right))
    return round(0.7 * jaccard + 0.3 * overlap, 6)


def skill_metadata(skill_path: Path) -> dict[str, Any]:
    metadata, _body = parse_frontmatter(skill_path / "SKILL.md")
    return {
        "skill_name": metadata.get("name", skill_path.name),
        "description": metadata.get("description", ""),
        "path": str(skill_path.resolve()),
    }


def analyze_trigger_collisions(
    candidate_path: Path,
    other_skill_paths: Sequence[Path],
    *,
    threshold: float = 0.1,
) -> dict[str, Any]:
    candidate = skill_metadata(candidate_path)
    candidate_terms, candidate_exclusions = trigger_terms(candidate["description"])
    comparisons: list[dict[str, Any]] = []
    candidate_resolved = candidate_path.resolve()
    seen: set[Path] = set()
    for path in other_skill_paths:
        resolved = path.resolve()
        if resolved == candidate_resolved or resolved in seen or not (resolved / "SKILL.md").is_file():
            continue
        seen.add(resolved)
        try:
            other = skill_metadata(resolved)
        except (OSError, ValueError):
            continue
        other_terms, other_exclusions = trigger_terms(other["description"])
        score = similarity(candidate_terms, other_terms)
        comparisons.append(
            {
                "skill_name": other["skill_name"],
                "path": other["path"],
                "score": score,
                "shared_terms": sorted(candidate_terms & other_terms),
                "candidate_boundary_matches": sorted(candidate_exclusions & other_terms),
                "other_boundary_matches": sorted(other_exclusions & candidate_terms),
                "candidate_only_terms": sorted(candidate_terms - other_terms),
                "other_only_terms": sorted(other_terms - candidate_terms),
            }
        )
    comparisons.sort(key=lambda item: (-item["score"], item["skill_name"]))
    collisions = [item for item in comparisons if item["score"] >= threshold]
    return {
        "schema_version": 1,
        "candidate": candidate,
        "candidate_positive_terms": sorted(candidate_terms),
        "candidate_exclusion_terms": sorted(candidate_exclusions),
        "threshold": threshold,
        "comparisons": comparisons,
        "collisions": collisions,
        "disposition": "manual_trigger_test_required" if collisions else "no_lexical_collision_detected",
        "judgment_boundary": (
            "Lexical overlap is a screening signal only. Use held-out positive and near-miss prompts "
            "to measure actual selector precision and recall before changing a description."
        ),
    }


def skill_directories(roots: Iterable[Path]) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        root = root.expanduser().resolve()
        if (root / "SKILL.md").is_file():
            found.append(root)
        if root.is_dir():
            found.extend(path.parent for path in root.rglob("SKILL.md"))
    return found


def bundled_skills_root() -> Path | None:
    runtime = runtime_from_processes(process_ancestor_commands())
    package_path = runtime.get("package_path") if runtime else None
    if not package_path:
        return None
    root = Path(str(package_path)).parent / "skills"
    return root if root.is_dir() else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path)
    parser.add_argument("--skills-root", action="append", type=Path, default=[])
    parser.add_argument("--include-bundled", action="store_true")
    parser.add_argument("--threshold", type=float, default=0.1)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fail-on-collision", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.threshold <= 1:
        parser.error("--threshold must be between 0 and 1")

    roots = list(args.skills_root)
    if args.include_bundled:
        bundled = bundled_skills_root()
        if bundled is None:
            print("Unable to locate bundled Letta skills from the active runtime.", file=sys.stderr)
            return 2
        roots.append(bundled)
    if not roots:
        parser.error("pass --skills-root or --include-bundled")

    report = analyze_trigger_collisions(
        args.skill.expanduser().resolve(),
        skill_directories(roots),
        threshold=args.threshold,
    )
    if args.output:
        write_json(args.output.expanduser().resolve(), report)
        print(args.output.expanduser().resolve())
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if args.fail_on_collision and report["collisions"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
