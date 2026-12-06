#!/usr/bin/env python3
"""Inventory source material without pretending to judge conceptual sufficiency."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

from skill_utils import hash_file, write_json


DEFAULT_MAX_TEXT_BYTES = 2_000_000


def source_files(paths: Iterable[Path]) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    blockers: list[str] = []
    seen: set[Path] = set()
    for supplied in paths:
        expanded = supplied.expanduser()
        if not expanded.exists():
            blockers.append(f"missing source: {expanded.resolve()}")
            continue
        if expanded.is_symlink():
            blockers.append(f"symbolic-link source requires explicit resolution: {expanded.absolute()}")
            continue
        path = expanded.resolve()
        candidates = [path] if path.is_file() else sorted(item for item in path.rglob("*") if item.is_file() and not item.is_symlink())
        if path.is_dir() and not candidates:
            blockers.append(f"source directory contains no files: {path}")
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved not in seen:
                files.append(resolved)
                seen.add(resolved)
    return files, blockers


def inspect_file(path: Path, max_text_bytes: int) -> tuple[dict[str, Any], str | None]:
    size = path.stat().st_size
    entry: dict[str, Any] = {
        "path": str(path),
        "size_bytes": size,
        "sha256": hash_file(path),
        "classification": None,
    }
    if size == 0:
        entry["classification"] = "empty"
        return entry, f"empty source: {path}"
    if size > max_text_bytes:
        entry["classification"] = "too_large_for_text_inspection"
        return entry, f"source exceeds {max_text_bytes} bytes and was not decoded: {path}"
    data = path.read_bytes()
    if b"\x00" in data:
        entry["classification"] = "binary_or_encoded"
        return entry, f"binary or encoded source requires a dedicated reader: {path}"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        entry["classification"] = "non_utf8_text_or_binary"
        return entry, f"non-UTF-8 source requires a dedicated reader: {path}"
    if not text.strip():
        entry["classification"] = "blank_text"
        return entry, f"blank text source: {path}"
    entry.update(
        {
            "classification": "usable_utf8_text",
            "line_count": len(text.splitlines()),
            "character_count": len(text),
        }
    )
    return entry, None


def inspect_sources(paths: Iterable[Path], max_text_bytes: int = DEFAULT_MAX_TEXT_BYTES) -> dict[str, Any]:
    if max_text_bytes < 1:
        raise ValueError("max_text_bytes must be positive")
    files, blockers = source_files(paths)
    entries: list[dict[str, Any]] = []
    limitations: list[str] = list(blockers)
    for path in files:
        entry, limitation = inspect_file(path, max_text_bytes)
        entries.append(entry)
        if limitation:
            limitations.append(limitation)
    usable = sum(1 for entry in entries if entry["classification"] == "usable_utf8_text")
    if usable == 0:
        status = "unsupported"
    elif limitations:
        status = "partial"
    else:
        status = "available"
    return {
        "schema_version": 1,
        "status": status,
        "source_count": len(entries),
        "usable_text_sources": usable,
        "sources": entries,
        "limitations": limitations,
        "judgment_boundary": (
            "This inventory can detect missing, empty, oversized, binary, and unreadable inputs; "
            "it cannot determine conceptual sufficiency, correctness, authority, or contradictions. "
            "A human or qualified agent must assess whether the usable sources support a trustworthy skill."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("--max-text-bytes", type=int, default=DEFAULT_MAX_TEXT_BYTES)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fail-if-unsupported", action="store_true")
    args = parser.parse_args()
    report = inspect_sources(args.sources, args.max_text_bytes)
    if args.output:
        output = args.output.expanduser().resolve()
        write_json(output, report)
        print(output)
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if args.fail_if_unsupported and report["status"] == "unsupported" else 0


if __name__ == "__main__":
    raise SystemExit(main())
