# Ministerial Reports

Monthly report system for the **Zona Sur** of the **Distrito Nororiente** of the Iglesia Cristiana
Cuadrangular in Colombia. Pastors submit their church report each month; the zonal pastor reviews,
returns observations and consolidates the whole zone.

Business documentation is in Spanish (shared with the client); code, technical docs and commits
are in English.

## Status

| Area | State |
| --- | --- |
| Backend API (FastAPI) | Implemented: auth, organization, parameters, reports, attachments, exports, jobs |
| CI/CD (GitHub Actions) | Backend CI, backend CD to Vercel + Neon, scheduled reminders |
| Frontend (Angular PWA) | Not started — see [roadmap](docs/roadmap.md) |
| Google Drive archive, 2FA | Not started — see [roadmap](docs/roadmap.md) |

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
pytest                        # tests use in-memory SQLite
ruff check . && ruff format --check .
```

## Documentation

- [Architecture](docs/architecture.md)
- [Deployment](docs/deployment.md)
- [Roadmap](docs/roadmap.md)
- [Business rules (ES)](docs/business-rules.md) · [Client questionnaire (ES)](docs/client-questionnaire.md)
- [Contributing](CONTRIBUTING.md)

## Privacy

Client files (`docs-cliente/`, `*.xlsx`, `*.pdf`) contain personal data and are git-ignored. Never
commit them. Donor data is processed under Colombian data-protection law (Ley 1581); the report
form shows a notice and the administrator role cannot read report or directory data.
