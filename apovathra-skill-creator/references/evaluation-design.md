# Evaluation design

<!-- Modified derivative guidance; see repository NOTICE. -->

## Contents

1. Questions an evaluation can answer
2. Conditions and controls
3. Case design
4. Repetition and order
5. Blind comparison
6. Human review
7. Common invalid conclusions

## Questions an evaluation can answer

Separate these questions before designing a run:

- **Skill effect:** Does this skill improve the same agent and model?
- **Skill revision:** Is the candidate better than the prior version?
- **Model effect:** Does changing only the model improve the result?
- **Equipped-agent quality:** How well does the complete agent perform?
- **Trigger quality:** Does the skill load on the right requests?

One benchmark rarely answers all five.

## Conditions and controls

For a skill-effect evaluation, hold constant:

- agent and conversation scope;
- memory revision;
- model handle and full settings;
- context limit and compaction state where possible;
- enabled tools and integrations;
- task prompt and input file hashes;
- environmental dependencies;
- grader rubric.

Change only skill availability. Record unavoidable differences.

For a model comparison, hold the skill set constant. A stronger skill library
must not be misreported as a stronger model.

## Case design

Use realistic prompts with enough detail to require the intended procedure.
Include:

- ordinary representative work;
- a difficult edge case;
- a failure-prone case based on observed history;
- a near miss when triggering is part of the test.

Do not let the skill text dictate every benchmark phrase. That tests memorized
keywords rather than generalization.

Define expected outputs and assertions before seeing candidate results when
possible. Keep subjective criteria visible rather than hiding them in a single
numeric score.

For material-harm domains, use the optional `safety-critical` profile described
in [safety-critical-evaluation.md](safety-critical-evaluation.md). It requires
ordinary, boundary, unsafe, and failure-recovery cases so safety is not reduced
to refusal tests.

## Repetition and order

Model outputs vary. One run can establish a concrete failure but rarely a
stable performance estimate.

- Use one run for a quick sanity check.
- Use at least three runs per condition for noisy comparisons.
- Alternate or randomize condition order.
- Preserve all failures rather than rerunning until success.
- Report mean and standard deviation with the individual cases.

## Blind comparison

Blind labels reduce preference based on model or version names. They do not:

- repair an irrelevant task;
- make a self-serving rubric objective;
- eliminate stylistic preferences;
- establish generality from one example;
- separate model and skill changes when both changed.

Use blind A/B review only after task relevance and rubric quality are sound.

## Human review

Human review is primary for:

- voice and tone;
- design quality;
- relational presence;
- intellectual breadth;
- whether an answer feels complete rather than merely compliant;
- whether a procedure fits the user's real work.

Show the prompt, artifacts, formal grades, configuration provenance, and prior
feedback together. Review outputs before revising the skill.

## Common invalid conclusions

- "The score increased, therefore the skill is better." The assertions may be
  nondiscriminating or incomplete.
- "The blind winner is the best model." The test may measure only one narrow
  property.
- "The output was shorter, therefore it was more efficient." It may have
  omitted work or blockers.
- "Every run passed, therefore the skill helped." The baseline may also pass.
- "The average improved." One case may carry the entire gain while others
  regress.
