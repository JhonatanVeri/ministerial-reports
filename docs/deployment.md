# Deployment

## Services

| Service | Use |
| --- | --- |
| Neon | PostgreSQL. Use the **pooled** URL for the app and the **direct** URL for migrations |
| Vercel | API (`backend/`, entrypoint `api/index.py`) and, later, the Angular app |
| Cloudinary | Receipt storage (`STORAGE_BACKEND=cloudinary`, `CLOUDINARY_URL`) |
| Resend | Transactional e-mail (`EMAIL_BACKEND=resend`) |

## Environment variables (API)

`DATABASE_URL`, `SECRET_KEY` (≥ 32 random chars; the app refuses the dev key on non-SQLite
databases), `FRONTEND_URL`, `CORS_ORIGINS`, `JOBS_TOKEN`, `EMAIL_BACKEND`, `STORAGE_BACKEND`,
`CLOUDINARY_URL`, `LOGO_PATH`. See `backend/.env.example`.

## GitHub configuration

Environment `production` with secrets: `DATABASE_URL_DIRECT`, `VERCEL_TOKEN`, `VERCEL_ORG_ID`,
`VERCEL_BACKEND_PROJECT_ID`, `API_URL`, `JOBS_TOKEN`.

## First run

1. Apply the migrations against Neon (direct URL): `cd backend && DATABASE_URL=<direct url> alembic upgrade head`
   (the CD workflow does this on every push to `main`).
2. Create the administrator and open the printed activation link in the browser:
   `DATABASE_URL=<direct url> SECRET_KEY=<same as production> FRONTEND_URL=<web url> python -m app.cli create-admin --email you@example.org --name "Your Name"`
3. As admin: create the zone and invite the zonal pastor. The zonal creates the churches and
   invites each pastor.

## Frontend

A second Vercel project with root `frontend/`. The app calls `/api`, so add a rewrite from
`/api/:path*` to the API deployment URL (in the Vercel project settings) or, alternatively,
serve both from one domain. Add the secret `VERCEL_FRONTEND_PROJECT_ID` and set the API
`FRONTEND_URL`/`CORS_ORIGINS` to the frontend domain.

## Google Drive archive (optional)

Receipts older than `ARCHIVE_AFTER_DAYS` (default 90) and not pinned by the zonal are copied to the
zone's Google Drive and removed from Cloudinary, which keeps the free storage small. Each night the
`archive-receipts` job calls `POST /api/jobs/attachments/archive`.

1. In Google Cloud Console create a project, enable the **Google Drive API** and create an
   **OAuth client** (type *Web application*). Add `https://developers.google.com/oauthplayground`
   as a redirect URI.
2. In the OAuth Playground use your own client, authorize the scope
   `https://www.googleapis.com/auth/drive.file` with the zone's Google account and exchange the code
   for a **refresh token**. (Publish the consent screen to *In production* or the token expires after
   7 days.)
3. In that Drive create a folder for the archive and copy its ID from the URL.
4. Set `DRIVE_BACKEND=google`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN`,
   `GOOGLE_DRIVE_FOLDER_ID` in the API project.

Each zone connects its **own** Drive account from the *Parámetros* screen (refresh token + folder
ID, stored encrypted); zones without one fall back to the deployment-wide `GOOGLE_*` variables, and
zones with neither keep their receipts in Cloudinary. The archive is organised as
`<church>/<yyyy-mm>/<file>`. The client has not been run against the real Google API yet, only
against a mocked one.

## Pipelines

- `backend-ci.yml`: ruff check/format, migrations up/down/up and tests against PostgreSQL.
- `backend-cd.yml`: on `main`, runs `alembic upgrade head` on Neon, then deploys to Vercel.
- `frontend-ci.yml` / `frontend-cd.yml`: tests and build; deploy to Vercel on `main`.
- `scheduled-jobs.yml`: daily reminders at 08:00 Bogotá.

Recommended: protect `main` and `develop`, require the CI check, and merge through pull requests.

> The Vercel deployment and the workflows have not been run yet; expect small adjustments on the
> first execution.
