# Grading and analysis

<!-- Modified derivative guidance; see repository NOTICE. -->

## Objective assertions

An assertion should name one observable requirement and provide reproducible
evidence. Prefer programmatic checks for files, schemas, exact fields, command
exit status, and deterministic calculations.

Use this shape:

```json
{
  "text": "The output CSV contains the required account_id column",
  "passed": true,
  "evidence": "Header row: account_id,name,balance"
}
```

Do not infer success from the final prose if the required artifact exists on
disk and can be checked directly.

## Subjective review

Keep subjective dimensions as review questions:

- What is missing?
- What feels generic or overfit?
- Did the skill improve judgment or merely enforce format?
- Did the result preserve uncertainty and disclose blockers?
- Would the user choose this output in real work?

Do not translate these into arbitrary percentages unless a validated rubric
exists.

## Analyst pass

After aggregation, inspect individual runs for:

- assertions that never distinguish conditions;
- regressions hidden by the average;
- high variance between repeated runs;
- token savings caused by skipped steps;
- extra tool use without quality gain;
- correct artifacts paired with misleading summaries;
- copied benchmark language that signals overfitting;
- missing or suppressed errors.

State uncertainty plainly. A benchmark is evidence about the tested cases, not
a universal ranking.
