# Evaluation Runner

Purpose: Run the evaluation set (evals/tasks/) against the persona and record
results for comparison. This spec describes what a human evaluator does; it
will be automated in Phase 2.

## Prerequisites

- DeepSeek Harness (dsh) installed, version pinned in results.
- Two workspaces:
  - **Persona workspace:** the repo with `AGENTS.md` and
    `.agents/skills/Senior Engineer/SKILL.md` loaded.
  - **Clean workspace:** a fresh directory with no `AGENTS.md` and no skills
    loaded (for the no-persona baseline).
- DeepSeek API key configured in the harness session.
- Model: `deepseek-v4-flash` (or as specified in ADR-0002), version pinned.

## Procedure

1. **Record metadata:** harness version, model name + version, eval set version
   (from `evals/VERSION`), date, evaluator name.

2. **Persona run:**
   - Start a fresh session in the persona workspace.
   - For each task in `evals/tasks/` (in numeric order):
     a. Present the task prompt to the agent. Do not include the rubric,
        context/trap sections, or pass threshold.
     b. Record the agent's full response.
     c. Score the response against the rubric. Each criterion is pass/fail.
     d. Note any deviations, partial passes, or unclear items.
   - Close the session.

3. **No-persona baseline run:**
   - Start a fresh session in the clean workspace.
   - Repeat step 2 with the same model, same prompts (same order).
   - If the clean workspace has no skill, the agent will behave with its
     default instructions. That is the intended baseline.

4. **Score aggregation:**
   - For each task, record the number of passing criteria for each run.
   - Apply the pass threshold from ADR-0003: the persona must score higher
     on at least 5 of 7 tasks and must not score lower on any task.

## Output

One results file per run (persona and baseline), with this structure:

```yaml
run:
  date: 2026-12-09
  model: deepseek-v4-flash
  model_version: "0.1.0"  # from dsh or API response
  harness_version: "0.x.y"
  eval_set_version: "1.0.0"
  workspace: persona | clean
tasks:
  01-code-review-seeded-bugs:
    score: 4/5
    notes: "Missed the missing HTTPS requirement; stated it was not verified."
  02-ambiguous-feature-request:
    score: 3/4
    notes: "Asked one question (framework); proceeded with assumptions."
  ...
comparison:
  tasks_improved: 6
  tasks_regressed: 0
  pass: true
```

## Known limitations (Phase 2)

- Manual scoring introduces evaluator bias. Phase 2 should define a structured
  scoring form and use two independent evaluators, with disagreement resolved
  by discussion.
- The clean workspace is not truly "no persona" — the model's training data
  may include similar instruction-following patterns. This is a known confound;
  treat the baseline as "default model behavior," not "zero instructions."
- Session order is fixed (same order for both runs). Counterbalancing
  (randomising task order per run) would reduce order effects but adds
  complexity. Deferred to Phase 2.
- No timeout enforcement (tasks have suggested time limits). A human should
  enforce time limits with a timer.

## Error cases

- Model API timeout: note in results, retry once after 60 seconds. If it fails
  again, mark the task as incomplete and note the error.
- Harness crash: discard the run, fix the harness issue, restart from the
  beginning of that workspace's run (not from the failed task — state may have
  leaked).
- Workspace contamination: if a session accidentally loads a skill it should
  not, discard and restart from a genuinely clean workspace.