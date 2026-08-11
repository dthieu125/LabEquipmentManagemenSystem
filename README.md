# Lab Equipment Management System

Professional web application foundation for managing laboratory equipment, custody, location, calibration, maintenance, imports, exports, and granular permissions.

Phases 1 through 6 deliver a working authenticated inventory, custody, data-exchange, dashboard, realtime, notification, access-control, calibration, and maintenance application. Users can manage equipment, checkout/return, CSV/Excel jobs, live equipment state, operational analytics, servicing work, roles, and personal alerts through the English interface. The product UI is English-only.

## Stack

- Backend: Python 3.13, Django 5.2 LTS, Django REST Framework, Channels, Celery
- Frontend: React, TypeScript, Vite, Ant Design
- Data: PostgreSQL and Redis
- Runtime: Docker Compose, ASGI/Uvicorn
- Quality: Ruff, mypy, pytest, ESLint, Vitest, GitHub Actions

## Quick start with Docker

1. Copy the environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Start the stack:

   ```powershell
   docker compose up --build
   ```

3. Open:

   - Frontend: http://localhost:5173
   - Backend API: http://localhost:8000/api/v1/
   - Health check: http://localhost:8000/api/v1/health/
   - Inventory API: http://localhost:8000/api/v1/inventory/equipment/
   - Custody API: http://localhost:8000/api/v1/custody/transactions/
   - Data Exchange API: http://localhost:8000/api/v1/data-exchange/imports/
   - Calibration API: http://localhost:8000/api/v1/servicing/calibrations/
   - Maintenance API: http://localhost:8000/api/v1/servicing/maintenance/
   - Interactive API docs: http://localhost:8000/api/docs/
   - Django admin: http://localhost:8000/admin/

4. The development stack automatically creates the demo administrator and demo import data:

   ```powershell
   Email: admin@lab.local
   Password: Pass1234
   ```

   To reset them manually after a local database already exists:

   ```powershell
   docker compose exec backend python manage.py seed_demo_admin
   docker compose exec backend python manage.py seed_demo_data
   ```

## Local development without Docker

PostgreSQL and Redis must be available locally. Set the corresponding environment variables, then follow [CONTRIBUTING.md](CONTRIBUTING.md).

## Documentation

- [Product requirements and workflows](docs/product-requirements.md)
- [System architecture](docs/architecture.md)
- [Database design](docs/database-design.md)
- [Permission matrix](docs/permission-matrix.md)
- [Wireframes](docs/wireframes.md)
- [Phase 1 definition of done](docs/phase-1-definition-of-done.md)
- [Phase 2 definition of done](docs/phase-2-definition-of-done.md)
- [Phase 3 definition of done](docs/phase-3-definition-of-done.md)
- [Phase 4 definition of done](docs/phase-4-definition-of-done.md)
- [Phase 5 definition of done](docs/phase-5-definition-of-done.md)
- [Phase 6 definition of done](docs/phase-6-definition-of-done.md)
- [Inventory API](docs/inventory-api.md)
- [Custody API](docs/custody-api.md)
- [Data Exchange API](docs/data-exchange-api.md)
- [Dashboard, realtime, and notifications](docs/realtime-dashboard-api.md)
- [Release management and rollback API](docs/release-management-api.md)
- [Production operations](docs/operations.md)
- [Deploy on Ubuntu](docs/deploy-ubuntu.md)
- [Sample import data](docs/sample-data/README.md)

## Repository layout

```text
backend/       Django API, WebSocket and background job services
frontend/      React web client
docs/          Product and technical design
.github/       Continuous integration workflow
```

## Available application features

- Email/password sign-in using short-lived JWT access tokens and rotating refresh tokens
- Equipment list with server-side search, filters, ordering, and pagination
- Equipment create, edit, detail, archive, and restore APIs
- Category and hierarchical location management
- Global or category-specific reusable custom fields
- Typed validation for text, number, date, date/time, boolean, dropdown, multi-select, URL, email, and file-reference values
- Equipment statistics by status and category usage
- Audit events for equipment create, update, archive, and restore operations
- Multi-device checkout to an internal lab location or named external destination
- Partial and final return with good, damaged, or needs-inspection outcomes
- Current owner, active/overdue custody statistics, and searchable transaction history
- Per-equipment checkout and return movement timeline
- Atomic row-locked custody transitions and a database constraint preventing concurrent open checkouts
- Background CSV and Excel import preview with automatic column suggestions
- Mapping to core or reusable custom fields with typed row validation
- Create-only, update-only, upsert, and skip-duplicate import policies
- Partial-success imports with downloadable UTF-8 error reports and job history
- Import columns can be mapped to new custom fields that are created automatically during the import
- Filtered CSV/Excel exports with user-selected core and custom columns (select all or a subset)
- Dashboard metrics by status, category, managed location, owner, inside/outside lab, custody, and overdue work
- Current owner/device/destination visibility and recent audited activity
- JWT-authenticated WebSocket events for equipment and operational changes
- Live equipment list that preserves filters while refreshing changed state
- Personal in-app checkout, return, import, export, and job-failure notifications
- Granular reusable roles with explicit per-user Allow and Deny permission overrides
- Permission-aware navigation backed by authoritative API enforcement
- User account activation, role assignment, effective-permission preview, and final-admin protection
- Public account registration with optional administrator approval, plus a single administrator proxy slot
- Dense equipment and live-equipment tables with server-side page sizes from 25 to 200 rows
- Release version polling, refresh notification, and administrator rollback requests through a deployment webhook
- Calibration scheduling, start, completion, cancellation, result, provider, certificate, and next-due tracking
- Preventive, corrective, and inspection maintenance work orders with technician, vendor, resolution, cost, and return-to-service outcome
- Daily calibration and maintenance reminder notifications through Celery Beat
- API throttling, secure production headers, deployment checks, and documented backup/restore operations

## Inventory API smoke test

After installing backend development dependencies, run the reusable HTTP smoke test:

```powershell
.\scripts\smoke-inventory.ps1
```

It uses Django test settings, starts a temporary local server, authenticates, creates master data and a typed custom field, creates equipment, verifies search, and then stops the server.

## Custody API smoke test

Run the complete HTTP checkout and return smoke test:

```powershell
.\scripts\smoke-custody.ps1
```

It creates an available device and borrower, checks the device out to an external site, verifies its status and owner, returns it to the lab, verifies the final snapshot, and confirms both movement records.

## Data Exchange API smoke test

Run the complete CSV import and filtered export smoke test:

```powershell
.\scripts\smoke-data-exchange.ps1
```

It uploads a two-row CSV file, verifies the preview, confirms an upsert import, searches the created equipment, generates a filtered CSV export, downloads it, and checks both rows in the result.

## Realtime and dashboard smoke test

```powershell
.\scripts\smoke-realtime-dashboard.ps1
```

It authenticates a WebSocket with JWT, creates equipment through HTTP, verifies the live event, checks the dashboard aggregate, completes checkout, and confirms the borrower notification.

## Phase 6 smoke test

```powershell
.\scripts\smoke-phase6.ps1
```

It verifies the seeded permission catalog, role-based user access, and complete calibration and maintenance state transitions through authenticated HTTP APIs.
