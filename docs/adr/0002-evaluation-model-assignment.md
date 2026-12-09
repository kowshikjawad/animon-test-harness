# ADR-0002: Evaluation model assignment

Status: accepted

Context: The PRD says the model should be selectable per task type and a
fallback model should be defined. Two DeepSeek API models are available:
deepseek-v4-pro (stronger, more expensive) and deepseek-v4-flash (faster,
cheaper). We need to decide how to assign them for evaluation.

Decision: Use deepseek-v4-flash for all evaluation tasks, and record the
model version pinned in the evaluation results. Model routing (pro for
design/debug, flash for routine edits) is deferred to Phase 3, because:
1. The evaluation set measures persona behavior, not model capability — using
   one model eliminates the confounding variable.
2. Phase 3 will add cost-aware routing backed by real usage data, not guesses.

Alternatives considered:
- deepseek-v4-pro for all tasks: too expensive for routine evaluation runs;
  the persona should work well even on the cheaper model.
- Mixed (pro for code review and architecture, flash for simple edits): adds
  a confounding variable to every evaluation run; routing rules are speculative
  without baseline data.

Consequences:
- Easier: single-model evaluations are cheaper and results are comparable.
- Harder: we won't catch regressions in the pro model's behavior until Phase 3;
  the persona is tuned for flash's instruction-following profile.