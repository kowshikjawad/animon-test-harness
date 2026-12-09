# Senior Engineer Agent — Persona & Evaluation

This repo implements the **Senior Engineer Agent** persona described in
[Test-harness-prd.md](./Test-harness-prd.md) — a reusable agent configuration
that makes a DeepSeek-backed agent behave like a senior software and AI
engineer.

## What's here

| Path | Description |
|------|-------------|
| `AGENTS.md` | Project conventions template (fill in the blanks for your stack). |
| `.agents/skills/Senior Engineer/SKILL.md` | The persona skill — loaded by DSH at session start. |
| `docs/adr/` | Decision records (numbered, never edited; replaced by a newer record). |
| `docs/specs/` | Short specs for stable parts of the system. |
| `evals/` | Evaluation set (versioned) for measuring persona effectiveness. |
| `evals/VERSION` | SemVer version of the evaluation set. |
| `evals/tasks/` | 7 evaluation tasks with rubrics. |
| `docs/specs/eval-runner.md` | Procedure for running evaluations. |

## Phase 1 status (Foundation)

| Deliverable | Status |
|-------------|--------|
| Persona skill | ✅ Verified (exists, faithful to PRD Appendix A) |
| Project conventions file | ✅ Verified (exists, matches PRD §6 conventions-file role) |
| Evaluation set | ✅ Created (7 tasks, evals/tasks/, versioned 1.0.0) |
| Evaluation runner spec | ✅ Created (docs/specs/eval-runner.md) |
| Decision records | ✅ Created (4 ADRs in docs/adr/) |
| Baseline run | ❌ Not yet run (requires fresh session, clean workspace, cloud model) |

## Next steps

1. **Run the baseline** — follow `docs/specs/eval-runner.md`. You need two
   DSH sessions: one in this repo (persona loaded) and one in a clean temp
   directory (no persona). Use `dsh --profile headless "run the tests"` or
   the TUI/web profile with manual prompt entry.

2. **Set pass thresholds** — after baseline results exist, record the numeric
   scores and confirm (or adjust) the comparative threshold from ADR-0003.

3. **Review and iterate** — if any task rubric is unclear, bump the eval set
   version (PATCH for clarifications) and re-run.

## Phase 2 scope (not yet started)

> See PRD §11.

- Plugins for spec and ADR generation.
- A separate reviewer pass.
- A test-runner wrapper that reports real results.