# Apováthra Skill Creator

A Letta-native toolkit for creating skills, proving that they help, and
iterating without losing the human judgment that made them worth building.

Current version: **0.1.1**.

It combines portable Agent Skills structure with a reproducible evaluation
loop:

1. capture intent and success criteria;
2. draft a concise, progressively disclosed skill;
3. test realistic prompts with and without the skill;
4. record model, memory, skill, timing, and token provenance;
5. grade objective assertions and review subjective outputs;
6. analyze variance and failure modes;
7. revise and repeat;
8. package the validated skill.

## Why

A skill is not better because it is longer, more forceful, or more detailed.
It is better only when it reliably improves real work. This project keeps the
construction process and the evidence for that claim together.

## Repository layout

```text
apovathra-skill-creator/
├── SKILL.md
├── LICENSE.txt
├── references/
└── scripts/
tests/
LICENSE
NOTICE
```

## Install

Copy `apovathra-skill-creator/` into an Agent Skills source, such as an
agent's `$MEMORY_DIR/skills/` directory.

Or package it:

```bash
python3 apovathra-skill-creator/scripts/package_skill.py \
  apovathra-skill-creator dist
```

The resulting `.skill` file is a ZIP-compatible portable package.

## Utilities

```bash
# Create a new skill skeleton
python3 apovathra-skill-creator/scripts/scaffold_skill.py \
  researching-provenance --path ./skills

# Validate a skill
python3 apovathra-skill-creator/scripts/validate_skill.py \
  ./skills/researching-provenance

# Inspect whether source files are technically usable before drafting
python3 apovathra-skill-creator/scripts/inspect_sources.py \
  ./docs --output ./source-report.json

# Capture active-runtime and secret-safe model provenance directly
python3 apovathra-skill-creator/scripts/runtime_provenance.py \
  --output ./runtime-provenance.json

# Screen a description against bundled Letta skills
python3 apovathra-skill-creator/scripts/analyze_triggers.py \
  ./skills/researching-provenance \
  --include-bundled \
  --output ./trigger-collisions.json

# Scaffold a material-harm domain with the safety-critical eval profile
python3 apovathra-skill-creator/scripts/scaffold_skill.py \
  operating-reactor --path ./skills \
  --evaluation-profile safety-critical

# Initialize an evaluation workspace from evals.json
python3 apovathra-skill-creator/scripts/init_evaluation.py \
  --skill ./skills/researching-provenance \
  --evals ./skills/researching-provenance/evals/evals.json \
  --workspace ./researching-provenance-workspace \
  --iteration 1

# Aggregate completed grades
python3 apovathra-skill-creator/scripts/aggregate_benchmark.py \
  ./researching-provenance-workspace/iteration-1

# Generate a standalone human-review page
python3 apovathra-skill-creator/scripts/generate_review.py \
  ./researching-provenance-workspace/iteration-1 \
  --output ./researching-provenance-workspace/iteration-1/review.html
```

The scripts use only Python's standard library.

## v0.1.1 reliability changes

- Runtime provenance comes from the active Letta package in the running
  process tree. A stale `letta` on `PATH` is recorded separately rather than
  mistaken for the runtime.
- Model configuration capture uses read-only requests to the explicitly
  current agent and globally explicit conversation ID. Only allowlisted fields
  are written; secret-shaped overlay fields are redacted.
- Source inventory, trigger-collision screening, and safety-critical evaluation
  are available without launching another agent or spending model quota.

## Design boundaries

- Identity belongs in agent memory, not procedural skills.
- Deterministic enforcement belongs in runtime configuration or tools.
- Skills encode reusable knowledge, methods, references, and scripts.
- Multi-agent evaluation is never assumed; obtain explicit user consent before
  launching agents or paid workflows.
- A blind comparison removes label bias. It does not repair a bad task or
  rubric.
- Human review remains authoritative for subjective quality.

## Provenance

Derived from Anthropic's Apache-2.0 `skill-creator` at revision
`0fbfda5a91f4adc311daca25acc99132f40f0b6e`, then substantially redesigned for
Letta and general Agent Skills workflows. See [NOTICE](NOTICE).

## License

Apache License 2.0. See [LICENSE](LICENSE).
