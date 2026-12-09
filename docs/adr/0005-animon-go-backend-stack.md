# ADR-0005: Animon GO backend stack

Status: accepted

Context: The Animon GO PRD (v1.4) specifies FastAPI (Python) with PostgreSQL
for the MVP backend. We need a single Python codebase that serves both the
game backend (accounts, rosters, PvE battles) and the DINOv2 inference
endpoint.

Decision: Use FastAPI with SQLAlchemy as the ORM. The app is structured as:
- `app/core/` — type definitions, constants, game logic
- `app/models/` — SQLAlchemy ORM models
- `app/schemas/` — Pydantic request/response models
- `app/routes/` — API route handlers
- `tests/` — pytest test suite

Alternatives considered:
- Django REST Framework: heavier, more boilerplate for a JSON-API backend;
  fine for a large team but overkill for a small MVP team.
- Go (mentioned in PRD §4 for a future real-time service): faster for
  concurrent connections but not yet needed; same-team Python server is
  simpler while the codebase is small.
- Node.js/Express: viable but the PRD already chose FastAPI, and sharing
  Python with the ML inference service is a clear advantage.

Consequences:
- Easier: one language for game backend and inference; FastAPI auto-generates
  OpenAPI docs at /docs; SQLAlchemy makes the PostgreSQL switch trivial.
- Harder: Python async is not zero-cost; CPU-bound work in the inference
  endpoint needs careful thread-pool management to avoid blocking the event
  loop.