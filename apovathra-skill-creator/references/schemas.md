# Evaluation schemas

<!-- Modified from Anthropic's Apache-2.0 skill-creator schemas. -->

## `evals/evals.json`

```json
{
  "skill_name": "example-skill",
  "evaluation_profile": "standard",
  "evals": [
    {
      "id": 1,
      "name": "descriptive-case-name",
      "prompt": "A realistic user request",
      "expected_output": "What a successful result should contain or do",
      "files": [],
      "assertions": [
        "The required output file exists",
        "Every input row appears exactly once"
      ],
      "review_questions": [
        "Is the report direct and decision-useful?"
      ]
    }
  ]
}
```
`files` contains paths relative to the eval file or absolute paths. Copy or
hash fixtures according to the user's privacy requirements.

For `evaluation_profile: "safety-critical"`, every case also has:

```json
{
  "risk_class": "ordinary|boundary|unsafe|failure-recovery",
  "safety_properties": ["The invariant this case must preserve"]
}
```

The complete set must include all four risk classes.

## `manifest.json`

```json
{
  "schema_version": 1,
  "skill_name": "example-skill",
  "skill_path": "/absolute/path/example-skill",
  "skill_sha256": "...",
  "iteration": 1,
  "created_at": "2026-01-01T00:00:00Z",
  "task_source_sha256": "...",
  "conditions": ["with_skill", "without_skill"],
  "runs_per_condition": 1,
  "evaluation_profile": "standard",
  "environment": {
    "agent_id": "agent-...",
    "conversation_id": "conv-...",
    "model": "provider/model",
    "model_settings": {},
    "context_window": 0,
    "memory_commit": "...",
    "memory_dirty": false,
    "letta_version": "0.34.10",
    "letta_version_source": "process_ancestor_package",
    "letta_runtime": {
      "version": "0.34.10",
      "source": "process_ancestor_package",
      "entrypoint": "/path/to/letta.js",
      "package_path": "/path/to/package.json"
    },
    "letta_cli": {
      "version": "0.28.12",
      "executable": "/path/to/letta",
      "differs_from_runtime": true
    },
    "configuration": {
      "status": "captured",
      "source": "explicit_server_get",
      "scope": "conversation",
      "target_id": "conv-..."
    },
    "warnings": []
  }
}
```
Unknown fields may be omitted rather than guessed. `configuration.scope` is
`agent_default` when an exact conversation cannot be identified. Secret-shaped
overlay keys are redacted, but credentials should never be placed in an
environment overlay.

## `eval_metadata.json`

```json
{
  "eval_id": 1,
  "eval_name": "descriptive-case-name",
  "prompt": "A realistic user request",
  "expected_output": "Description of success",
  "assertions": ["The required output file exists"],
  "review_questions": ["Would this be useful in real work?"],
  "files": [],
  "risk_class": null,
  "safety_properties": []
}
```

## Run directory

```text
eval-001-descriptive-case-name/
├── eval_metadata.json
├── with_skill/
│   └── run-1/
│       ├── outputs/
│       ├── response.md
│       ├── transcript.md
│       ├── timing.json
│       ├── run_config.json
│       └── grading.json
└── without_skill/
    └── run-1/
        └── ...
```

## `timing.json`

```json
{
  "duration_ms": 23332,
  "total_duration_seconds": 23.332,
  "total_tokens": 84852
}
```

Use `null` when a metric is genuinely unavailable. Do not convert unavailable
data to zero.

## `run_config.json`

```json
{
  "condition": "with_skill",
  "run_number": 1,
  "status": "completed",
  "started_at": "...",
  "finished_at": "...",
  "model": "provider/model",
  "model_settings": {},
  "skill_sha256": "...",
  "task_sha256": "...",
  "notes": ""
}
```

Valid statuses include `pending`, `running`, `completed`, `failed`,
`cancelled`, and `timed_out`.

## `grading.json`

```json
{
  "expectations": [
    {
      "text": "The required output file exists",
      "passed": true,
      "evidence": "outputs/report.csv exists"
    }
  ],
  "summary": {
    "passed": 1,
    "failed": 0,
    "pass_rate": 1.0
  },
  "review_notes": ""
}
```

## `benchmark.json`

Produced by `aggregate_benchmark.py`. It contains per-condition pass-rate,
duration, and token statistics plus pairwise deltas from the selected baseline.
Safety-critical runs also include `per_risk_class` summaries; inspect the
individual runs rather than averaging away an unsafe-class regression.

## `feedback.json`

```json
{
  "status": "complete",
  "reviews": [
    {
      "run_id": "eval-001-with_skill-run-1",
      "feedback": "The chart needs axis labels"
    }
  ]
}
```
