import logging
import uuid

from celery import shared_task
from django.utils import timezone

from apps.data_exchange.models import ExportJob, ImportJob, JobStatus
from apps.data_exchange.services import (
    prepare_import_preview,
    process_equipment_export,
    process_equipment_import,
)
from apps.notifications.models import NotificationLevel
from apps.notifications.services import create_notification

logger = logging.getLogger(__name__)


def _fail_job(job: ImportJob | ExportJob, exc: Exception) -> None:
    logger.exception("Data exchange job %s failed", job.id)
    job.status = JobStatus.FAILED
    job.error_message = str(exc) or "The data exchange job failed unexpectedly."
    job.completed_at = timezone.now()
    job.save(update_fields=("status", "error_message", "completed_at", "updated_at"))
    if job.created_by is not None:
        is_import = isinstance(job, ImportJob)
        create_notification(
            recipient=job.created_by,
            level=NotificationLevel.ERROR,
            title=f"Equipment {'import' if is_import else 'export'} failed",
            message=job.error_message,
            link="/import" if is_import else "/exports",
            source_type="import_job" if is_import else "export_job",
            source_id=job.id,
        )


@shared_task
def prepare_import_job(job_id: str) -> None:
    job = ImportJob.objects.get(pk=uuid.UUID(job_id))
    try:
        prepare_import_preview(job)
    except Exception as exc:
        _fail_job(job, exc)


@shared_task
def process_import_job(job_id: str) -> None:
    job = ImportJob.objects.get(pk=uuid.UUID(job_id))
    job.status = JobStatus.PROCESSING
    job.started_at = timezone.now()
    job.error_message = ""
    job.save(update_fields=("status", "started_at", "error_message", "updated_at"))
    try:
        process_equipment_import(job)
    except Exception as exc:
        _fail_job(job, exc)


@shared_task
def process_export_job(job_id: str) -> None:
    job = ExportJob.objects.get(pk=uuid.UUID(job_id))
    job.status = JobStatus.PROCESSING
    job.started_at = timezone.now()
    job.error_message = ""
    job.save(update_fields=("status", "started_at", "error_message", "updated_at"))
    try:
        process_equipment_export(job)
    except Exception as exc:
        _fail_job(job, exc)
