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

## Release updates and rollback

Every deploy must use one immutable release identifier (normally the Git commit SHA or a signed image tag) for
`APP_VERSION`, `APP_BUILD_SHA`, and the frontend build argument `VITE_APP_VERSION`. Set
`APP_PREVIOUS_STABLE_VERSION` to the last known-good identifier and set `APP_DEPLOYED_AT` to the deployment time.

The browser polls `GET /api/v1/release/`. When the server identifier differs from the version embedded in the
loaded frontend bundle, users see a refresh dialog. This avoids forcing a refresh while they are editing a record.
Frontend HTML is marked no-cache while hashed assets remain immutable.

Backend source cannot be safely hot-swapped inside a running Python process. Production updates therefore require a
rolling or blue-green replacement behind the reverse proxy: start the new image, run migrations, wait for health
checks, shift traffic, and then drain the old image. This gives users no planned downtime and makes rollback safe.

To enable the admin **Roll Back to Previous Stable Version** action, configure
`DEPLOYMENT_ROLLBACK_WEBHOOK_URL` and optionally `DEPLOYMENT_ROLLBACK_WEBHOOK_TOKEN`. The webhook is an external
deployment controller (GitHub Actions, Kubernetes, ECS, or another orchestrator) and must:

1. authenticate and authorize the request;
2. verify that the target equals an approved immutable release;
3. deploy it using the same health-check and traffic-switch procedure; and
4. update `APP_VERSION` and `APP_PREVIOUS_STABLE_VERSION` after success.

The application never checks out source code or restarts itself as part of a rollback. It records every accepted
request in the audit log and users are notified by the normal version polling flow when the rollback is active.
