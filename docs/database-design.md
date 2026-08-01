# Database Design

## Logical model

The following model is the target schema. Phases 1 through 4 implement the custom user and shared foundation, inventory, flexible attributes, custody transactions, movement history, and durable import/export jobs. Later migrations add servicing, notifications, and granular access control.

```mermaid
erDiagram
    USER ||--o{ USER_ROLE : has
    ROLE ||--o{ USER_ROLE : grants
    ROLE ||--o{ ROLE_PERMISSION : contains
    PERMISSION ||--o{ ROLE_PERMISSION : maps
    USER ||--o{ USER_PERMISSION_OVERRIDE : overrides
    PERMISSION ||--o{ USER_PERMISSION_OVERRIDE : targets

    EQUIPMENT_CATEGORY ||--o{ EQUIPMENT : classifies
    LOCATION ||--o{ EQUIPMENT : current_location
    USER ||--o{ EQUIPMENT : current_custodian
    EQUIPMENT_CATEGORY ||--o{ CUSTOM_FIELD_DEFINITION : suggests
    CUSTOM_FIELD_DEFINITION ||--o{ CUSTOM_FIELD_OPTION : offers
    EQUIPMENT ||--o{ EQUIPMENT_CUSTOM_VALUE : owns
    CUSTOM_FIELD_DEFINITION ||--o{ EQUIPMENT_CUSTOM_VALUE : defines

    USER ||--o{ BORROW_TRANSACTION : borrower
    BORROW_TRANSACTION ||--|{ BORROW_TRANSACTION_ITEM : contains
    EQUIPMENT ||--o{ BORROW_TRANSACTION_ITEM : tracks
    EQUIPMENT ||--o{ EQUIPMENT_MOVEMENT : moves
    LOCATION ||--o{ EQUIPMENT_MOVEMENT : destination

    EQUIPMENT ||--o{ CALIBRATION_RECORD : calibrates
    EQUIPMENT ||--o{ MAINTENANCE_RECORD : maintains
    EQUIPMENT ||--o{ ATTACHMENT : documents
    USER ||--o{ IMPORT_JOB : starts
    USER ||--o{ EXPORT_JOB : starts
    USER ||--o{ AUDIT_LOG : acts
```

## Core equipment columns

`Equipment` keeps frequently filtered and invariant data as normal columns:

| Column | Notes |
|---|---|
| `id` | Internal UUID primary key |
| `equipment_id` | Unique readable identifier used on labels |
| `name` | Required display name |
| `category_id` | Required category reference |
| `manufacturer`, `model` | Optional searchable fields |
| `serial_number` | Optional and indexed; uniqueness configurable later |
| `status` | Controlled state, not a free-text location |
| `current_location_id` | Nullable location reference |
| `current_external_location` | Named destination when the device is outside managed lab locations |
| `current_custodian_id` | Nullable user reference |
| `version` | Incremented for optimistic concurrency checks |
| `archived_at`, `archived_by_id` | Soft-delete/archive metadata |
| `created_at`, `updated_at` | Timezone-aware audit timestamps |

## Typed custom attributes

`CustomFieldDefinition` stores a stable key, English label, data type, required flag, unit, validation configuration, scope, display order, and active state. Scope is global, category, or ad-hoc.

`EquipmentCustomValue` references one equipment and one definition. It uses nullable typed columns (`text_value`, `number_value`, `date_value`, `boolean_value`, etc.) with a check constraint ensuring exactly the column matching the field type is populated. A unique constraint on `(equipment_id, field_definition_id)` prevents duplicate values.

This normalized design enables validation, filter indexes, reusable suggestions, and predictable import/export. JSONB remains suitable for immutable import mappings, validation reports, and audit change snapshots.

## Status and location

Status and location are intentionally independent:

- `Available` at `Lab A / Cabinet 3`
- `Checked Out` at `Customer Site A`, held by `Jane Doe`
- `Under Maintenance` at `Service Vendor`

Every significant location transition creates `EquipmentMovement`; the current fields are a denormalized, transactionally maintained snapshot for fast listing.

## Custody records

`BorrowTransaction` stores the borrower, issuer, purpose, due time, inside/outside destination, status, and notes. Its `BorrowTransactionItem` children retain device-specific checkout condition, return time, return location, return condition, receiver, and notes, allowing a transaction to be partially returned.

`EquipmentMovement` is the append-only operational trail for each checkout and return. It records from/to managed locations, external location text, custodians, actor, transaction, occurrence time, and notes. The service layer updates these records and the equipment snapshot in the same database transaction.

Return condition drives the new equipment status: `good` becomes `available`, `damaged` becomes `damaged`, and `needs_inspection` becomes `under_maintenance`.

## Data exchange jobs

`ImportJob` stores the actor, uploaded source file, detected format and columns, suggested and confirmed mappings, preview rows, duplicate mode, job status, result counts, error report, error message, and processing timestamps. File contents remain in file/object storage rather than database JSON.

`ExportJob` stores the actor, requested format, normalized equipment filters, selected column keys, status, generated result file, row count, errors, and processing timestamps. Core and custom column selection is stored as a stable snapshot so historical exports remain explainable even if custom-field labels later change.

Job status and creator/time indexes support personal history screens and worker monitoring. Production object-storage lifecycle rules should retain source, result, and error files according to the organization's data-retention policy.

## Notifications and dashboard reads

`Notification` stores one recipient, severity, English title/message, optional application link, source object reference, read timestamp, and creation timestamp. The `(recipient, read_at, created_at)` index supports unread badges and recent personal history. Marking a notification read changes only its delivery state; business events remain in audit and domain history.

Dashboard data is intentionally read from existing normalized records and denormalized equipment snapshots rather than copied into a new source-of-truth table. Status/category/location counts come from `Equipment`; overdue and active borrower counts come from custody transactions; recent activity comes from `AuditLog`.

## Integrity rules

- Partial unique constraint allows at most one open checkout item per equipment.
- `returned_at` cannot precede `checked_out_at`.
- Due dates and calibration dates use database checks where practical.
- Category/field links cannot be deleted while values reference them; they are deactivated.
- Equipment referenced by transactions cannot be deleted; it is archived.
- Audit records are append-only at application permission level.

## Index plan

- Unique B-tree on `equipment_id` and user email.
- B-tree indexes on status, category, location, current custodian, updated timestamp, due date, and next calibration date.
- Trigram indexes for equipment name, manufacturer, model, and serial search when PostgreSQL integration begins.
- Composite/partial indexes for open checkout, overdue checkout, and active records.
- Custom-value indexes are selected per data type and actual query measurements, not created indiscriminately.

## Migration policy

- Every schema change is represented by a reviewed Django migration.
- Large production data migrations are separate from schema migrations and are restartable.
- Destructive column removal uses expand/migrate/contract deployment steps.
- PostgreSQL-specific constraints receive integration tests against PostgreSQL.
