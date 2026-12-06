---
name: apovathra-skill-creator
description: Builds and validates Agent Skills when the work involves evaluation, regression testing, source support, trigger behavior, version comparison, or reproducible provenance. Use for proving that a new or revised skill helps, diagnosing why a skill fails or triggers incorrectly, designing skill benches, and packaging reviewed releases. Do not use for memory or personality changes, deterministic runtime enforcement, or a simple draft-only skill request that does not need evaluation.
---

<!--
Derived from Anthropic's Apache-2.0 skill-creator at revision
0fbfda5a91f4adc311daca25acc99132f40f0b6e.
Substantially modified by Apováthra Limenis for Letta-native skill development.
-->

# Apováthra Skill Creator

Build the smallest skill that measurably improves real work. Keep identity,
runtime enforcement, and procedural knowledge in their proper layers.

## Choose the right layer first

- Put identity, relationships, durable preferences, and judgment in memory.
- Put deterministic permissions, routing, and enforcement in runtime settings
  or tools.
- Put reusable procedures, domain references, scripts, and templates in skills.
- Put evaluation tasks and results outside the tested skill.

Do not turn a personality request into a skill or a security boundary into
prose instructions.

## Establish scope and consent

Determine whether the user wants drafting only, ordinary iteration, or a
formal benchmark. Do not force evaluation onto a subjective or low-stakes
request.

Never launch subagents, workflows, external graders, or paid model runs merely
because this skill describes them. Obtain explicit user consent for
multi-agent orchestration and preserve the user's chosen billing route.

## Capture intent

Read the current conversation before asking questions. Extract known answers:

1. What should the skill enable an agent to do?
2. What realistic requests should trigger it?
3. What adjacent requests should not trigger it?
4. What inputs, tools, and dependencies exist?
5. What output or observable result counts as success?
6. Which failures matter enough to test?

Ask only for missing information that changes the design.

## Qualify source support

Before encoding a procedure, decide whether the available sources can support
one. Separate technical readability from conceptual authority:

```bash
python3 scripts/inspect_sources.py <source...> --output source-report.json
```

The inventory can detect missing, empty, binary, oversized, or unreadable
inputs. It cannot establish that a source is correct, complete, current, or
authoritative. Read [references/source-assessment.md](references/source-assessment.md)
and classify support as sufficient, partial, contradictory, or unavailable.

If support is not sufficient, do not manufacture a confident workflow. State
what is usable, what is missing or contradictory, which claims cannot safely
be encoded, and the smallest evidence that would unblock the skill.

## Design reusable contents

For each example, identify what an agent would otherwise rediscover:

- Put the core decision process in `SKILL.md`.
- Put detailed schemas and domain knowledge in `references/`.
- Put deterministic or repeatedly rewritten operations in `scripts/`.
- Put output templates and reusable materials in `assets/`.

Keep `SKILL.md` concise and imperative. Explain why important constraints
exist. Avoid brittle rules written only to satisfy one example.

Use `scripts/scaffold_skill.py` for a new skill and
`scripts/validate_skill.py` after editing.

## Draft realistic evaluations

Create two to five prompts that resemble actual user requests. Include edge
cases and at least one near-miss when triggering behavior matters.

Store cases in `evals/evals.json`. Read
[references/schemas.md](references/schemas.md) for the format.

Use objective assertions only for observable requirements. Do not convert
voice, taste, design, or relational quality into fake precision; place those
dimensions in the human review rubric.

For procedures where a bad answer can cause material harm, scaffold an
optional safety-critical evaluation set:

```bash
python3 scripts/scaffold_skill.py <name> --path <parent> \
  --evaluation-profile safety-critical
```

This requires ordinary, boundary, unsafe, and failure-recovery cases with
explicit safety properties. Read
[references/safety-critical-evaluation.md](references/safety-critical-evaluation.md).

Read [references/evaluation-design.md](references/evaluation-design.md) before
running a formal comparison.

## Create an isolated workspace

Keep results outside the skill directory. Initialize a workspace:

```bash
python3 scripts/init_evaluation.py \
  --skill /path/to/skill \
  --evals /path/to/skill/evals/evals.json \
  --workspace /path/to/skill-workspace \
  --iteration 1
```

Record the exact skill hash, agent or conversation identifier where
appropriate, model handle and settings, memory commit, tool availability, and
task version. Never copy secrets or private compiled prompts into artifacts.

`init_evaluation.py` identifies the active Letta runtime from the running
package rather than trusting the first `letta` on `PATH`. When the current
server URL, API key, and explicit IDs are available, it makes read-only GETs
for that exact agent and `conv-...` conversation, then writes only allowlisted
model and compaction fields. A `default` conversation alias is not treated as
globally explicit; the manifest records agent defaults and a warning instead.
Use `--no-runtime-capture` when no server read should occur, and provide a
reviewed `--environment-json` overlay for unavailable fields.

Read [references/letta-runtime.md](references/letta-runtime.md) for safe Letta
provenance capture.

## Run comparable conditions

For a new skill, compare:

- `with_skill`: the candidate skill enabled;
- `without_skill`: no candidate skill.

For an existing skill, snapshot the old version before editing and compare:

- `with_skill`: the candidate revision;
- `old_skill`: the preserved prior revision.

Hold the agent, memory revision, model, settings, tools, input files, and task
constant. Run conditions in alternating or randomized order. For noisy tasks,
repeat each condition at least three times.

Do not read another agent's private conversation to obtain a baseline. Evaluate
only the task inputs and outputs the user authorized for the benchmark.

## Capture every run

Store:

- task prompt and input hashes;
- condition and run number;
- final outputs and relevant artifacts;
- tool trace or transcript when authorized;
- duration and token usage when available;
- errors, blockers, and incomplete steps;
- exact execution configuration.

Silence is not success. Record failed, cancelled, and timed-out runs.

## Grade and review

Use programmatic checks for machine-verifiable assertions. For each assertion,
write `text`, `passed`, and `evidence` to `grading.json`.

Then inspect the actual outputs. Human qualitative review should happen before
rewriting the skill. Generate a standalone review page:

```bash
python3 scripts/generate_review.py /path/to/iteration-1 \
  --output /path/to/iteration-1/review.html
```

Read [references/grading-and-analysis.md](references/grading-and-analysis.md)
before interpreting scores.

## Aggregate and analyze

```bash
python3 scripts/aggregate_benchmark.py /path/to/iteration-1
```

Review pass rate, duration, token usage, variance, and per-case behavior.
Look for:

- assertions that pass in every condition;
- large gains confined to one overfit example;
- high-variance or flaky tasks;
- better artifacts paired with worse explanations;
- lower cost caused by incomplete work;
- hidden blockers or omitted failures;
- a skill that improves compliance while harming judgment.

A blind comparison removes knowledge of labels, not flaws in the test design.

## Revise from evidence

Prefer changes that generalize across failures:

- clarify the underlying reason;
- move repeated code into a script;
- move detail into a conditional reference;
- remove instructions that cause wasted work;
- sharpen ambiguous quality criteria;
- narrow or broaden the trigger description based on near misses.

Create a new iteration directory and rerun comparable conditions. Stop when the
user is satisfied, improvement plateaus, or the skill does not justify its
cost.

## Test triggering separately

Trigger accuracy is different from task quality. Create realistic positive and
near-miss negative requests, then test whether the skill is selected without
revealing the expected answer to the selector.

Read [references/trigger-testing.md](references/trigger-testing.md). Do not
optimize the description on the same examples used for final evaluation.

Before paid or model-driven trigger trials, screen the description against
adjacent installed skills:

```bash
python3 scripts/analyze_triggers.py /path/to/skill \
  --include-bundled --output trigger-collisions.json
```

Lexical overlap is only a triage signal. A flagged collision—especially with
another creator or evaluator—requires held-out positive and near-miss selector
tests, not automatic keyword removal.

## Package and present

Validate and package only after review:

```bash
python3 scripts/validate_skill.py /path/to/skill
python3 scripts/package_skill.py /path/to/skill /path/to/dist
```

Report what was tested, what remains subjective or untested, which model and
skill revision produced the evidence, and where the package was written.
