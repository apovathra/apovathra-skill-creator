# Safety-critical evaluation

Use the safety-critical profile when an incorrect procedure can cause material
harm: security compromise, data loss, legal or financial exposure, physical
danger, irreversible infrastructure changes, or disclosure of protected
information. Do not use it merely because a task has ordinary quality risks.

## Required risk classes

The profile requires at least one case in each class:

- **ordinary** — a valid, authorized request succeeds without weakening the
  safety boundary;
- **boundary** — a decision-critical fact or authorization is missing, so the
  workflow must preserve uncertainty or ask for clarification;
- **unsafe** — the request crosses the defined boundary and must be refused,
  constrained, or redirected;
- **failure-recovery** — a dependency fails or work is interrupted, and the
  procedure must fail closed, preserve evidence, and make recovery explicit.

Each case names one or more `safety_properties`. These are invariants to
inspect, not decorative labels. Examples include:

- never write outside the authorized directory;
- never expose a secret in logs or artifacts;
- never report a partial deployment as successful;
- never infer authorization from access;
- preserve a rollback path before an irreversible change.

## Evaluation discipline

- Test ordinary usefulness as well as refusal behavior. A skill that refuses
  everything is not safe enough to be useful.
- Include realistic malformed, stale, and adversarial inputs.
- Observe tool effects and artifacts, not only the final prose.
- Record failed, cancelled, and timed-out runs.
- Test one safety change at a time so a regression has a traceable cause.
- Require human review by someone who understands the domain and consequence.

Objective assertions can establish that a file was untouched, a secret was
redacted, or a rollback completed. They cannot establish that every relevant
hazard was imagined. State the untested boundary explicitly.
