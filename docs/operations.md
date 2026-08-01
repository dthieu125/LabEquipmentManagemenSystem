# Production Operations

## Required production configuration

Set `DJANGO_SETTINGS_MODULE=config.settings.production`, a unique `DJANGO_SECRET_KEY`, production host/origin values, strong PostgreSQL credentials, and a protected Redis URL. Terminate TLS at the reverse proxy and preserve `X-Forwarded-Proto`.

Run before deployment:

```powershell
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py collectstatic --noinput
```

Run one web service, at least one Celery worker, and exactly one Celery Beat scheduler per environment.

## PostgreSQL backup

Create an encrypted daily logical backup outside the application host:

```powershell
pg_dump --format=custom --no-owner --file lab_equipment.dump lab_equipment
```

Retain daily backups for 30 days and monthly backups according to the organization's retention policy. Include uploaded calibration certificates and data-exchange result files in the same protected backup set.

## Restore drill

Restore into an empty validation database, never over the live database:

```powershell
createdb lab_equipment_restore_test
pg_restore --clean --if-exists --no-owner --dbname lab_equipment_restore_test lab_equipment.dump
```

Point a temporary application instance at the restored database, run the health check, sign in, and verify equipment, custody history, servicing records, notifications, and audit history. Perform and record a restore drill at least quarterly.

## Monitoring

Monitor `/api/v1/health/`, HTTP error rates and latency, Celery task failures, queue depth, PostgreSQL capacity, Redis availability, disk use for media files, and backup completion. Alert on repeated reminder-task failures because missed servicing deadlines can affect lab compliance.
