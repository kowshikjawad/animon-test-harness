# ADR-0004: Evaluation set versioning scheme

Status: accepted

Context: The PRD requires a "fixed, versioned" evaluation set. Versioning is
needed so that every evaluation run records which task versions were used,
and so tasks can be added, retired, or corrected without losing history.

Decision: Use SemVer 2.0.0 for the evaluation set:
- MAJOR: a task is removed or its rubric changes in a way that invalidates
  previous results.
- MINOR: a new task is added; existing tasks and rubrics are unchanged.
- PATCH: typo fixes, clarifying wording, example data corrections.

The version is stored in a `VERSION` file at `evals/VERSION`. Each task file
references its own version anchor (the SemVer range it was introduced or last
changed in), recorded in a comment header.

Alternatives considered:
- Dated snapshots (e.g., `evals-2026-12-01`): no compatibility signal; hard to
  tell whether two snapshots are comparable.
- Git tags only: no in-repo version file; requires checking tags to know which
  version is checked out.

Consequences:
- Easier: SemVer gives an immediate compatibility signal; VERSION file makes
  it visible in the working tree.
- Harder: maintaining SemVer discipline requires a changelog and a brief review
  before each version bump.