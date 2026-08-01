FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app app

COPY requirements ./requirements
RUN pip install --no-cache-dir -r requirements/base.txt

COPY . .

FROM base AS development
RUN pip install --no-cache-dir -r requirements/dev.txt
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

FROM base AS production
RUN DJANGO_SECRET_KEY=container-build-only python manage.py collectstatic --noinput --settings=config.settings.production && \
    chown -R app:app /app
USER app
CMD ["uvicorn", "config.asgi:application", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--proxy-headers"]
