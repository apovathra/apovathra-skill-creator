#!/usr/bin/env python3
"""Validate an Agent Skill without third-party dependencies.

Modified derivative work. See the repository NOTICE and Apache-2.0 license.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from skill_utils import parse_frontmatter, valid_skill_name


LINK_RE = re.compile(r"\[[^\]]+\]\((?!https?://|#|mailto:)([^)]+)\)")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
ALLOWED_FRONTMATTER = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


def validate(skill_path: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not skill_path.is_dir():
        return [f"Skill directory not found: {skill_path}"], warnings
    skill_md = skill_path / "SKILL.md"
    if not skill_md.is_file():
        return ["SKILL.md is required"], warnings

    try:
        metadata, body = parse_frontmatter(skill_md)
    except (OSError, ValueError) as exc:
        return [str(exc)], warnings

    name = metadata.get("name", "")
    description = metadata.get("description", "")
    if not valid_skill_name(name):
        errors.append("name must be <=64 characters using lowercase letters, numbers, and hyphens")
    if name and skill_path.name != name:
        errors.append(f"directory name {skill_path.name!r} must match frontmatter name {name!r}")
    if not description:
        errors.append("description is required")
    elif len(description) > 1024:
        errors.append("description exceeds 1024 characters")
    elif "TODO" in description:
        warnings.append("description still contains TODO")
    if not body:
        errors.append("SKILL.md body is empty")
    if "TODO" in body:
        warnings.append("SKILL.md body still contains TODO")

    unknown = sorted(set(metadata) - ALLOWED_FRONTMATTER)
    if unknown:
        warnings.append("unrecognized frontmatter keys: " + ", ".join(unknown))

    line_count = len(skill_md.read_text(encoding="utf-8").splitlines())
    if line_count > 500:
        warnings.append(f"SKILL.md is {line_count} lines; consider progressive disclosure")

    for match in LINK_RE.finditer(skill_md.read_text(encoding="utf-8")):
        target = match.group(1).split("#", 1)[0]
        if target and not (skill_path / target).exists():
            errors.append(f"broken local link: {target}")

    for path in skill_path.rglob("*"):
        if path.is_symlink():
            errors.append(f"symbolic links are not package-safe: {path.relative_to(skill_path)}")

    if (skill_path / "README.md").exists():
        warnings.append("README.md inside the skill is usually unnecessary; keep repository docs outside the package")

    version_path = skill_path / "VERSION"
    if version_path.exists():
        version = version_path.read_text(encoding="utf-8").strip()
        if not VERSION_RE.fullmatch(version):
            errors.append("VERSION must contain a semantic version such as 0.1.1")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path)
    args = parser.parse_args()
    skill_path = args.skill.expanduser().resolve()
    errors, warnings = validate(skill_path)

    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        return 1
    print(f"Valid skill: {skill_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
