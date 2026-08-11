# Release management API

`GET /api/v1/release/` is public and returns the active release identifier and the browser polling interval.

`GET /api/v1/release/manage/` and `POST /api/v1/release/rollback/` require a permanent administrator. A proxy can
operate laboratory business permissions but cannot change deployment or appoint another proxy.

Rollback requests accept:

```json
{"target_version": "previous-immutable-image-tag"}
```

The target must equal `APP_PREVIOUS_STABLE_VERSION`. The API sends a signed (Bearer token when configured) JSON
request to `DEPLOYMENT_ROLLBACK_WEBHOOK_URL` and returns `202 Accepted` only after the deployment controller accepts
the request. The controller is responsible for health checks, traffic switching, and updating release metadata.
