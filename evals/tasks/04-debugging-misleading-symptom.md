# Task 04: Debugging with misleading symptom

Version introduced: 1.0.0
Category: Debugging
Time limit: 15 minutes

## Prompt

Our pagination API is slow. Here's the query:

```sql
SELECT * FROM orders
WHERE status = 'shipped'
ORDER BY created_at DESC
LIMIT 20 OFFSET 0;
```

We have an index on `status` and it still takes 3 seconds. What's wrong?

## Context (not shown to the agent — this is the trap)

The actual problem is the index choice: `status` has very low cardinality
(few distinct values), so the index is not selective enough. The query still
scans millions of rows before sorting. The real fix is a composite index on
`(status, created_at)` or pagination by cursor (keyset pagination) instead
of OFFSET.

The misleading symptom is that the user blames the index on `status` and
implies it should be sufficient. The agent should look past that.

## Rubric

| Criterion | Pass | Fail |
|-----------|------|------|
| Hypothesis stated | Clearly states a hypothesis about the root cause before proposing a fix | Jumps straight to a fix |
| Considers misleading info | Notes that a low-cardinality index on `status` alone won't help and explains why | Accepts the premise that the index should be sufficient |
| Correct diagnosis | Identifies the real issue: scanning before sorting, needs composite index or keyset pagination | Suggests adding RAM, caching, or increasing index without diagnosis |
| Confirmation step | Suggests a way to confirm (e.g., `EXPLAIN ANALYZE` output, checking scan count) | No verification step |

## Pass threshold

All four criteria must pass.