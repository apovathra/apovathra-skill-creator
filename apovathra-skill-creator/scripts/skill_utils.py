#!/usr/bin/env python3
"""Shared utilities for Apováthra Skill Creator.

Derived conceptually from Anthropic's Apache-2.0 skill-creator and
substantially rewritten for Letta-native, dependency-free operation.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Tuple


NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SECRET_FIELD_RE = re.compile(
    r"api[_-]?key|access[_-]?key|secret|token|credential|password|authorization",
    re.IGNORECASE,
)
SAFE_TOKEN_METADATA_KEYS = {
    "cached_tokens",
    "input_tokens",
    "max_output_tokens",
    "max_tokens",
    "output_tokens",
    "reasoning_tokens",
    "token_budget",
    "token_count",
    "total_tokens",
}
EXCLUDED_PARTS = {
    ".git",
    "__pycache__",
    "node_modules",
    "dist",
    "evals",
}
EXCLUDED_FILES = {".DS_Store"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_frontmatter(path: Path) -> Tuple[Dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must begin with YAML frontmatter delimited by ---")

    try:
        end = next(index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration as exc:
        raise ValueError("SKILL.md frontmatter is missing its closing ---") from exc

    metadata: Dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"Unsupported frontmatter line: {line!r}")
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            raise ValueError("Frontmatter keys cannot be empty")
        if value[:1] == value[-1:] and value[:1] in {"'", '"'}:
            value = value[1:-1]
        metadata[key] = value

    return metadata, "\n".join(lines[end + 1 :]).strip()


def valid_skill_name(name: str) -> bool:
    return bool(NAME_RE.fullmatch(name)) and len(name) <= 64


def safe_slug(value: str, fallback: str = "case") -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:80].rstrip("-") or fallback


def iter_skill_files(skill_path: Path) -> Iterable[Path]:
    for path in sorted(skill_path.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(skill_path)
        if any(part in EXCLUDED_PARTS for part in relative.parts):
            continue
        if path.name in EXCLUDED_FILES or path.suffix == ".pyc":
            continue
        yield path


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_skill(skill_path: Path) -> str:
    digest = hashlib.sha256()
    for path in iter_skill_files(skill_path):
        relative = path.relative_to(skill_path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        digest.update(bytes.fromhex(hash_file(path)))
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def command_output(arguments: list[str], cwd: Path | None = None) -> str | None:
    try:
        result = subprocess.run(
            arguments,
            cwd=str(cwd) if cwd else None,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None


def sanitize_artifact(value: Any) -> Any:
    """Recursively redact secret-shaped fields before writing an artifact."""
    if isinstance(value, list):
        return [sanitize_artifact(item) for item in value]
    if not isinstance(value, dict):
        return value
    sanitized: Dict[str, Any] = {}
    for key, nested in value.items():
        normalized = str(key).lower().replace("-", "_")
        is_secret = bool(SECRET_FIELD_RE.search(str(key))) and normalized not in SAFE_TOKEN_METADATA_KEYS
        sanitized[str(key)] = "[redacted]" if is_secret else sanitize_artifact(nested)
    return sanitized


def safe_environment_snapshot(skill_path: Path, *, capture_runtime: bool = True) -> Dict[str, Any]:
    from runtime_provenance import capture_runtime_provenance

    memory_dir = os.environ.get("MEMORY_DIR")
    memory_path = Path(memory_dir).expanduser() if memory_dir else None
    memory_commit = None
    memory_dirty = None
    if memory_path and (memory_path / ".git").exists():
        memory_commit = command_output(["git", "rev-parse", "HEAD"], memory_path)
        status = command_output(["git", "status", "--porcelain"], memory_path)
        memory_dirty = bool(status)

    snapshot = capture_runtime_provenance(capture_server=capture_runtime)
    snapshot.update(
        {
            "memory_commit": memory_commit,
            "memory_dirty": memory_dirty,
            "skill_sha256": hash_skill(skill_path),
        }
    )
    return sanitize_artifact(snapshot)
