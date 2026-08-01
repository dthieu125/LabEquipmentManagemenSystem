# Phase 3 Definition of Done

Phase 3 is complete when:

- Authenticated users can open an English **Borrow & Return** workspace.
- A checkout can include one or more available devices, a borrower, purpose, due date, checkout condition, notes, and destination.
- Inside-lab checkout requires an active lab or storage location; outside-lab checkout requires a named external destination.
- Checkout atomically updates equipment status, custodian, location snapshot, transaction items, movement history, and audit events.
- Equipment rows are locked during checkout and a database partial unique constraint prevents two open checkouts for one device.
- Users can return some or all outstanding items in a transaction.
- A partial return keeps the transaction active; returning its final item closes it.
- Return condition maps equipment to Available, Damaged, or Under Maintenance as appropriate.
- Return atomically clears the current custodian, restores a managed lab location, clears external location, and records movement and audit history.
- Active, overdue, and returned transactions can be searched and inspected with server-side pagination.
- Custody statistics report active transactions, checked-out equipment, overdue transactions, and active borrowers.
- Equipment detail displays its chronological checkout and return movement timeline.
- The current custodian and checked-out equipment state cannot be bypassed through manual equipment updates.
- Backend migrations, OpenAPI generation, lint, type checks, automated tests, and coverage threshold pass.
- Frontend lint, type checks, component tests, production build, and dependency audit pass.
- The reusable custody HTTP smoke test completes checkout and return and verifies both equipment snapshots and movement records.

Phase 4 starts from these stable inventory and custody records and adds Excel/CSV import and export workflows.
