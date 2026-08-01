# Phase 6 Definition of Done

Phase 6 completes access administration, equipment servicing, reminders, and production hardening.

## Access control

- The server maintains a business permission catalog independent of Django model permissions.
- Default System Administrator, Lab Manager, Technician, Borrower, and Viewer roles are seeded by migration.
- Effective access is the union of active roles, followed by user Allow overrides and then user Deny overrides.
- All Phase 1–6 business APIs enforce their required capability server-side.
- Administrators can create users, activate or deactivate accounts, assign roles, and manage overrides.
- Administrators can create and edit custom roles and preview effective user permissions.
- The final active administrator cannot be removed, and the System Administrator role is protected.
- Navigation hides inaccessible modules, while API permission checks remain authoritative.

## Calibration

- Users with view access can list, filter, and inspect calibration records and statistics.
- Users with manage access can schedule, start, complete, or cancel calibration work.
- Starting work locks the equipment and changes its operational status to Calibration.
- Completion records result, provider, certificate number, next due date, notes, actor, and timestamp.
- Failed calibration marks equipment as Damaged; successful or limited-use calibration returns it to Available.
- Cancellation restores the equipment status that existed before work started.

## Maintenance

- Users with view access can list, filter, and inspect maintenance work orders and statistics.
- Users with manage access can create, start, complete, or cancel preventive, corrective, and inspection work.
- Work orders capture description, assigned technician, vendor, resolution, cost, and final service outcome.
- Completion can return equipment to Available or hold it as Damaged.
- Servicing transitions are transactional, audited, and published to authorized realtime clients.

## Reminders and operations

- A daily Celery Beat task creates upcoming or overdue calibration reminders.
- Scheduled-today and overdue maintenance reminders are sent to users with management access.
- Duplicate reminder notifications are suppressed for the same recipient, source, and day.
- Docker Compose includes web, worker, and beat services backed by PostgreSQL and Redis.
- Production enables secure response headers, TLS redirect controls, secure cookies, API throttling, and deployment checks.
- Backup and restore procedures are documented.

## Verification

- Backend lint, formatting, type checking, migrations, Django checks, OpenAPI generation, tests, and coverage pass.
- Frontend lint, type checking, component tests, production build, and dependency audit pass.
- The Phase 6 HTTP smoke test completes access-control, calibration, and maintenance workflows.
