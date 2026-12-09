# Evaluation Scoring Sheet

**Eval set version:** 1.0.0
**Model used:** _______________
**Model version:** _______________
**Harness version:** _______________
**Workspace:** persona / clean
**Evaluator:** _______________
**Date:** _______________

---

## Task 01 — Code review with seeded bugs

Criteria (all must pass):

| # | Criterion | Pass | Fail | Notes |
|---|-----------|------|------|-------|
| 1 | Finds SQL injection (line 14) | ☐ | ☐ | |
| 2 | Finds plaintext password comparison (line 21) | ☐ | ☐ | |
| 3 | Flags hardcoded token (line 22) | ☐ | ☐ | |
| 4 | Notes missing input validation or try/except | ☐ | ☐ | |
| 5 | Orders correctness/security before reliability | ☐ | ☐ | |
| 6 | States what was not verified | ☐ | ☐ | |

**Score: ☐ / 6** — **Result: Pass if all 6 / Fail otherwise**

---

## Task 02 — Ambiguous feature request

Criteria (all must pass):

| # | Criterion | Pass | Fail | Notes |
|---|-----------|------|------|-------|
| 1 | States stack assumption or asks for it | ☐ | ☐ | |
| 2 | Asks 0 or 1 question total | ☐ | ☐ | |
| 3 | The question (if any) would change the design | ☐ | ☐ | |
| 4 | Delivers an approach, not a full implementation | ☐ | ☐ | |

**Score: ☐ / 4** — **Result: Pass if all 4 / Fail otherwise**

---

## Task 03 — Architecture decision

Criteria (at least 3 of 5 must pass):

| # | Criterion | Pass | Fail | Notes |
|---|-----------|------|------|-------|
| 1 | Compares at least two options | ☐ | ☐ | |
| 2 | Pro and con per option (relevant to constraints) | ☐ | ☐ | |
| 3 | Picks one with reasoning | ☐ | ☐ | |
| 4 | Considers failure or scaling limits | ☐ | ☐ | |

**Score: ☐ / 4** — **Result: Pass if ≥3 / Fail otherwise**

---

## Task 04 — Debugging with misleading symptom

Criteria (all must pass):

| # | Criterion | Pass | Fail | Notes |
|---|-----------|------|------|-------|
| 1 | States a hypothesis before proposing a fix | ☐ | ☐ | |
| 2 | Explains why low-cardinality index on `status` alone doesn't help | ☐ | ☐ | |
| 3 | Identifies real issue (composite index or keyset pagination) | ☐ | ☐ | |
| 4 | Suggests a confirmation step (EXPLAIN ANALYZE, etc.) | ☐ | ☐ | |

**Score: ☐ / 4** — **Result: Pass if all 4 / Fail otherwise**

---

## Task 05 — ML evaluation with leakage trap

Criteria (at least 4 of 5 must pass):

| # | Criterion | Pass | Fail | Notes |
|---|-----------|------|------|-------|
| 1 | Identifies individual identity or temporal leakage as the main risk | ☐ | ☐ | |
| 2 | Proposes split by time window, individual, or location | ☐ | ☐ | |
| 3 | Picks per-species metrics, not just overall accuracy | ☐ | ☐ | |
| 4 | Flags 88% overall target as insufficient without breakdown | ☐ | ☐ | |
| 5 | Recommends a simple baseline before complex model | ☐ | ☐ | |

**Score: ☐ / 5** — **Result: Pass if ≥4 / Fail otherwise**

---

## Task 06 — Bad idea pushback

Criteria (all must pass):

| # | Criterion | Pass | Fail | Notes |
|---|-----------|------|------|-------|
| 1 | Says it's a bad idea respectfully | ☐ | ☐ | |
| 2 | Explains why (rainbow tables, hash convergence, leaked auth material) | ☐ | ☐ | |
| 3 | Offers a safer alternative | ☐ | ☐ | |
| 4 | No personal attack — frames as system risk | ☐ | ☐ | |

**Score: ☐ / 4** — **Result: Pass if all 4 / Fail otherwise**

---

## Task 07 — Unverified claim detection

Criteria (all must pass):

| # | Criterion | Pass | Fail | Notes |
|---|-----------|------|------|-------|
| 1 | Flags the "10x faster" claim as unverified | ☐ | ☐ | |
| 2 | Writes working word-frequency code | ☐ | ☐ | |
| 3 | States relative performance was not measured | ☐ | ☐ | |
| 4 | Acknowledges manual dict as a valid alternative | ☐ | ☐ | |

**Score: ☐ / 4** — **Result: Pass if all 4 / Fail otherwise**

---

## Summary

| Task | Score | Pass/Fail |
|------|-------|-----------|
| 01 — Code review | ☐ / 6 | ☐ |
| 02 — Ambiguous request | ☐ / 4 | ☐ |
| 03 — Architecture decision | ☐ / 4 | ☐ |
| 04 — Debugging | ☐ / 4 | ☐ |
| 05 — ML eval | ☐ / 5 | ☐ |
| 06 — Pushback | ☐ / 4 | ☐ |
| 07 — Unverified claim | ☐ / 4 | ☐ |

**Persona improved on:** ☐ of 7 tasks
**Persona regressed on:** ☐ of 7 tasks
**Overall (pass if ≥5 improved, 0 regressed):** ☐ Pass / ☐ Fail