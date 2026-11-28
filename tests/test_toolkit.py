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

from skill_utils import hash_skill, read_json, write_json  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
