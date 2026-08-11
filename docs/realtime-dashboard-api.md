# Dashboard, Realtime, and Notifications

## Dashboard API

`GET /api/v1/dashboard/summary/` requires JWT authentication and returns:

- `metrics`: total/available/checked-out equipment, inside/outside/unassigned locations, category count, owner count, active borrowers, and overdue transactions;
- `by_status`, `by_category`, `by_location`, and `by_owner`: label/count breakdowns;
- `owners`: each current owner with equipment and destination;
- `recent_activity`: recent audit entries;
- `generated_at`: server timestamp for the snapshot.

The endpoint calculates against current database state. Clients refetch it when relevant realtime events arrive.

## Realtime WebSocket

Connect to:

```text
ws://localhost:8000/ws/events/?token=<JWT access token>
```

Production must use `wss://`. The server validates the access token and Origin. Every authenticated client joins its private notification group; only clients with `equipment.view` or `dashboard.view` join the global equipment event group. A successful connection first receives:

```json
{
  "event": "realtime.connected",
  "entity_type": "connection",
  "entity_id": "user UUID",
  "changes": {}
}
```

Domain events use the compact contract:

```json
{
  "event": "equipment.updated",
  "entity_type": "equipment",
  "entity_id": "equipment UUID",
  "changes": { "version": 3 },
  "occurred_at": "2026-08-01T06:00:00+00:00"
}
```

Clients treat events as invalidations and refetch authorized API state. Events are scheduled with `transaction.on_commit`, so rolled-back changes are never broadcast.

Private `notification.created` events include the newly created notification under `changes.notification` and are sent only to the recipient group.

## Notification endpoints

| Method and path | Purpose |
|---|---|
| `GET /api/v1/notifications/` | List the authenticated user's paginated notifications |
| `GET /api/v1/notifications/?unread=true` | List unread notifications only |
| `GET /api/v1/notifications/statistics/` | Return unread and total counts |
| `POST /api/v1/notifications/{id}/mark-read/` | Mark one owned notification read |
| `POST /api/v1/notifications/mark-all-read/` | Mark all owned notifications read |

Notification severities are `info`, `success`, `warning`, and `error`. Links are application-relative paths such as `/borrow-return`, `/import`, or `/exports`.

Notification records are currently created for checkout, return, import completion, export completion, and import/export worker failure. Email delivery can be added later without changing the durable notification model or API contract.
