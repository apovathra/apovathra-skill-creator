#!/usr/bin/env python3
"""Generate a standalone HTML page for qualitative skill-run review.

Derived from Anthropic's Apache-2.0 eval viewer and substantially rewritten as
a dependency-free static report for Letta and general Agent Skills workflows.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any

from skill_utils import read_json


TEXT_SUFFIXES = {".md", ".txt", ".json", ".csv", ".yaml", ".yml", ".log"}


def text_file(path: Path, limit: int = 200_000) -> str | None:
    if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES or path.stat().st_size > limit:
        return None
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def collect(iteration: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for eval_path in sorted(iteration.glob("eval-*")):
        metadata_path = eval_path / "eval_metadata.json"
        if not metadata_path.exists():
            continue
        metadata = read_json(metadata_path)
        for condition_path in sorted(path for path in eval_path.iterdir() if path.is_dir()):
            for run_path in sorted(condition_path.glob("run-*")):
                run_id = f"{eval_path.name}-{condition_path.name}-{run_path.name}"
                outputs: list[dict[str, str | None]] = []
                output_dir = run_path / "outputs"
                if output_dir.exists():
                    for output in sorted(path for path in output_dir.rglob("*") if path.is_file()):
                        outputs.append({"path": str(output.relative_to(run_path)), "text": text_file(output)})
                response_path = run_path / "response.md"
                items.append(
                    {
                        "run_id": run_id,
                        "eval_name": metadata.get("eval_name", eval_path.name),
                        "prompt": metadata.get("prompt", ""),
                        "expected_output": metadata.get("expected_output", ""),
                        "review_questions": metadata.get("review_questions", []),
                        "risk_class": metadata.get("risk_class"),
                        "safety_properties": metadata.get("safety_properties", []),
                        "condition": condition_path.name,
                        "run": run_path.name,
                        "response": text_file(response_path) or "",
                        "outputs": outputs,
                        "grading": read_json(run_path / "grading.json") if (run_path / "grading.json").exists() else None,
                        "timing": read_json(run_path / "timing.json") if (run_path / "timing.json").exists() else None,
                    }
                )
    return items


def render_pre(value: Any) -> str:
    if isinstance(value, str):
        text = value
    else:
        text = json.dumps(value, indent=2, ensure_ascii=False)
    return f"<pre>{html.escape(text)}</pre>"


def render_item(item: dict[str, Any], index: int) -> str:
    output_blocks = []
    for output in item["outputs"]:
        body = render_pre(output["text"]) if output["text"] is not None else "<p class='muted'>Binary or large file; inspect it from the workspace.</p>"
        output_blocks.append(f"<details><summary>{html.escape(output['path'])}</summary>{body}</details>")
    questions = "".join(f"<li>{html.escape(str(question))}</li>" for question in item["review_questions"])
    safety_properties = "".join(
        f"<li>{html.escape(str(value))}</li>" for value in item["safety_properties"]
    )
    risk = (
        f" <span class=\"pill risk\">{html.escape(str(item['risk_class']))}</span>"
        if item["risk_class"]
        else ""
    )
    return f"""
    <article class="run" data-index="{index}">
      <header><span class="pill">{html.escape(item['condition'])}</span>{risk} <strong>{html.escape(item['eval_name'])}</strong> · {html.escape(item['run'])}</header>
      <h3>Prompt</h3>{render_pre(item['prompt'])}
      <h3>Expected result</h3>{render_pre(item['expected_output'])}
      <h3>Response</h3>{render_pre(item['response']) if item['response'] else '<p class="muted">No response.md recorded.</p>'}
      <h3>Artifacts</h3>{''.join(output_blocks) if output_blocks else '<p class="muted">No artifacts recorded.</p>'}
      <details><summary>Formal grading</summary>{render_pre(item['grading']) if item['grading'] is not None else '<p class="muted">No grading.json recorded.</p>'}</details>
      <details><summary>Timing and tokens</summary>{render_pre(item['timing']) if item['timing'] is not None else '<p class="muted">No timing.json recorded.</p>'}</details>
      {f'<h3>Safety properties</h3><ul>{safety_properties}</ul>' if safety_properties else ''}
      {f'<h3>Review questions</h3><ul>{questions}</ul>' if questions else ''}
      <label for="feedback-{index}">Feedback</label>
      <textarea id="feedback-{index}" data-run-id="{html.escape(item['run_id'])}" rows="6" placeholder="What worked, what failed, and what should change?"></textarea>
    </article>
    """


def document(items: list[dict[str, Any]], benchmark: dict[str, Any] | None) -> str:
    cards = "\n".join(render_item(item, index) for index, item in enumerate(items))
    benchmark_block = render_pre(benchmark) if benchmark else "<p class='muted'>Run aggregate_benchmark.py to add quantitative results.</p>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Skill evaluation review</title>
<style>
:root{{--bg:#111318;--panel:#1b1f27;--text:#edf0f7;--muted:#9ca6b7;--line:#343b49;--accent:#9ec5ff}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,sans-serif}}
main{{max-width:980px;margin:auto;padding:32px 20px 80px}} h1,h2,h3{{line-height:1.2}} .muted{{color:var(--muted)}}
.run,.benchmark{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:22px;margin:20px 0}}
.pill{{display:inline-block;background:#28354a;color:var(--accent);padding:2px 9px;border-radius:999px;font-size:13px}} .pill.risk{{background:#493229;color:#ffd2bc}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#0d0f14;border:1px solid var(--line);border-radius:8px;padding:14px}}
details{{margin:12px 0}} summary{{cursor:pointer}} textarea{{width:100%;margin-top:6px;background:#0d0f14;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:12px}}
button{{background:var(--accent);color:#10141b;border:0;border-radius:8px;padding:11px 16px;font-weight:700;cursor:pointer}}
</style></head><body><main>
<h1>Skill evaluation review</h1>
<p class="muted">Review artifacts before changing the skill. Feedback is stored locally in this browser until exported.</p>
<section class="benchmark"><h2>Benchmark</h2>{benchmark_block}</section>
{cards if cards else '<p>No completed run directories were found.</p>'}
<button id="export">Export feedback.json</button>
<script>
const areas=[...document.querySelectorAll('textarea[data-run-id]')];
for(const area of areas){{const key='skill-review:'+area.dataset.runId;area.value=localStorage.getItem(key)||'';area.addEventListener('input',()=>localStorage.setItem(key,area.value));}}
document.getElementById('export').addEventListener('click',()=>{{
 const data={{status:'complete',reviews:areas.map(a=>({{run_id:a.dataset.runId,feedback:a.value}}))}};
 const blob=new Blob([JSON.stringify(data,null,2)+'\\n'],{{type:'application/json'}});
 const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download='feedback.json';link.click();URL.revokeObjectURL(link.href);
}});
</script></main></body></html>"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iteration", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    iteration = args.iteration.expanduser().resolve()
    output = args.output.expanduser().resolve()
    items = collect(iteration)
    benchmark_path = iteration / "benchmark.json"
    benchmark = read_json(benchmark_path) if benchmark_path.exists() else None
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document(items, benchmark), encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
