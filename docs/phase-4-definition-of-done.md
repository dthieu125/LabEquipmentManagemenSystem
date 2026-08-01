# Phase 4 Definition of Done

Phase 4 is complete when:

- Authenticated users can open an English **Data Exchange** workspace from both Import and Exports navigation entries.
- Users can upload UTF-8 `.csv` or `.xlsx` files within configurable size and row limits.
- File inspection runs as a background job and returns detected columns, row count, sample rows, and suggested mappings.
- Source columns can map to controlled equipment fields, active reusable custom fields, or **Do not import**.
- Equipment ID must be mapped exactly once and no destination field can be mapped more than once.
- Import supports create-only, update-only, create-or-update, and create-with-skip-duplicates policies.
- Every row is validated through the same typed equipment/custom-field rules used by the normal Equipment API.
- Category and location values resolve by active code or unambiguous active name.
- Checked-out and archived states cannot be introduced or bypassed through import.
- Duplicate Equipment IDs inside one source file are reported rather than applied ambiguously.
- Each valid row and its audit event commit atomically; invalid rows do not roll back unrelated valid rows.
- Completed imports expose created, updated, skipped, and failed counts plus a downloadable UTF-8 CSV error report when needed.
- Users can generate CSV or Excel exports using search, category, status, location, custodian, and archive filters.
- Export columns can include controlled core fields and active custom fields.
- Import/export jobs are durable, paginated, scoped to their creator (with administrator visibility), and processed by Celery workers.
- Uploaded source files, generated exports, and error reports use Django storage so production can replace local files with object storage.
- Import completion, export completion, and each imported equipment change produce audit records.
- Backend migrations, OpenAPI validation, lint, type checks, automated tests, and coverage threshold pass.
- Frontend lint, type checks, component tests, production build, and dependency audit pass.
- The reusable HTTP smoke test completes CSV preview/import and filtered export/download using the real API.

Phase 5 starts from these stable inventory, custody, and data-exchange events and adds dashboard analytics, realtime equipment updates, and notifications.
