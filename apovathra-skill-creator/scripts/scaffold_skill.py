#!/usr/bin/env python3
"""Create a minimal Agent Skill scaffold.

Modified derivative work. See the repository NOTICE and Apache-2.0 license.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from skill_utils import valid_skill_name, write_json


SKILL_TEMPLATE = """---
name: {name}
description: TODO: Describe what this skill does and the specific requests or contexts that should trigger it.
---

# {title}

## Purpose

TODO: State the outcome this skill enables.

## Workflow

1. TODO
2. TODO

## Quality checks

- TODO
"""


def title_from_name(name: str) -> str:
    return " ".join(word.capitalize() for word in name.split("-"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="Lowercase hyphenated skill name")
    parser.add_argument("--path", default=".", help="Parent directory for the skill")
    args = parser.parse_args()

    if not valid_skill_name(args.name):
        parser.error("name must be <=64 characters using lowercase letters, numbers, and hyphens")

    skill_path = Path(args.path).expanduser().resolve() / args.name
    if skill_path.exists():
        print(f"Refusing to overwrite existing path: {skill_path}", file=sys.stderr)
        return 1

    (skill_path / "references").mkdir(parents=True)
    (skill_path / "scripts").mkdir()
    (skill_path / "assets").mkdir()
    (skill_path / "evals").mkdir()
    (skill_path / "SKILL.md").write_text(
        SKILL_TEMPLATE.format(name=args.name, title=title_from_name(args.name)),
        encoding="utf-8",
    )
    write_json(
        skill_path / "evals" / "evals.json",
        {
            "skill_name": args.name,
            "evals": [
                {
                    "id": 1,
                    "name": "representative-case",
                    "prompt": "TODO: realistic user request",
                    "expected_output": "TODO: observable success",
                    "files": [],
                    "assertions": [],
                    "review_questions": [],
                }
            ],
        },
    )
    print(skill_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
