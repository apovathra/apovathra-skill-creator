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

Do not record:

- API keys or secret values;
- full environment dumps;
- credentials embedded in URLs;
- another agent's private conversations;
- compiled system prompts unless the user explicitly authorizes publication.

## Read before changing

Use the live configuration surface rather than recalling settings. Model
selection can reset effort, verbosity, context, temperature, or output limits.
Read back the effective configuration after every change.

## Scope

Distinguish agent defaults from conversation overrides. Record which scope the
run used. Do not infer one from the other.

## Multi-agent runs

Launching agents or workflows can incur cost and expose task inputs to another
conversation. Obtain explicit user consent, identify the intended scope, and
include that fact in the run manifest. Do not use private conversational
history as benchmark input without express permission.
