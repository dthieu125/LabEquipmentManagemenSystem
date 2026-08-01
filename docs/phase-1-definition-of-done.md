# Phase 1 Definition of Done

Phase 1 is complete when:

- Product personas, major workflows, business invariants, and non-functional targets are documented.
- Target architecture, module boundaries, API conventions, realtime approach, and concurrency strategy are documented.
- Target logical database model and typed custom-field strategy are documented.
- Default role/permission matrix and override evaluation rules are documented.
- Low-fidelity English wireframes cover the application shell and core workflows.
- A custom Django user model exists before the first migration.
- Backend exposes versioned root, health, JWT, and authenticated current-user endpoints.
- React application provides the English navigation shell and Phase 1 overview screen.
- PostgreSQL, Redis, Django, Celery, and React can start through Docker Compose.
- Backend and frontend lint, type checks, tests, and builds are automated in CI.
- Environment variables and local startup instructions are documented.
- No secret or generated dependency directory is committed.

Feature-specific acceptance criteria are implemented in their delivery phases. Placeholder navigation in Phase 1 is intentional and makes the approved information architecture reviewable early.
