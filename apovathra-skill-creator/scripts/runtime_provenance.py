#!/usr/bin/env python3
"""Capture secret-safe Letta runtime and model provenance.

The active runtime is identified from the running process tree when possible.
The first ``letta`` executable on PATH is recorded separately because it may be
stale or belong to a different installation.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import urlsplit


VERSION_RE = re.compile(r"(?<!\d)(\d+\.\d+\.\d+)(?!\d)")
AGENT_ID_RE = re.compile(r"^agent-[A-Za-z0-9_-]+$")
CONVERSATION_ID_RE = re.compile(r"^conv-[A-Za-z0-9_-]+$")
SAFE_MODEL_SETTING_KEYS = {
    "max_output_tokens",
    "max_tokens",
    "parallel_tool_calls",
    "provider_type",
    "reasoning",
    "strict",
    "temperature",
    "verbosity",
}
SAFE_REASONING_KEYS = {
    "effort",
    "reasoning_effort",
    "reasoning_summary",
    "summary",
}
SAFE_COMPACTION_KEYS = {
    "clip_chars",
    "mode",
    "model",
    "prompt_acknowledgement",
    "sliding_window_percentage",
}


RequestJson = Callable[[str, dict[str, str], float], dict[str, Any]]


def parse_version(value: str | None) -> str | None:
    if not value:
        return None
    match = VERSION_RE.search(value)
    return match.group(1) if match else None


def command_output(arguments: Sequence[str], timeout: float = 10) -> str | None:
    try:
        result = subprocess.run(
            list(arguments),
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None


def process_ancestor_commands(limit: int = 16) -> list[str]:
    commands: list[str] = []
    pid = os.getppid()
    for _ in range(limit):
        output = command_output(["ps", "-o", "ppid=,command=", "-p", str(pid)], timeout=2)
        if not output:
            break
        fields = output.strip().split(None, 1)
        if len(fields) != 2:
            break
        try:
            parent = int(fields[0])
        except ValueError:
            break
        commands.append(fields[1])
        if parent <= 1 or parent == pid:
            break
        pid = parent
    return commands


def entrypoint_candidates(command: str) -> list[Path]:
    """Return existing absolute letta.js paths, including paths with spaces."""
    marker = "/node_modules/@letta-ai/letta-code/letta.js"
    candidates: list[Path] = []
    search_from = 0
    while True:
        marker_index = command.find(marker, search_from)
        if marker_index < 0:
            break
        end = marker_index + len(marker)
        for index in range(marker_index, -1, -1):
            if command[index] != "/":
                continue
            candidate = Path(command[index:end])
            if candidate.is_file():
                candidates.append(candidate.resolve())
                break
        search_from = end
    return candidates


def runtime_from_processes(commands: Sequence[str]) -> dict[str, Any] | None:
    for command in commands:
        for entrypoint in entrypoint_candidates(command):
            package_path = entrypoint.parent / "package.json"
            try:
                package = json.loads(package_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if package.get("name") != "@letta-ai/letta-code":
                continue
            version = parse_version(str(package.get("version", "")))
            if version:
                return {
                    "version": version,
                    "source": "process_ancestor_package",
                    "entrypoint": str(entrypoint),
                    "package_path": str(package_path.resolve()),
                }
    return None


def cli_provenance(cli_path: str | None = None, cli_version: str | None = None) -> dict[str, Any]:
    executable = cli_path if cli_path is not None else shutil.which("letta")
    raw_version = cli_version
    if executable and raw_version is None:
        raw_version = command_output([executable, "--version"])
    return {
        "executable": executable,
        "version": parse_version(raw_version),
        "version_raw": raw_version,
    }


def default_request_json(url: str, headers: dict[str, str], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"server returned HTTP {exc.code}") from None
    except urllib.error.URLError:
        raise RuntimeError("server request failed") from None
    if not isinstance(payload, dict):
        raise RuntimeError("server returned a non-object response")
    return payload


def safe_reasoning(value: Any) -> dict[str, Any] | str | None:
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return None
    return {key: value[key] for key in sorted(SAFE_REASONING_KEYS) if key in value and isinstance(value[key], (str, int, float, bool, type(None)))}


def safe_model_settings(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    safe: dict[str, Any] = {}
    for key in sorted(SAFE_MODEL_SETTING_KEYS):
        if key not in value:
            continue
        nested = value[key]
        if key == "reasoning":
            reasoning = safe_reasoning(nested)
            if reasoning is not None:
                safe[key] = reasoning
        elif isinstance(nested, (str, int, float, bool, type(None))):
            safe[key] = nested
    return safe


def safe_compaction_settings(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    return {
        key: value[key]
        for key in sorted(SAFE_COMPACTION_KEYS)
        if key in value and isinstance(value[key], (str, int, float, bool, type(None)))
    }


def safe_server_configuration(value: Mapping[str, Any], scope: str, target_id: str) -> dict[str, Any]:
    llm_config = value.get("llm_config")
    llm_context = llm_config.get("context_window") if isinstance(llm_config, dict) else None
    context_limit = value.get("context_window_limit")
    context_window = context_limit if isinstance(context_limit, int) and context_limit > 0 else llm_context
    return {
        "status": "captured",
        "source": "explicit_server_get",
        "scope": scope,
        "target_id": target_id,
        "model": value.get("model") if isinstance(value.get("model"), str) else None,
        "model_settings": safe_model_settings(value.get("model_settings")),
        "context_window": context_window if isinstance(context_window, int) else None,
        "compaction_settings": safe_compaction_settings(value.get("compaction_settings")),
    }


def validated_base_url(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("LETTA_BASE_URL must be an absolute HTTP(S) URL")
    if parsed.username or parsed.password:
        raise ValueError("LETTA_BASE_URL must not contain credentials")
    return value.rstrip("/")


def capture_server_configuration(
    environ: Mapping[str, str],
    request_json: RequestJson,
    timeout: float = 5,
) -> tuple[dict[str, Any], list[str]]:
    warnings: list[str] = []
    agent_id = environ.get("AGENT_ID") or environ.get("LETTA_AGENT_ID")
    conversation_id = environ.get("CONVERSATION_ID") or environ.get("LETTA_CONVERSATION_ID")
    base_url = environ.get("LETTA_BASE_URL")
    api_key = environ.get("LETTA_API_KEY")
    missing = [
        name
        for name, value in (("AGENT_ID", agent_id), ("LETTA_BASE_URL", base_url), ("LETTA_API_KEY", api_key))
        if not value
    ]
    if missing:
        return {
            "status": "unavailable",
            "source": "explicit_server_get",
            "scope": None,
            "reason": "missing_runtime_fields",
            "missing": missing,
        }, warnings

    if not AGENT_ID_RE.fullmatch(str(agent_id)):
        return {
            "status": "unavailable",
            "source": "explicit_server_get",
            "scope": None,
            "reason": "AGENT_ID is not a globally explicit agent identifier",
        }, warnings

    try:
        safe_base_url = validated_base_url(str(base_url))
    except ValueError as exc:
        return {
            "status": "unavailable",
            "source": "explicit_server_get",
            "scope": None,
            "reason": str(exc),
        }, warnings

    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    try:
        agent = request_json(f"{safe_base_url}/v1/agents/{agent_id}", headers, timeout)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        return {
            "status": "unavailable",
            "source": "explicit_server_get",
            "scope": None,
            "reason": str(exc),
        }, warnings

    returned_agent_id = agent.get("id")
    if returned_agent_id is not None and returned_agent_id != agent_id:
        return {
            "status": "unavailable",
            "source": "explicit_server_get",
            "scope": None,
            "reason": "agent response identity did not match AGENT_ID",
        }, warnings
    configuration = safe_server_configuration(agent, "agent_default", str(agent_id))

    if conversation_id and CONVERSATION_ID_RE.fullmatch(str(conversation_id)):
        try:
            conversation = request_json(
                f"{safe_base_url}/v1/conversations/{conversation_id}", headers, timeout
            )
            returned_conversation_id = conversation.get("id")
            returned_conversation_agent = conversation.get("agent_id") or conversation.get("agentId")
            if returned_conversation_id is not None and returned_conversation_id != conversation_id:
                raise RuntimeError("conversation response identity did not match CONVERSATION_ID")
            if returned_conversation_agent is not None and returned_conversation_agent != agent_id:
                raise RuntimeError("conversation response agent did not match AGENT_ID")
            configuration = safe_server_configuration(conversation, "conversation", str(conversation_id))
        except (OSError, RuntimeError, ValueError, json.JSONDecodeError):
            configuration["status"] = "partial"
            configuration["reason"] = "exact conversation capture failed; retained agent defaults"
            warnings.append(
                "exact conversation capture failed; provenance contains agent defaults, not effective conversation state"
            )
    elif conversation_id:
        warnings.append(
            f"conversation identifier {conversation_id!r} is not globally explicit; captured agent defaults instead"
        )
    else:
        warnings.append("CONVERSATION_ID is unavailable; captured agent defaults instead")
    return configuration, warnings


def capture_runtime_provenance(
    *,
    environ: Mapping[str, str] | None = None,
    process_commands: Sequence[str] | None = None,
    request_json: RequestJson = default_request_json,
    cli_path: str | None = None,
    cli_version: str | None = None,
    capture_server: bool = True,
) -> dict[str, Any]:
    environment = dict(os.environ if environ is None else environ)
    commands = process_ancestor_commands() if process_commands is None else list(process_commands)
    runtime = runtime_from_processes(commands)
    if runtime is None:
        explicit_version = parse_version(environment.get("LETTA_CODE_VERSION"))
        runtime = {
            "version": explicit_version,
            "source": "LETTA_CODE_VERSION" if explicit_version else "unavailable",
            "entrypoint": None,
            "package_path": None,
        }

    cli = cli_provenance(cli_path=cli_path, cli_version=cli_version)
    cli["differs_from_runtime"] = bool(
        runtime.get("version") and cli.get("version") and runtime["version"] != cli["version"]
    )
    warnings: list[str] = []
    if cli["differs_from_runtime"]:
        warnings.append(
            "the PATH-resolved Letta CLI version differs from the active runtime; do not use it as runtime provenance"
        )

    if capture_server:
        configuration, server_warnings = capture_server_configuration(environment, request_json)
        warnings.extend(server_warnings)
    else:
        configuration = {
            "status": "disabled",
            "source": "explicit_server_get",
            "scope": None,
            "reason": "runtime capture disabled by caller",
        }

    return {
        "agent_id": environment.get("AGENT_ID") or environment.get("LETTA_AGENT_ID"),
        "conversation_id": environment.get("CONVERSATION_ID") or environment.get("LETTA_CONVERSATION_ID"),
        "model": configuration.get("model"),
        "model_settings": configuration.get("model_settings", {}),
        "context_window": configuration.get("context_window"),
        "compaction_settings": configuration.get("compaction_settings", {}),
        "configuration": configuration,
        "letta_runtime": runtime,
        "letta_cli": cli,
        "letta_version": runtime.get("version"),
        "letta_version_source": runtime.get("source"),
        "platform": platform.system() or None,
        "machine": platform.machine() or None,
        "python_version": platform.python_version(),
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--no-server",
        action="store_true",
        help="Capture process and CLI provenance without reading model configuration",
    )
    args = parser.parse_args()
    provenance = capture_runtime_provenance(capture_server=not args.no_server)
    rendered = json.dumps(provenance, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        output = args.output.expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix(output.suffix + ".tmp")
        temporary.write_text(rendered, encoding="utf-8")
        temporary.replace(output)
        print(output)
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
