# Sample data for testing import / export

This folder contains CSV files you can upload in **Data Exchange → Import Equipment** to
test the load/import flow. Run the seed command first so categories, locations, and custom
fields exist (imports look them up by code/name and fail if they are missing).

## 1. Prepare the demo database

```bash
# Inside the backend container (Docker Compose stack)
docker compose exec backend python manage.py seed_demo_data

# Idempotent - safe to run again on every start. Creates:
#   5 categories   (ANALYTICAL, MICROSCOPY, CENTRIFUGE, COMPUTER, MEASUREMENT)
#   4 locations    (MAIN-LAB, STORAGE-A, CLEAN-ROOM, CHEM-LAB)
#   5 custom fields (part_number, supplier, purchase_date, warranty_until, power_rating)
#   6 equipment rows
```

The development compose file already runs this command automatically at startup
(`docker compose up -d`), so in most cases nothing extra is needed.

## 2. Sample files

| File | What it tests |
| --- | --- |
| `equipment-basic.csv` | Core fields only: ID, name, category, manufacturer, model, serial, status, location, description. |
| `equipment-with-custom-fields.csv` | Core fields + existing custom fields (`part_number`, `supplier`, `purchase_date`, `warranty_until`, `power_rating`). The system maps them automatically. |
| `equipment-new-fields.csv` | Two brand-new columns (`inventory_tag`, `acquisition_cost`, `remarks`). Choose **Import As → "Create new field"** for each column in the mapping step and the system auto-creates the custom field definitions before importing, so no data is lost. |

Other CSV rules: UTF-8 encoding, up to 200 columns, up to 100,000 rows, header row required.
Unknown/unmapped columns are skipped (`Do not import`) and never cause an error.

## 3. Where imported data lives

- **Imported records** are stored in the PostgreSQL tables `inventory_equipment` and
  `inventory_equipmentcustomvalue` (named after the app/models). The database container
  keeps data in the named Docker volume `postgres_data`.
- **Original upload files** (`source_file`), **error reports**, and **export files** are
  stored under Django media: `backend/media/data_exchange/imports/...`,
  `backend/media/data_exchange/import-errors/...`, and
  `backend/media/data_exchange/exports/...`. In Docker Compose this maps to the
  `backend/media/` folder on the host (via the `./backend:/app` bind mount).
- **Job metadata** (status, summary, mapping) lives in the `data_exchange_importjob` /
  `data_exchange_exportjob` tables.

## 4. Typical test workflow

1. `docker compose up -d` (build once; on later starts images are reused).
2. Log in at http://localhost:5173 with `admin@lab.local` / `Pass1234`.
3. Go to **Equipment → Import**, upload `equipment-basic.csv`, review the preview.
4. Confirm the import with the default mapping; verify the new rows appear.
5. Repeat with `equipment-with-custom-fields.csv`, then with
   `equipment-new-fields.csv` using the "Create new field" mapping option.
6. In **Export**, pick a format, choose **Columns → Select all** (or only some fields),
   set filters, and download the file.
