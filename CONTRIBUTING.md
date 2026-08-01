# Contributing

## Branches and commits

- Create a short-lived branch from `main`.
- Use Conventional Commits, for example `feat: add equipment category API`.
- Keep pull requests focused and include tests for changed behaviour.
- Never commit `.env`, credentials, exported production data, or uploaded files.

## Backend setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements/dev.txt
$env:DJANGO_SETTINGS_MODULE="config.settings.test"
python manage.py migrate
pytest
```

Backend quality checks:

```powershell
ruff check .
ruff format --check .
mypy .
python manage.py check
```

## Frontend setup

```powershell
cd frontend
npm ci
npm run dev
```

Frontend quality checks:

```powershell
npm run lint
npm run typecheck
npm run test
npm run build
```

## Coding conventions

- The application interface, API messages, enum labels, and database-facing business names are English.
- Python uses type hints, Ruff formatting, 100-character lines, and explicit service-layer functions for multi-model workflows.
- TypeScript runs in strict mode. React components use PascalCase; hooks and utilities use camelCase.
- API URLs are versioned under `/api/v1/`.
- Database changes always include migrations.
- Borrow/return, custody, location movement, permission changes, and import confirmation must be atomic and auditable.
- Never hard-delete records referenced by business history. Archive them instead.

## Test expectations

- Model constraints and permissions require unit tests.
- API endpoints require success, validation, authentication, and authorization tests.
- Borrow/return and imports require transaction and concurrency tests.
- Critical user journeys require browser tests before production release.
