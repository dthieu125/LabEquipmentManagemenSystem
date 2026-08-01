# Phase 2 Definition of Done

Phase 2 is complete when:

- Authenticated users can open an English Equipment workspace.
- Equipment supports create, read, update, search, filter, ordering, pagination, archive, and restore.
- Equipment ID is unique, normalized, validated, and stable after creation in the web form.
- Category, location, status, physical location, and custodian remain separate data concepts.
- Categories and hierarchical lab/external locations can be created and edited in Inventory Setup.
- Custom fields can be global or category-specific reusable suggestions.
- Supported field types include text, long text, number, date, date/time, boolean, dropdown, multi-select, URL, email, and file reference.
- Custom values are stored in typed database columns and are validated against definitions/options.
- Authorized users can create a reusable field while adding equipment.
- Equipment detail shows core and flexible technical attributes.
- Archive preserves data; archived equipment is excluded from normal lists and can be restored.
- Equipment create, update, archive, and restore produce audit records atomically.
- Database indexes cover common category, status, location, search-supporting, and update-time queries.
- JWT sign-in and automatic refresh make protected inventory APIs usable from the web client.
- Backend migrations, schema generation, lint, type checks, and automated tests pass.
- Frontend lint, type checks, component tests, production build, and dependency audit pass.

Phase 3 starts from the read-only `current_custodian` field and introduces transactionally safe checkout, return, custody, and movement records.
