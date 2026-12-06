# Source assessment

Source readability is not source sufficiency. A file can be valid UTF-8 and
still be obsolete, contradictory, unauthoritative, or too narrow to support a
trustworthy procedure.

## Technical inventory

Run `scripts/inspect_sources.py` to record paths, sizes, hashes, and basic
readability without copying source contents into the report. Treat its status
as an ingestion check only:

- `available` — every supplied file is readable UTF-8 text;
- `partial` — at least one text source is usable, but other inputs are missing
  or need a dedicated reader;
- `unsupported` — no supplied source can be inspected as text.

Use the appropriate document, spreadsheet, PDF, image, audio, or browser tool
for formats that need a dedicated reader. Do not convert an unsupported format
into evidence by guessing from its filename.

## Conceptual support

After reading the usable material, classify it:

- **Sufficient:** the sources support the intended scope, inputs, decision
  points, outputs, important failures, and quality checks. Relevant conflicts
  have been resolved or preserved as explicit alternatives.
- **Partial:** some procedure is supported, but important cases, constraints,
  or authorities are missing. Narrow the skill to what the evidence supports.
- **Contradictory:** sources disagree on behavior that changes the workflow.
  Preserve the conflict and ask for an authority or decision; do not silently
  choose the convenient version.
- **Unavailable:** no usable evidence supports the requested procedure. Stop
  drafting procedural claims.

Popularity, repetition, polished prose, and confident language do not make a
source authoritative. Record dates, versions, jurisdictions, ownership, and
scope when those facts change which instruction is correct.

## Diagnostic response

When support is not sufficient, report:

1. **Supported:** claims or steps the current evidence can justify.
2. **Unsupported:** requested behavior the evidence does not establish.
3. **Conflicts:** incompatible claims and where each came from.
4. **Consequence:** why encoding the gap would make the skill unreliable.
5. **Smallest unblocker:** the exact missing document, decision, example, or
   authority needed next.

Do not pad the diagnosis into a speculative draft. A narrow honest skill is
better than a comprehensive fictional one.
