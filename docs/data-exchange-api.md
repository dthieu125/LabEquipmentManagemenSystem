# Data Exchange API

All endpoints require a valid JWT access token. The base path is `/api/v1/data-exchange/`. Non-administrator users only see their own jobs; a superuser can inspect all jobs.

## Endpoints

| Method and path | Purpose |
|---|---|
| `GET /imports/` | List paginated import history |
| `POST /imports/preview/` | Upload a multipart CSV/XLSX file and start inspection |
| `GET /imports/{id}/` | Poll import status and read preview/results |
| `GET /imports/mapping-options/` | List core, custom, and ignore mapping targets |
| `POST /imports/{id}/confirm/` | Confirm mapping/mode and queue equipment import |
| `GET /imports/{id}/error-report/` | Download row errors as UTF-8 CSV |
| `GET/POST /exports/` | List exports or queue a new export |
| `GET /exports/{id}/` | Poll export status and result metadata |
| `GET /exports/field-options/` | List selectable core and custom export fields |
| `GET /exports/{id}/download/` | Download a completed CSV/XLSX export |

Interactive OpenAPI documentation is available at `/api/docs/`.

## Import workflow

Upload a multipart form with a single `file` part:

```text
POST /api/v1/data-exchange/imports/preview/
Content-Type: multipart/form-data
file=@equipment.xlsx
```

The response is an import job. Poll its detail endpoint while status is `validating`; `preview_ready` includes `source_columns`, `suggested_mapping`, up to the configured number of `preview_rows`, and `summary.total_rows`. A malformed file changes the job to `failed` with a readable `error_message`.

Confirm a preview-ready job:

```json
{
  "mode": "upsert",
  "column_mapping": {
    "Asset ID": "equipment_id",
    "Equipment Name": "name",
    "Type": "category",
    "Lab Position": "location",
    "Part No": "custom.part_number",
    "Legacy Notes": "__ignore__"
  }
}
```

Available import modes:

| Mode | Existing Equipment ID | Missing Equipment ID |
|---|---|---|
| `create_only` | Row error | Create |
| `update_only` | Update | Row error |
| `upsert` | Update | Create |
| `skip_duplicates` | Skip | Create |

Category and location cells accept an active unique code or an unambiguous active name. Multi-select custom-field values use semicolons, such as `bnc;banana`. Blank optional custom values remove an existing value during update. Every row passes the regular Equipment serializer and typed custom-field validation.

A column can be mapped to a `custom.<field_key>` target that does not exist yet (keys must match `^[a-z0-9]+(?:[-_][a-z0-9]+)*$`). At confirm time the missing definitions are created automatically as global, text-typed, reusable custom fields, so new columns in a file are never lost.

Import processing allows partial success. The completed `summary` contains `total_rows`, `created`, `updated`, `skipped`, and `failed`. If failures exist, `has_error_report` is true and the error-report endpoint returns row number, Equipment ID, and validation messages.

## Export request

```json
{
  "file_format": "xlsx",
  "selected_fields": [
    "equipment_id",
    "name",
    "category",
    "status",
    "location",
    "custom.part_number"
  ],
  "filters": {
    "search": "PSU",
    "category": "8e659291-eec3-40d0-8ff0-28ddcc0a91b1",
    "status": "available",
    "include_archived": false
  }
}
```

`file_format` accepts `csv` or `xlsx`. Omitting `selected_fields` uses the standard inventory columns. Supported filters are `search`, `category`, `status`, `current_location`, `owner`, and `include_archived`.

Poll the returned export job while it is `queued` or `processing`. When status is `completed`, `row_count` and `has_result_file` are populated and the download endpoint returns an attachment. CSV files include a UTF-8 BOM for Excel compatibility; Excel exports use a dedicated `Equipment` worksheet.

## Job statuses

| Status | Meaning |
|---|---|
| `validating` | Worker is inspecting an uploaded import file |
| `preview_ready` | Import columns and sample rows can be mapped |
| `queued` | Confirmed job is waiting for a worker |
| `processing` | Import or export is running |
| `completed` | Result metadata and any generated file are ready |
| `failed` | A job-level error stopped processing |

Uploaded files default to 10 MB, imports to 100,000 data rows, and previews to 10 rows. Configure these with `DATA_EXCHANGE_MAX_UPLOAD_SIZE`, `DATA_EXCHANGE_MAX_IMPORT_ROWS`, and `DATA_EXCHANGE_PREVIEW_ROWS`.
