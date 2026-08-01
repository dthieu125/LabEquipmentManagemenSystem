# Inventory API

All inventory endpoints require a valid JWT access token. The base path is `/api/v1/inventory/`.

## Endpoints

| Method and path | Purpose |
|---|---|
| `GET/POST /categories/` | List or create equipment categories |
| `GET/PATCH /categories/{id}/` | Read or update a category |
| `GET/POST /locations/` | List or create lab/external locations |
| `GET/PATCH /locations/{id}/` | Read or update a location |
| `GET/POST /custom-fields/` | List or create reusable typed fields |
| `GET/PATCH /custom-fields/{id}/` | Read or update a field and its options |
| `GET/POST /equipment/` | Search/list or create equipment |
| `GET/PATCH /equipment/{id}/` | Read or update equipment |
| `DELETE /equipment/{id}/` | Archive equipment without deleting its history |
| `POST /equipment/{id}/restore/` | Restore an archived record as Available |
| `GET /equipment/statistics/` | Return total, status counts, and categories in use |

Interactive OpenAPI documentation is available at `/api/docs/`.

## Equipment filtering

Supported query parameters include:

```text
search=PSU-0042
category=<category UUID>
status=available
status__in=available,reserved
current_location=<location UUID>
current_custodian=<user UUID>
ordering=equipment_id
page=1
include_archived=true
```

Search covers Equipment ID, name, manufacturer, model, serial number, and description. Lists are paginated at 50 records per page.

## Create equipment example

```json
{
  "equipment_id": "PSU-0042",
  "name": "Programmable DC Power Supply",
  "category": "8e659291-eec3-40d0-8ff0-28ddcc0a91b1",
  "manufacturer": "Example Instruments",
  "model": "PS-3005",
  "serial_number": "SN-001298",
  "status": "available",
  "current_location": "f74f523b-9928-41cb-b638-e14053087b35",
  "custom_fields": {
    "part_number": "PN-3005-A",
    "next_calibration_date": "2027-01-31",
    "maximum_current": "5.000000"
  }
}
```

The server normalizes `equipment_id` to uppercase. Submitted custom-field keys must be active and available globally or for the selected category. Required fields, option values, dates, numbers, URLs, and emails are validated before any record is committed.

## Custom field definition example

```json
{
  "field_key": "connector_type",
  "label": "Connector Type",
  "field_type": "select",
  "scope": "category",
  "category": "8e659291-eec3-40d0-8ff0-28ddcc0a91b1",
  "required": false,
  "unit": "",
  "display_order": 10,
  "is_reusable": true,
  "is_active": true,
  "options": [
    { "value": "bnc", "label": "BNC", "display_order": 0, "is_active": true },
    { "value": "banana", "label": "Banana", "display_order": 1, "is_active": true }
  ]
}
```

Removing an option through an update marks it inactive rather than destroying its historical meaning.

## Data integrity

- Categories and locations referenced by equipment are protected from hard deletion.
- Equipment deletion is implemented as archive and preserves custom values and history.
- Core writes and their audit event commit in one database transaction.
- `version` increments on every equipment update to support later optimistic concurrency enforcement.
- Current custodian, checked-out status, managed location, and external location are maintained by custody workflows. They cannot be manually changed through an equipment update while the device is checked out.
