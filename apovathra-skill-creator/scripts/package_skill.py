#!/usr/bin/env python3
"""Validate and package an Agent Skill as a .skill ZIP archive.

Modified derivative work. See the repository NOTICE and Apache-2.0 license.
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

from skill_utils import iter_skill_files
from validate_skill import validate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path)
    parser.add_argument("output", nargs="?", type=Path, default=Path.cwd())
    args = parser.parse_args()

    skill_path = args.skill.expanduser().resolve()
    errors, warnings = validate(skill_path)
    for warning in warnings:
        print(f"WARNING: {warning}")
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    output_dir = args.output.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / f"{skill_path.name}.skill"
    temporary = archive.with_suffix(".skill.tmp")

    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in iter_skill_files(skill_path):
            archive_name = Path(skill_path.name) / path.relative_to(skill_path)
            bundle.write(path, archive_name.as_posix())
    temporary.replace(archive)
    print(archive)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
