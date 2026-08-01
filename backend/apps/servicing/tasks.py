from datetime import timedelta

from celery import shared_task
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import has_capability
from apps.notifications.models import Notification, NotificationLevel
from apps.notifications.services import create_notification
from apps.servicing.models import CalibrationRecord, MaintenanceRecord, ServiceStatus


def _recipients(permission_key: str) -> list[User]:
    return [
        user
        for user in User.objects.filter(is_active=True).prefetch_related(
            "role_memberships__role__permission_links",
            "permission_overrides",
        )
        if has_capability(user, permission_key)
    ]


def _notify_once_today(
    *,
    recipients: list[User],
    source_type: str,
    source_id: object,
    title: str,
    message: str,
    level: str,
    link: str,
) -> int:
    today = timezone.localdate()
    created = 0
    for recipient in recipients:
        duplicate = Notification.objects.filter(
            recipient=recipient,
            source_type=source_type,
            source_id=str(source_id),
            created_at__date=today,
        ).exists()
        if duplicate:
            continue
        create_notification(
            recipient=recipient,
            source_type=source_type,
            source_id=source_id,
            title=title,
            message=message,
            level=level,
            link=link,
        )
        created += 1
    return created


def _calibration_records_due(today: object, horizon: object) -> QuerySet[CalibrationRecord]:
    return CalibrationRecord.objects.select_related("equipment").filter(
        Q(
            status__in=(ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS),
            scheduled_date__lte=horizon,
        )
        | Q(status=ServiceStatus.COMPLETED, next_due_date__lte=horizon)
    )


@shared_task
def send_servicing_reminders() -> dict[str, int]:
    today = timezone.localdate()
    horizon = today + timedelta(days=30)
    calibration_recipients = _recipients("servicing.calibration_manage")
    maintenance_recipients = _recipients("servicing.maintenance_manage")
    calibration_notifications = 0
    maintenance_notifications = 0

    for calibration_record in _calibration_records_due(today, horizon):
        due_date = (
            calibration_record.next_due_date
            if calibration_record.status == ServiceStatus.COMPLETED
            else calibration_record.scheduled_date
        )
        if due_date is None:
            continue
        overdue = due_date < today
        calibration_notifications += _notify_once_today(
            recipients=calibration_recipients,
            source_type="calibration_reminder",
            source_id=calibration_record.id,
            title="Calibration overdue" if overdue else "Calibration due soon",
            message=(
                f"{calibration_record.equipment.equipment_id} calibration "
                f"{'was due' if overdue else 'is due'} on {due_date}."
            ),
            level=NotificationLevel.WARNING if overdue else NotificationLevel.INFO,
            link="/calibration",
        )

    maintenance_records = MaintenanceRecord.objects.select_related("equipment").filter(
        status__in=(ServiceStatus.SCHEDULED, ServiceStatus.IN_PROGRESS),
        scheduled_date__lte=today,
    )
    for maintenance_record in maintenance_records:
        overdue = maintenance_record.scheduled_date < today
        maintenance_notifications += _notify_once_today(
            recipients=maintenance_recipients,
            source_type="maintenance_reminder",
            source_id=maintenance_record.id,
            title="Maintenance overdue" if overdue else "Maintenance scheduled today",
            message=(
                f"{maintenance_record.equipment.equipment_id}: {maintenance_record.title} "
                f"{'was scheduled' if overdue else 'is scheduled'} "
                f"for {maintenance_record.scheduled_date}."
            ),
            level=NotificationLevel.WARNING if overdue else NotificationLevel.INFO,
            link="/maintenance",
        )

    return {
        "calibration_notifications": calibration_notifications,
        "maintenance_notifications": maintenance_notifications,
    }
