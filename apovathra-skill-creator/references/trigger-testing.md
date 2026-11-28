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
