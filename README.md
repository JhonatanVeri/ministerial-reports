# Ministerial Reports

Monthly report system for the **Zona Sur** of the **Distrito Nororiente** of the Iglesia Cristiana
Cuadrangular in Colombia. Pastors submit their church report each month; the zonal pastor reviews,
returns observations and consolidates the whole zone.

Business documentation is in Spanish (shared with the client); code, technical docs and commits
are in English.

## Status

| Area | State |
| --- | --- |
| Backend API (FastAPI) | Auth with e-mailed code, organization, parameters, reports, receipts, exports, activity log, jobs |
| Frontend (Angular PWA) | Sign-in and password recovery, report form with offline drafts, zonal views |
| CI/CD (GitHub Actions) | Tests (backend on PostgreSQL), end-to-end run, scheduled reminders. Deploys need the `production` environment secrets, see [deployment](docs/deployment.md) |
| Google Drive archive and backups | Implemented; needs Drive credentials, see [deployment](docs/deployment.md) |

## Stack

Angular PWA · FastAPI · SQLAlchemy 2 + Alembic · PostgreSQL (Neon) · Vercel · Cloudinary (receipts) ·
GitHub Actions. Everything runs on free tiers.

## Quick start (backend)

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # defaults use SQLite
alembic upgrade head
uvicorn app.main:app --reload # http://localhost:8000/docs
pytest                        # in-memory SQLite; set TEST_DATABASE_URL to use PostgreSQL
ruff check . && ruff format --check .
```

## Quick start (frontend)

```bash
cd frontend
npm ci
npm start        # http://localhost:4200, proxies /api to localhost:8000
npx ng test --watch=false
npm run lint && npm run format:check
```

End-to-end browser test of the whole flow: [e2e/README.md](e2e/README.md).

## Documentation

- [Architecture](docs/architecture.md) · [Decision records](docs/adr/README.md) · [Analytics and consolidated export](docs/analytics.md)
- [Deployment](docs/deployment.md)
- [Roadmap](docs/roadmap.md)
- [Business rules (ES)](docs/business-rules.md) · [Client questionnaire (ES)](docs/client-questionnaire.md)
- [Contributing](CONTRIBUTING.md)

## Privacy

Client files (`docs-cliente/`, `*.xlsx`, `*.pdf`) contain personal data and are git-ignored. Never
commit them. Donor data is processed under Colombian data-protection law (Ley 1581); the report
form shows a notice and the administrator role cannot read report or directory data.
