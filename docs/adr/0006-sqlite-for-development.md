# ADR-0006: SQLite for local development, PostgreSQL in production

Status: accepted

Context: The PRD specifies PostgreSQL for production. For local development
we need zero-config database setup so new contributors can run the backend
without installing or configuring PostgreSQL.

Decision: Use SQLite via SQLAlchemy as the default for local development.
The `DATABASE_URL` environment variable switches to PostgreSQL for staging
and production. The `check_same_thread=False` flag is set only for the
SQLite path.

Alternatives considered:
- PostgreSQL in Docker: requires Docker Desktop and manual startup steps;
  adds friction for the first "git clone && run" experience.
- SQLite only: inconsistent with the production DB; risk of missing
  PostgreSQL-specific features or bugs during development.
- SQLite with a migration check: SQLAlchemy abstracts most differences;
  the remaining ones (JSONB, array columns, full-text search) aren't needed
  in MVP scope.

Consequences:
- Easier: zero-config local setup; CI tests run without a service dependency.
- Harder: must test against PostgreSQL before deploying; SQLite's concurrency
  model differs (writes lock the DB), so any async write patterns must be
  validated against Postgres before launch.