# Letta runtime provenance

Capture enough state to reproduce a run without copying secrets, private
memory contents, or compiled prompts.

## Safe fields

Record when available:

- agent and conversation identifiers;
- model handle;
- reasoning setting;
- temperature and output limit;
- effective context window;
- compaction mode and retention percentage;
- tool names or toolset identifier;
- Letta Code version;
- operating system and architecture;
- memory repository commit hash and dirty status;
- skill content hash;
- task and fixture hashes.

`init_evaluation.py` captures these fields automatically when it can do so
without guessing:

- It inspects the running process ancestry for the active
  `@letta-ai/letta-code` package and records that package's version and path.
- It records the first `letta` CLI on `PATH` separately. If the versions
  differ, the manifest warns rather than treating the CLI as authoritative.
- When `LETTA_BASE_URL`, `LETTA_API_KEY`, and `AGENT_ID` are present, it sends a
  read-only GET to that exact agent ID.
- It fetches conversation state only for an explicit global `conv-...` ID and
  verifies that the response belongs to the current agent. Aliases such as
  `default` fall back to agent defaults with a warning.
- It writes only allowlisted model, reasoning, verbosity, temperature, output,
  context, parallel-tool, and compaction fields.

The same capture can be inspected independently:

```bash
python3 scripts/runtime_provenance.py --output runtime-provenance.json
```

Use `--no-server` to record process and CLI versions without reading model
configuration.

It does not invoke `letta model get` for automatic capture. A shadowed or stale
CLI can resolve a different agent or backend even when its output looks
plausible.

Do not record:

- API keys or secret values;
- full environment dumps;
- credentials embedded in URLs;
- another agent's private conversations;
- compiled system prompts unless the user explicitly authorizes publication.

Environment overlays are recursively redacted for secret-shaped keys before
they are written. This is defense in depth, not permission to put credentials
in provenance files; inspect overlays before use.

## Read before changing

Use the live configuration surface rather than recalling settings. Model
selection can reset effort, verbosity, context, temperature, or output limits.
Read back the effective configuration after every change.

## Scope

Distinguish agent defaults from conversation overrides. Record which scope the
run used. Do not infer one from the other.

If exact conversation state is unavailable, mark the capture as
`agent_default`; do not relabel it as the effective conversation configuration.
Use a reviewed `--environment-json` overlay for missing safe fields, or disable
the server read with `--no-runtime-capture` and document the limitation.

## Multi-agent runs

Launching agents or workflows can incur cost and expose task inputs to another
conversation. Obtain explicit user consent, identify the intended scope, and
include that fact in the run manifest. Do not use private conversational
history as benchmark input without express permission.
