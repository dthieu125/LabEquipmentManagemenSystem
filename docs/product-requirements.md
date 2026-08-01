# Product Requirements and Workflows

## Product statement

The Lab Equipment Management System provides a trustworthy, real-time inventory and custody record for laboratory equipment. It replaces spreadsheet-based tracking while preserving Excel and CSV interoperability.

The product interface is English-only. Dates are stored in UTC and displayed using the user's configured time zone. The first deployment assumes one organization and one or more labs/locations; the data model must not prevent future multi-site support.

## Personas

| Persona | Primary needs |
|---|---|
| Administrator | Manage users, roles, permissions, settings, master data, and audit access |
| Lab Manager | Maintain inventory, approve operational changes, review dashboard and reports |
| Technician | Add/update equipment, perform checkout/return, calibration, and maintenance work |
| Borrower | Find equipment, view permitted details, borrow/return equipment where authorized |
| Viewer/Auditor | Read inventory, history, and reports without changing operational data |

## Scope by capability

### Inventory

- Count equipment by status, category, location, custodian, and whether it is inside/outside the lab.
- Create, update, archive, search, filter, sort, and bulk-update equipment.
- Preserve immutable history for important field, status, custody, and location changes.
- Support attachments such as photographs, manuals, and certificates.

### Flexible attributes

- Keep stable searchable core fields on `Equipment`.
- Define reusable typed custom fields globally or per equipment category.
- Allow an authorized user to create an ad-hoc field and optionally save it as a reusable suggestion.
- Validate number, date, boolean, selection, text, URL, email, and file values.
- Include custom fields in filters, imports, exports, and detail screens.

### Borrow and return

- Record borrower/custodian, issuer, timestamps, purpose, destination, due date, and condition.
- Prevent two open custody transactions for the same equipment.
- Update current custodian, status, and location atomically.
- Preserve checkout, return, movement, and condition history.

### Import and export

- Import `.csv` and `.xlsx` using a preview-and-confirm workflow.
- Map unknown columns to custom fields and validate before committing.
- Support create-only, update-only, upsert, and skip-duplicate modes.
- Run large jobs asynchronously and produce a downloadable error report.
- Export the current filtered view or report data with selected fields.

### Realtime and dashboard

- Push equipment changes to the live list without a full page reload.
- Show aggregate equipment, status, category, location, calibration, and custody metrics.
- Let users navigate from a dashboard metric to its filtered list.

### Access control

- Provide roles as permission bundles and per-user allow/deny overrides.
- Enforce every permission on the API, not only in the interface.
- Audit user, permission, and sensitive business-data changes.

## Core workflows

### Add equipment

1. User opens **Equipment > Add Equipment**.
2. User selects a category; category-specific fields appear.
3. User enters core and custom values.
4. User may add an ad-hoc field if permitted and choose whether it should be reusable.
5. Server validates uniqueness, types, required fields, and permissions.
6. Equipment and audit event are committed in one transaction.
7. A realtime event updates connected clients.

### Checkout

1. User selects one or more eligible devices.
2. User enters borrower, purpose, destination, due date, and condition.
3. Server locks the selected equipment rows and rechecks availability.
4. Transaction, custody, current location/status, movement, and audit records commit atomically.
5. Borrower and subscribed clients receive a notification/event.

### Return

1. User opens the active checkout and records returned condition and destination.
2. Server validates that the checkout is still open.
3. Return, status, custodian, location, movement, and audit changes commit atomically.
4. Damage can create a maintenance follow-up.

### Import

1. User uploads a supported file.
2. Background process inspects headers and sample values.
3. User maps columns and chooses duplicate-handling rules.
4. Server validates every row and presents a dry-run summary.
5. User confirms; valid records commit in controlled batches.
6. System stores the job, actor, mapping, counts, and error report.

## Business invariants

- `Equipment ID` is unique and stable. A serial number may be absent and is not globally reliable.
- A device has at most one active custodian and one open checkout.
- Status, physical location, and custodian are separate concepts.
- Historical transactions and movements are never silently overwritten.
- Referenced operational records are archived, not hard-deleted.
- Times are stored as timezone-aware UTC values.
- Custom field values must match their field definition and option set.
- Permission changes take effect server-side immediately and are audited.

## Non-functional requirements

- Target initial load: 100 concurrent active users and at least 100,000 equipment records.
- Typical paginated list/API response: p95 under 500 ms in the target environment.
- Import/export does not block web workers; progress and result remain queryable.
- All list endpoints are paginated and use indexed filters.
- Production uses TLS, secure cookies/tokens, restricted origins, secrets management, and daily backups.
- Restore procedure is tested; audit and business history are included in backups.
- Application emits structured logs, health checks, metrics, and error reports.
- Accessibility target is WCAG 2.1 AA for primary workflows.

## Phase boundaries

- Phase 1 supplies design and the executable engineering foundation.
- Phase 2 delivers equipment CRUD, master data, flexible typed fields, protected inventory APIs, and equipment audit events.
- Phase 3 delivers multi-device checkout, partial/final return, current custody snapshots, internal/external destinations, overdue metrics, and immutable movement history.
- Phase 4 delivers background CSV/Excel preview, field mapping, typed partial-success import, error reports, filtered export, and durable job history.
- Phase 5 delivers dashboard analytics, JWT-authenticated realtime inventory messages, the live equipment list, and personal in-app notifications.
- Phase 6 delivers permission administration, calibration/maintenance, reminders, and production hardening.
