# Phase 5 Definition of Done

Phase 5 is complete when:

- Authenticated users land on an English operational Dashboard rather than a delivery placeholder.
- Dashboard metrics include total, available, checked-out, inside-lab, outside-lab, unassigned, categories, owners, active borrowers, and overdue transactions.
- Dashboard breakdowns show equipment by status, category, managed location, and owner.
- Dashboard shows each current owner, all devices held by that person, and their current destination.
- Recent audited inventory, custody, and data-exchange activity is visible.
- Metric cards navigate users toward the relevant equipment, live list, or custody workspace.
- Authenticated clients can connect to `/ws/events/` using a valid access JWT; anonymous/invalid clients are rejected.
- Equipment create/update/archive/restore, checkout/return, and import operations publish compact events only after database commit.
- The **Live Equipment** tab refreshes rows from the API on relevant events without losing current search, category, status, or page state.
- Connection state is visible and the browser reconnects with bounded exponential backoff.
- Checkout and return create durable personal notifications for the borrower.
- Import/export completion and background-job failure create durable personal notifications for the requesting user.
- The header notification center shows an unread badge, recent notifications, mark-read, mark-all-read, and links to the related workspace.
- Notification APIs always scope records to the authenticated recipient.
- Backend migrations, OpenAPI validation, lint, type checks, WebSocket tests, API tests, and coverage threshold pass.
- Frontend lint, type checks, component tests, production build, and dependency audit pass.
- The reusable smoke test verifies JWT WebSocket delivery, dashboard aggregation, checkout, and borrower notification through real HTTP/WebSocket connections.

Phase 6 starts from these realtime domain events and adds granular roles/permission overrides, calibration and maintenance workflows, and production hardening.
