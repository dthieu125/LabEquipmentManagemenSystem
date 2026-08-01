# System Architecture

## Context

```mermaid
flowchart LR
    User[Web user] -->|HTTPS / WebSocket| Proxy[Nginx / Load balancer]
    Proxy --> Web[React web client]
    Proxy --> API[Django ASGI application]
    API --> DB[(PostgreSQL)]
    API --> Cache[(Redis)]
    API --> Store[(Object storage)]
    API --> Queue[Celery queue]
    Queue --> Worker[Celery workers]
    Worker --> DB
    Worker --> Store
```

## Repository architecture

- React is responsible for presentation, routing, forms, tables, local interaction, and live-event consumption.
- Django REST Framework owns validation, authorization, transactions, audit creation, and public API contracts.
- Django Channels exposes WebSocket endpoints. Redis provides the channel layer and short-lived cache.
- PostgreSQL is the system of record. JSON is allowed for job snapshots or event metadata, not as a replacement for typed business relations.
- Celery handles imports, exports, notifications, and other long-running work.
- Uploaded/generated files move to S3-compatible object storage in production; local storage is development-only.

## Backend module boundaries

Implemented and planned Django bounded contexts:

| App | Responsibility | Status |
|---|---|---|
| `accounts` | User identity and authenticated user directory; roles and overrides follow later | Implemented |
| `inventory` | Equipment, categories, locations, statuses, and flexible attributes | Implemented |
| `custody` | Checkout, partial/final return, overdue statistics, and movement history | Implemented |
| `servicing` | Calibration and maintenance records | Planned |
| `data_exchange` | CSV/Excel preview, typed import, error reports, and filtered exports | Implemented |
| `audit` | Dedicated immutable audit query and administration boundary | Planned; records currently live in `common` |
| `notifications` | Durable personal in-app alerts and realtime delivery | Implemented |
| `dashboard` | Inventory/custody aggregates, current holders, and recent activity | Implemented |
| `common` | Shared base models, audit recording, health endpoints, and utilities | Implemented |

Apps are added when their delivery phase starts. Multi-model business operations belong in explicit service functions wrapped in `transaction.atomic()`. API views should remain orchestration layers rather than contain business rules.

## API conventions

- Base path: `/api/v1/`
- JSON field names: `snake_case`
- List endpoints: cursor or page-number pagination, never unbounded
- Errors: stable machine-readable `code`, readable `detail`, optional field errors
- Time values: ISO 8601 with timezone
- IDs: UUID for users and business records; a separate readable `equipment_id` is used for labels/search
- Authentication foundation: short-lived JWT access token and refresh token; production may add SSO later

## Realtime event contract

Events are small invalidation/update messages rather than full database dumps:

```json
{
  "event": "equipment.updated",
  "entity_id": "uuid",
  "version": 12,
  "occurred_at": "2026-07-31T08:30:00Z"
}
```

Clients receiving an event update or refetch only the affected row and invalidate relevant aggregates. The database remains the source of truth.

## Concurrency strategy

- Use row locks for checkout/return and other contested state transitions.
- Add database constraints for uniqueness and one-open-transaction invariants.
- Use an integer version or `updated_at` precondition for user edits to prevent lost updates.
- Keep request transactions short; file parsing and large exports execute in workers.
- Cache dashboard aggregates briefly and invalidate them on domain events.

Phase 3 applies this strategy in `custody.services`: checkout and return run inside short atomic transactions, lock contested equipment and transaction rows, and update historical records plus the current equipment snapshot together. A partial unique constraint prevents more than one unreturned transaction item for an equipment record.

Phase 4 sends file parsing and generation to Celery tasks. API requests create durable `ImportJob` or `ExportJob` records and return their current state; clients poll the paginated job endpoints. Import writes use a short transaction per valid row so one invalid row does not roll back unrelated equipment, while each equipment change and audit event remain atomic. Upload size, row count, and preview length are environment-configurable.

Phase 5 adds one authenticated `/ws/events/` channel. The client provides its short-lived JWT in the WebSocket query, joins the global equipment event group and its private user group, and reconnects with bounded exponential backoff. Domain publishers send compact invalidation messages only after database commit. Live screens refetch affected server state; WebSocket payloads never replace database/API authorization.

Dashboard aggregates are calculated server-side from indexed current snapshots and custody records. For larger production datasets, the same API contract can be backed by briefly cached/materialized aggregates invalidated by domain events.

## Deployment environments

- `local`: Docker Compose, verbose errors, local files.
- `test`: SQLite for fast unit tests where PostgreSQL-specific behaviour is not involved; CI service PostgreSQL for integration tests in later phases.
- `production`: immutable images, PostgreSQL, Redis, object storage, TLS proxy, multiple ASGI workers, separate Celery workers.

Environment configuration follows twelve-factor principles. No secret is committed to the repository.
