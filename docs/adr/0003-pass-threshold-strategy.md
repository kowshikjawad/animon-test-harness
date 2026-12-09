# ADR-0003: Pass threshold strategy

Status: accepted

Context: The PRD says "Targets set after a baseline run. No numeric pass
threshold is fixed until baseline results exist." We need to decide how to
set the bar once baseline data is available.

Decision: Use a comparative threshold: the persona-equipped run must score
higher than the no-persona baseline on at least 5 of the 7 evaluation tasks,
and must not score lower on any task. Absolute numeric targets (e.g., "≥80%
on every task") are set after the first persona baseline reveals what scores
are achievable.

This avoids two failure modes:
- Setting the bar too high (the persona fails on measurement noise) or too
  low (the persona passes without adding value).

Alternatives considered:
- Fixed numeric threshold (e.g., 80% on every task): arbitrary without data;
  risk of false pass/fail.
- Pure delta reporting with no pass/fail: no clear signal for a human to act on.

Consequences:
- Easier: pass/fail is clear (5/7 tasks improve, none regress).
- Harder: requires a full no-persona baseline run per evaluation cycle, not
  just a persona-only run.