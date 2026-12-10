# ADR-0001: Skill packaging format

Status: accepted

Context: The PRD requires the persona to ship as a versioned skill or plugin loaded
at session start. The DeepSeek Harness supports markdown skill files in the
`.agents\skills\Senior Engineer\SKILL.md` directory, loaded by the agent at session start.

Decision: Use the DHS markdown skill file format
(`.agents\skills\Senior Engineer\SKILL.md` with YAML front matter). The existing
`Senior Engineer/SKILL.md` file follows this convention and is compatible.
The per-repo project conventions file is `AGENTS.md` at the repo root, loaded
by the agent as workspace instructions.

Alternatives considered:
- DSH plugin (JavaScript): more powerful but requires build tooling, hooks into
  the agent lifecycle, and is versioned with the harness rather than portable
  across harnesses.
- Raw instruction file via `--instructions`: not portable to other harnesses;
  DSH does not advertise this flag (verified via `dsh --help` — no such flag).
- In-session injection by the user: not reproducible, not versioned.

Consequences:
- Easier: skill is a plain markdown file; version-controlled, diffable,
  portable to any harness that reads markdown instructions.
- Harder: the skill cannot dynamically inspect state or inject tools; all
  behavior is declarative instruction text.