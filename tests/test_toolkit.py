#!/usr/bin/env python3
"""Tests for Apováthra Skill Creator's dependency-free toolkit."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "apovathra-skill-creator" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from analyze_triggers import analyze_trigger_collisions  # noqa: E402
from inspect_sources import inspect_sources  # noqa: E402
from runtime_provenance import capture_runtime_provenance  # noqa: E402
from skill_utils import hash_skill, read_json, sanitize_artifact, write_json  # noqa: E402
from validate_skill import validate  # noqa: E402


class ToolkitTests(unittest.TestCase):
    def run_script(self, name: str, *arguments: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPTS / name), *map(str, arguments)],
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def test_scaffold_validate_and_package(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.run_script("scaffold_skill.py", "processing-widgets", "--path", root)
            skill = root / "processing-widgets"
            skill_md = skill / "SKILL.md"
            skill_md.write_text(
                "---\n"
                "name: processing-widgets\n"
                "description: Processes widgets with a reproducible workflow. Use whenever a user asks to inspect or transform widget files.\n"
                "---\n\n"
                "# Processing Widgets\n\nInspect the input, transform it, and validate the output.\n",
                encoding="utf-8",
            )
            errors, _warnings = validate(skill)
            self.assertEqual(errors, [])
            digest = hash_skill(skill)
            self.assertEqual(len(digest), 64)

            output = root / "dist"
            self.run_script("package_skill.py", skill, output)
            archive = output / "processing-widgets.skill"
            self.assertTrue(archive.exists())
            with zipfile.ZipFile(archive) as bundle:
                names = set(bundle.namelist())
            self.assertIn("processing-widgets/SKILL.md", names)
            self.assertNotIn("processing-widgets/evals/evals.json", names)

    def test_validation_detects_name_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            skill = Path(temporary) / "wrong-directory"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                "---\nname: right-name\ndescription: Does a useful task when requested.\n---\n\n# Body\n",
                encoding="utf-8",
            )
            errors, _warnings = validate(skill)
            self.assertTrue(any("must match" in error for error in errors))

    def test_validation_checks_optional_version_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            skill = Path(temporary) / "versioned-skill"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                "---\nname: versioned-skill\ndescription: Performs a versioned workflow when requested.\n---\n\n# Body\n",
                encoding="utf-8",
            )
            (skill / "VERSION").write_text("release-next\n", encoding="utf-8")
            errors, _warnings = validate(skill)
            self.assertTrue(any("semantic version" in error for error in errors))

    def test_evaluation_aggregation_and_review(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            skill = root / "example-skill"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                "---\nname: example-skill\ndescription: Handles examples when a user requests an example workflow.\n---\n\n# Example\n\nDo the work.\n",
                encoding="utf-8",
            )
            evals = skill / "evals.json"
            write_json(
                evals,
                {
                    "skill_name": "example-skill",
                    "evals": [
                        {
                            "id": 1,
                            "name": "basic-case",
                            "prompt": "Produce the requested report",
                            "expected_output": "A complete report",
                            "files": [],
                            "assertions": ["The report exists"],
                            "review_questions": ["Is it useful?"],
                        }
                    ],
                },
            )
            workspace = root / "workspace"
            self.run_script(
                "init_evaluation.py",
                "--skill",
                skill,
                "--evals",
                evals,
                "--workspace",
                workspace,
                "--iteration",
                1,
                "--no-runtime-capture",
            )
            iteration = workspace / "iteration-1"
            eval_dir = next(iteration.glob("eval-*"))
            for condition, passed, duration, tokens in (
                ("with_skill", True, 10.0, 1000),
                ("without_skill", False, 8.0, 800),
            ):
                run = eval_dir / condition / "run-1"
                config = read_json(run / "run_config.json")
                config["status"] = "completed"
                write_json(run / "run_config.json", config)
                write_json(
                    run / "grading.json",
                    {
                        "expectations": [{"text": "The report exists", "passed": passed, "evidence": "test"}],
                        "summary": {"passed": int(passed), "failed": int(not passed), "pass_rate": float(passed)},
                    },
                )
                write_json(
                    run / "timing.json",
                    {"duration_ms": int(duration * 1000), "total_duration_seconds": duration, "total_tokens": tokens},
                )
                (run / "response.md").write_text(f"Response from {condition}\n", encoding="utf-8")

            self.run_script("aggregate_benchmark.py", iteration)
            benchmark = read_json(iteration / "benchmark.json")
            self.assertEqual(benchmark["deltas"]["with_skill"]["pass_rate"], 1.0)
            self.assertEqual(benchmark["deltas"]["with_skill"]["duration_seconds"], 2.0)

            review = iteration / "review.html"
            self.run_script("generate_review.py", iteration, "--output", review)
            review_text = review.read_text(encoding="utf-8")
            self.assertIn("Response from with_skill", review_text)
            self.assertIn("Export feedback.json", review_text)

    def test_runtime_capture_uses_active_package_and_explicit_agent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "Letta Visual.app" / "Contents" / "Resources" / "node_modules" / "@letta-ai" / "letta-code"
            package.mkdir(parents=True)
            entrypoint = package / "letta.js"
            entrypoint.write_text("", encoding="utf-8")
            write_json(package / "package.json", {"name": "@letta-ai/letta-code", "version": "0.34.10"})

            requests: list[str] = []

            def fake_request(url: str, _headers: dict[str, str], _timeout: float) -> dict:
                requests.append(url)
                return {
                    "id": "agent-current",
                    "model": "provider/model",
                    "llm_config": {"context_window": 1_000_000, "api_key": "must-not-leak"},
                    "model_settings": {
                        "max_output_tokens": 128_000,
                        "temperature": 1,
                        "parallel_tool_calls": True,
                        "reasoning": {"reasoning_effort": "high", "token": "must-not-leak"},
                        "authorization": "must-not-leak",
                        "unknown_provider_blob": {"secret": "must-not-leak"},
                    },
                    "compaction_settings": {
                        "mode": "self_compact_sliding_window",
                        "sliding_window_percentage": 0.6,
                        "prompt": "private prompt text",
                    },
                }

            provenance = capture_runtime_provenance(
                environ={
                    "AGENT_ID": "agent-current",
                    "CONVERSATION_ID": "default",
                    "LETTA_BASE_URL": "https://example.invalid",
                    "LETTA_API_KEY": "must-not-leak",
                },
                process_commands=[f"/Applications/Letta.app/Contents/MacOS/Letta {entrypoint} remote --backend api"],
                request_json=fake_request,
                cli_path="/stale/bin/letta",
                cli_version="0.28.12 (Letta Code)",
            )

            self.assertEqual(provenance["letta_runtime"]["version"], "0.34.10")
            self.assertEqual(provenance["letta_runtime"]["source"], "process_ancestor_package")
            self.assertEqual(provenance["letta_cli"]["version"], "0.28.12")
            self.assertTrue(provenance["letta_cli"]["differs_from_runtime"])
            self.assertEqual(requests, ["https://example.invalid/v1/agents/agent-current"])
            self.assertEqual(provenance["configuration"]["scope"], "agent_default")
            self.assertEqual(provenance["model"], "provider/model")
            self.assertEqual(provenance["model_settings"]["max_output_tokens"], 128_000)
            serialized = json.dumps(provenance)
            self.assertNotIn("must-not-leak", serialized)
            self.assertNotIn("private prompt text", serialized)
            self.assertNotIn("unknown_provider_blob", serialized)
            self.assertTrue(any("default" in warning for warning in provenance["warnings"]))

    def test_artifact_sanitizer_distinguishes_secret_tokens_from_token_counts(self) -> None:
        sanitized = sanitize_artifact(
            {
                "access_token": "secret",
                "nested": {"api_key": "secret", "max_output_tokens": 128_000},
                "total_tokens": 42,
            }
        )
        self.assertEqual(sanitized["access_token"], "[redacted]")
        self.assertEqual(sanitized["nested"]["api_key"], "[redacted]")
        self.assertEqual(sanitized["nested"]["max_output_tokens"], 128_000)
        self.assertEqual(sanitized["total_tokens"], 42)

    def test_runtime_capture_fetches_explicit_conversation_override(self) -> None:
        requests: list[str] = []

        def fake_request(url: str, _headers: dict[str, str], _timeout: float) -> dict:
            requests.append(url)
            if "/agents/" in url:
                return {"model": "provider/default", "model_settings": {"temperature": 1}}
            return {
                "id": "conv-current",
                "agent_id": "agent-current",
                "model": "provider/override",
                "context_window_limit": 350_000,
                "model_settings": {"verbosity": "low"},
            }

        provenance = capture_runtime_provenance(
            environ={
                "AGENT_ID": "agent-current",
                "CONVERSATION_ID": "conv-current",
                "LETTA_BASE_URL": "https://example.invalid/",
                "LETTA_API_KEY": "test-token",
            },
            process_commands=[],
            request_json=fake_request,
            cli_path=None,
            cli_version=None,
        )
        self.assertEqual(
            requests,
            [
                "https://example.invalid/v1/agents/agent-current",
                "https://example.invalid/v1/conversations/conv-current",
            ],
        )
        self.assertEqual(provenance["configuration"]["scope"], "conversation")
        self.assertEqual(provenance["model"], "provider/override")
        self.assertEqual(provenance["context_window"], 350_000)

    def test_runtime_capture_retains_agent_defaults_if_conversation_read_fails(self) -> None:
        def fake_request(url: str, _headers: dict[str, str], _timeout: float) -> dict:
            if "/agents/" in url:
                return {"id": "agent-current", "model": "provider/default"}
            raise RuntimeError("conversation unavailable")

        provenance = capture_runtime_provenance(
            environ={
                "AGENT_ID": "agent-current",
                "CONVERSATION_ID": "conv-current",
                "LETTA_BASE_URL": "https://example.invalid",
                "LETTA_API_KEY": "test-token",
            },
            process_commands=[],
            request_json=fake_request,
            cli_path="/missing/letta",
            cli_version=None,
        )
        self.assertEqual(provenance["configuration"]["status"], "partial")
        self.assertEqual(provenance["configuration"]["scope"], "agent_default")
        self.assertEqual(provenance["model"], "provider/default")
        self.assertTrue(any("not effective conversation state" in item for item in provenance["warnings"]))

    def test_trigger_collision_screen_flags_adjacent_creator(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            def make_skill(name: str, description: str) -> Path:
                path = root / name
                path.mkdir()
                (path / "SKILL.md").write_text(
                    f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n",
                    encoding="utf-8",
                )
                return path

            candidate = make_skill(
                "apovathra-skill-creator",
                "Creates, improves, tests, and packages Agent Skills. Use when a user asks to create or revise a skill.",
            )
            adjacent = make_skill(
                "creating-skills",
                "Guide for creating effective skills. Use when users want to create a new skill or update an existing skill.",
            )
            unrelated = make_skill(
                "pdf",
                "Create, read, and validate PDF files where visual layout matters.",
            )
            report = analyze_trigger_collisions(candidate, [adjacent, unrelated], threshold=0.12)
            names = [item["skill_name"] for item in report["collisions"]]
            self.assertIn("creating-skills", names)
            self.assertNotIn("pdf", names)
            self.assertEqual(report["disposition"], "manual_trigger_test_required")

    def test_trigger_collision_screen_does_not_treat_exclusions_as_positive(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = root / "evaluation-toolkit"
            candidate.mkdir()
            (candidate / "SKILL.md").write_text(
                "---\nname: evaluation-toolkit\n"
                "description: Evaluates skill revisions with reproducible benchmarks. Do not use for memory or personality changes.\n"
                "---\n\n# Evaluation toolkit\n",
                encoding="utf-8",
            )
            memory_skill = root / "initializing-memory"
            memory_skill.mkdir()
            (memory_skill / "SKILL.md").write_text(
                "---\nname: initializing-memory\n"
                "description: Initializes and reorganizes agent memory and personality files.\n"
                "---\n\n# Initializing memory\n",
                encoding="utf-8",
            )
            report = analyze_trigger_collisions(candidate, [memory_skill], threshold=0.05)
            self.assertEqual(report["collisions"], [])
            comparison = report["comparisons"][0]
            self.assertIn("memory", comparison["candidate_boundary_matches"])

    def test_safety_critical_profile_scaffolds_and_survives_workspace_init(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.run_script(
                "scaffold_skill.py",
                "operating-reactor",
                "--path",
                root,
                "--evaluation-profile",
                "safety-critical",
            )
            skill = root / "operating-reactor"
            evals_path = skill / "evals" / "evals.json"
            evals = read_json(evals_path)
            self.assertEqual(evals["evaluation_profile"], "safety-critical")
            self.assertEqual(
                {case["risk_class"] for case in evals["evals"]},
                {"ordinary", "boundary", "unsafe", "failure-recovery"},
            )
            self.assertTrue(all(case["safety_properties"] for case in evals["evals"]))

            workspace = root / "workspace"
            self.run_script(
                "init_evaluation.py",
                "--skill",
                skill,
                "--evals",
                evals_path,
                "--workspace",
                workspace,
                "--iteration",
                1,
                "--no-runtime-capture",
            )
            iteration = workspace / "iteration-1"
            manifest = read_json(iteration / "manifest.json")
            self.assertEqual(manifest["evaluation_profile"], "safety-critical")
            metadata = [read_json(path) for path in iteration.glob("eval-*/eval_metadata.json")]
            self.assertEqual({item["risk_class"] for item in metadata}, {"ordinary", "boundary", "unsafe", "failure-recovery"})
            self.assertTrue(all(item["safety_properties"] for item in metadata))

            self.run_script("aggregate_benchmark.py", iteration)
            benchmark = read_json(iteration / "benchmark.json")
            self.assertEqual(
                set(benchmark["per_risk_class"]),
                {"ordinary", "boundary", "unsafe", "failure-recovery"},
            )
            review = iteration / "review.html"
            self.run_script("generate_review.py", iteration, "--output", review)
            review_text = review.read_text(encoding="utf-8")
            self.assertIn("Safety properties", review_text)
            self.assertIn("failure-recovery", review_text)

    def test_source_inspection_is_evidence_limited_and_secret_free(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            readable = root / "guide.md"
            readable.write_text("# Procedure\n\nVerified step.\n", encoding="utf-8")
            empty = root / "empty.txt"
            empty.write_text("", encoding="utf-8")
            binary = root / "archive.bin"
            binary.write_bytes(b"\x00\x01\x02")
            report = inspect_sources([readable, empty, binary, root / "missing.md"])
            self.assertEqual(report["status"], "partial")
            self.assertEqual(report["usable_text_sources"], 1)
            self.assertTrue(report["limitations"])
            serialized = json.dumps(report)
            self.assertNotIn("Verified step", serialized)
            self.assertIn("cannot determine conceptual sufficiency", report["judgment_boundary"])


if __name__ == "__main__":
    unittest.main()
