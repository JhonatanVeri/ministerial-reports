# Ministerial Reports

Monthly report system for the **Zona Sur** of the **Distrito Nororiente** of the Iglesia Cristiana
Cuadrangular in Colombia. Pastors submit their church report each month; the zonal pastor reviews,
returns observations and consolidates the whole zone.

Business documentation is in Spanish (shared with the client); code, technical docs and commits
are in English.

## Status

In production: web <https://reportes-icc-nororiente.vercel.app>, API <https://ministerial-reports-api.vercel.app>.
What changed lately: [CHANGELOG](CHANGELOG.md).

| Area | State |
| --- | --- |
| Backend API (FastAPI) | Sign-in with optional e-mailed code, organization, parameters, reports, receipts, exports, activity log, system status, jobs |
| Frontend (Angular PWA) | Report form that keeps working without a connection, zonal views and dashboard, administration, help and tutorial |
| CI/CD (GitHub Actions) | Tests (backend on PostgreSQL), end-to-end run, database migrations, daily jobs. Vercel publishes the code from `main` |
| Google Drive archive and backups | Receipts archive and daily encrypted backup, connected per zone by the administrator |

## Roles

| Role | In short |
| --- | --- |
| Administrator | Zones, zonal pastors, accounts, security and system status. Never sees reports or directories |
| Zonal pastor | Churches and pastors of the zone, parameters, receives or returns reports, consolidated figures, reads directories |
| Church pastor | Writes and sends the monthly report of the church, keeps its directory |

## Stack

Angular PWA · FastAPI · SQLAlchemy 2 + Alembic · PostgreSQL (Neon) · Vercel · Cloudinary (receipts) ·
GitHub Actions. Everything runs on free tiers.

## High-level architecture

```mermaid
flowchart LR
    U["Pastors and admin"] --> W["Angular PWA<br/>Vercel"]
    W -->|"offline drafts"| L[("IndexedDB")]
    W -->|"/api"| API["FastAPI<br/>Vercel serverless"]
    API --> DB[("PostgreSQL<br/>Neon")]
    API -->|"receipts"| C["Cloudinary"]
    API -->|"e-mail"| M["SMTP or Resend"]
    API -->|"receipt archive"| G["Google Drive"]
    A["GitHub Actions"] -->|"scheduled /api/jobs"| API
```

## Entity-relationship model

Only primary and foreign keys are shown.

```mermaid
erDiagram
    access_requests {
        char id PK
        char requester_id FK
        char church_id FK
        char decided_by FK
    }
    activity_logs {
        char id PK
        char actor_id FK
        char zone_id FK
    }
    app_settings {
        varchar key PK
    }
    attachments {
        char id PK
        char report_id FK
        char uploaded_by FK
    }
    churches {
        char id PK
        char zone_id FK
    }
    directory_entries {
        char id PK
        char church_id FK
    }
    historical_totals {
        char id PK
        char church_id FK
    }
    login_images {
        char id PK
    }
    login_throttles {
        varchar key PK
    }
    observations {
        char id PK
        char report_id FK
        char author_id FK
        char attachment_id FK
    }
    parameters {
        char id PK
        char zone_id FK
        char church_id FK
    }
    pastor_assignments {
        char id PK
        char user_id FK
        char church_id FK
    }
    report_donors {
        char id PK
        char report_id FK
        char directory_id FK
    }
    report_events {
        char id PK
        char report_id FK
        char actor_id FK
    }
    report_expenses {
        char id PK
        char report_id FK
        char rubro_id FK
    }
    report_services {
        char id PK
        char report_id FK
    }
    reports {
        char id PK
        char church_id FK
        char created_by FK
        char received_by FK
    }
    rubro_churches {
        char rubro_id PK, FK
        char church_id PK, FK
    }
    rubros {
        char id PK
        char zone_id FK
    }
    users {
        char id PK
    }
    zone_assignments {
        char id PK
        char user_id FK
        char zone_id FK
    }
    zones {
        char id PK
    }
    attachments |o--o{ observations : "attachment_id"
    churches |o--o{ parameters : "church_id"
    churches ||--o{ access_requests : "church_id"
    churches ||--o{ directory_entries : "church_id"
    churches ||--o{ historical_totals : "church_id"
    churches ||--o{ pastor_assignments : "church_id"
    churches ||--o{ reports : "church_id"
    churches ||--o{ rubro_churches : "church_id"
    directory_entries |o--o{ report_donors : "directory_id"
    reports ||--o{ attachments : "report_id"
    reports ||--o{ observations : "report_id"
    reports ||--o{ report_donors : "report_id"
    reports ||--o{ report_events : "report_id"
    reports ||--o{ report_expenses : "report_id"
    reports ||--o{ report_services : "report_id"
    rubros |o--o{ report_expenses : "rubro_id"
    rubros ||--o{ rubro_churches : "rubro_id"
    users |o--o{ access_requests : "decided_by"
    users |o--o{ reports : "received_by"
    users ||--o{ access_requests : "requester_id"
    users ||--o{ activity_logs : "actor_id"
    users ||--o{ attachments : "uploaded_by"
    users ||--o{ observations : "author_id"
    users ||--o{ pastor_assignments : "user_id"
    users ||--o{ report_events : "actor_id"
    users ||--o{ reports : "created_by"
    users ||--o{ zone_assignments : "user_id"
    zones |o--o{ activity_logs : "zone_id"
    zones ||--o{ churches : "zone_id"
    zones ||--o{ parameters : "zone_id"
    zones ||--o{ rubros : "zone_id"
    zones ||--o{ zone_assignments : "zone_id"
```

## Quick start with Docker

```bash
docker compose up --build -d
docker compose exec api python -m app.cli create-admin --email admin@example.org --name "Admin"
```

The second command prints an activation link; open it to set the password. The app is at <http://localhost:4300>.

- Migrations run on start-up. To start over: `docker compose down -v`.
- E-mails are printed in `docker compose logs api`, and receipts are kept in memory (lost on restart).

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
- [User manuals (PDF generator)](docs/manual/README.md) · [Changelog](CHANGELOG.md)
- [Roadmap](docs/roadmap.md)
- [Business rules (ES)](docs/business-rules.md) · [Client questionnaire (ES)](docs/client-questionnaire.md)
- [Contributing](CONTRIBUTING.md)

## Privacy

Client files (`docs-cliente/`, `*.xlsx`, `*.pdf`) contain personal data and are git-ignored. Never
commit them. Donor data is processed under Colombian data-protection law (Ley 1581); the report
form shows a notice and the administrator role cannot read report or directory data.
