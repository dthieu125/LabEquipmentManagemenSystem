# Custody API

All custody endpoints require a valid JWT access token. The base path is `/api/v1/custody/`.

## Endpoints

| Method and path | Purpose |
|---|---|
| `GET/POST /transactions/` | List custody transactions or check out equipment |
| `GET /transactions/{id}/` | Read a transaction and all device items |
| `POST /transactions/{id}/return/` | Return selected outstanding transaction items |
| `GET /transactions/statistics/` | Read active transaction, device, overdue, and borrower counts |
| `GET /movements/` | Read immutable equipment movement history |
| `GET /movements/{id}/` | Read one movement |
| `GET /api/v1/auth/users/` | Search active users for borrower selection |

Interactive OpenAPI documentation is available at `/api/docs/`.

## Transaction filtering

Supported query parameters include:

```text
search=PSU-0042
status=open
status__in=open,partially_returned
borrower=<user UUID>
destination_type=outside_lab
overdue=true
ordering=-checked_out_at
page=1
```

Search covers transaction number, borrower name/email, purpose, external destination, Equipment ID, and equipment name. Lists are paginated at 50 records per page.

## Checkout example

```json
{
  "borrower": "72c7330c-7351-491f-a7c2-a2af62bc9408",
  "items": [
    {
      "equipment": "8e659291-eec3-40d0-8ff0-28ddcc0a91b1",
      "checkout_condition": "Operational; leads included"
    }
  ],
  "purpose": "Customer-site verification",
  "due_at": "2026-08-08T09:00:00Z",
  "destination_type": "outside_lab",
  "destination_location": null,
  "external_destination": "Customer Site A",
  "notes": "Handle with care"
}
```

For `inside_lab`, provide an active lab/storage UUID in `destination_location` and leave `external_destination` empty. For `outside_lab`, provide `external_destination`; the managed destination must be null.

Checkout accepts only active, unarchived equipment whose status is `available`. The response contains the generated transaction number, borrower and issuer display fields, status, overdue flag, open item count, and nested items.

## Partial or final return example

```json
{
  "return_location": "f74f523b-9928-41cb-b638-e14053087b35",
  "items": [
    {
      "item_id": "203131c3-a9e4-4caa-9dda-b038c600615a",
      "return_condition": "needs_inspection",
      "return_notes": "Inspect the front-panel connector"
    }
  ]
}
```

`return_condition` accepts `good`, `damaged`, or `needs_inspection`. Returning fewer than all outstanding items changes the transaction to `partially_returned`; returning the last item changes it to `returned`.

## Movement filtering

```text
equipment=<equipment UUID>
movement_type=checkout
transaction=<transaction UUID>
ordering=-occurred_at
```

Movement results include from/to managed locations, external locations, custodians, the actor, transaction, timestamp, and notes.

## Integrity and concurrency

- Checkout and return execute in database transactions and lock contested rows before state changes.
- One equipment record can have at most one transaction item with no return timestamp.
- Historical transaction items and movements are protected from hard deletion.
- Current equipment status, location, external location, and custodian are snapshots maintained in the same transaction as history.
- Manual Equipment API updates cannot change checked-out custody state.
- Checkout and return create audit events for both the equipment and custody transaction.
