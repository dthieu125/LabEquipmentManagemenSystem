import json
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils import timezone

from apps.accounts.models import User


@dataclass(frozen=True)
class RollbackDispatchResult:
    status_code: int
    response_body: str


class RollbackDispatchError(RuntimeError):
    pass


def public_release_metadata() -> dict[str, Any]:
    return {
        "version": settings.APP_VERSION,
        "deployed_at": settings.APP_DEPLOYED_AT or None,
        "poll_interval_seconds": settings.APP_VERSION_POLL_INTERVAL_SECONDS,
    }


def managed_release_metadata() -> dict[str, Any]:
    return {
        **public_release_metadata(),
        "build_sha": settings.APP_BUILD_SHA or None,
        "previous_stable_version": settings.APP_PREVIOUS_STABLE_VERSION or None,
        "rollback_configured": bool(settings.DEPLOYMENT_ROLLBACK_WEBHOOK_URL),
    }


def dispatch_rollback(*, actor: User, target_version: str) -> RollbackDispatchResult:
    webhook_url = settings.DEPLOYMENT_ROLLBACK_WEBHOOK_URL
    if not webhook_url:
        raise RollbackDispatchError("The deployment rollback webhook is not configured.")
    previous_version = settings.APP_PREVIOUS_STABLE_VERSION
    if not previous_version or target_version != previous_version:
        raise RollbackDispatchError("Only the configured previous stable version can be restored.")

    payload = json.dumps(
        {
            "action": "rollback",
            "application": "lab-equipment-management-system",
            "current_version": settings.APP_VERSION,
            "target_version": target_version,
            "requested_by": actor.email,
            "requested_at": timezone.now().isoformat(),
        }
    ).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if settings.DEPLOYMENT_ROLLBACK_WEBHOOK_TOKEN:
        headers["Authorization"] = f"Bearer {settings.DEPLOYMENT_ROLLBACK_WEBHOOK_TOKEN}"
    request = Request(webhook_url, data=payload, headers=headers, method="POST")
    try:
        with urlopen(request, timeout=10) as response:
            status_code = int(response.status)
            response_body = response.read(2048).decode(errors="replace")
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RollbackDispatchError(
            "The deployment service rejected the rollback request."
        ) from exc
    if not 200 <= status_code < 300:
        raise RollbackDispatchError("The deployment service rejected the rollback request.")
    return RollbackDispatchResult(status_code=status_code, response_body=response_body)
