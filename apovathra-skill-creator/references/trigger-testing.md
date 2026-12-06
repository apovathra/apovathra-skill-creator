# Trigger testing

Task quality and trigger quality are separate. Test both.

## Build the set

Create roughly equal positive and negative cases.

Positive cases should vary:

- formal and casual wording;
- explicit and implicit need;
- short and detailed requests;
- misspellings or abbreviations;
- uncommon but legitimate uses;
- overlap with adjacent skills where this skill should win.

Negative cases should be near misses, not irrelevant prompts:

- shared keywords but a different intended task;
- requests another skill should handle;
- simple work that does not need the procedural skill;
- ambiguous phrasing where triggering would impose unnecessary workflow.

Before model-driven trials, run the deterministic collision screen:

```bash
python3 scripts/analyze_triggers.py /path/to/skill \
  --include-bundled --output trigger-collisions.json
```

Add one or more `--skills-root` values to compare project, agent, or global
skill sources. The report normalizes description terms and ranks overlap. It is
useful for finding adjacent skills that belong in the near-miss set; it does
not predict actual selection behavior.

## Avoid leakage

Do not reveal `should_trigger` to the selector. Keep a held-out set that is not
used to rewrite the description. Run multiple trials if selection is
stochastic.

## Metrics

Report:

- true positives;
- false positives;
- true negatives;
- false negatives;
- precision and recall;
- individual disagreements and their wording.

Optimize the description for the user's actual cost of errors. A high-friction
skill should prioritize precision; an essential safety or format skill may
prioritize recall.

## Description revision

The frontmatter description should say what the skill does and when it should
load. Add concrete triggering contexts and disambiguating near misses. Do not
stuff it with every benchmark phrase or make it so broad that it triggers on
ordinary conversation.

When two skills overlap legitimately, define the boundary rather than trying
to erase every shared word. Test prompts where each skill should win and where
neither should load. Keep a held-out set for the final measurement.
