# Deployment

## Services

| Service | Use |
| --- | --- |
| Neon | PostgreSQL. Use the **pooled** URL for the app and the **direct** URL for migrations |
| Vercel | Two projects: the API (`backend/`, entrypoint `api/index.py`) and the Angular app (`frontend/`) |
| Cloudinary | Receipt storage (`STORAGE_BACKEND=cloudinary`, `CLOUDINARY_URL`) |
| Resend or Gmail | Transactional e-mail (`EMAIL_BACKEND=resend` or `smtp`) |

## Environment variables (API)

`DATABASE_URL`, `SECRET_KEY` (≥ 32 random chars; the app refuses the dev key on non-SQLite
databases), `FRONTEND_URL`, `CORS_ORIGINS`, `JOBS_TOKEN`, `EMAIL_BACKEND`, `STORAGE_BACKEND`,
`CLOUDINARY_URL`, `LOGO_PATH`. See `backend/.env.example`.

## GitHub configuration

Secrets (repository or the `production` environment): `DATABASE_URL_DIRECT` (Neon's direct URL, used to migrate),
`API_URL` and `JOBS_TOKEN`. The API itself is published by Vercel's own Git integration on every push to `main`; the
backend workflow does not deploy.

## First run

1. Apply the migrations against Neon (direct URL): `cd backend && DATABASE_URL=<direct url> alembic upgrade head`
   (the CD workflow does this on every push to `main`).
2. Create the administrator and open the printed activation link in the browser:
   `DATABASE_URL=<direct url> SECRET_KEY=<same as production> FRONTEND_URL=<web url> python -m app.cli create-admin --email you@example.org --name "Your Name"`
3. As admin: create the zone and invite the zonal pastor. The zonal creates the churches and
   invites each pastor.

## Frontend

A second Vercel project with root `frontend/`, published by Vercel's Git integration. The app calls `/api`;
`frontend/vercel.json` rewrites it to the API and sets the security headers. Set the API
`FRONTEND_URL`/`CORS_ORIGINS` to the frontend domain (change both, the rewrite and the `API_URL` secret if a
custom domain is ever used).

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
3. Create the archive folder **with the same OAuth client** (a folder made by hand in Drive is invisible
   to the narrow `drive.file` scope and uploads fail with "File not found"). In the OAuth Playground,
   step 3: `POST https://www.googleapis.com/drive/v3/files` with the body
   `{"name": "Reportes ICC", "mimeType": "application/vnd.google-apps.folder"}`; the `id` of the answer is
   the folder ID.
4. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in the API project, redeploy, and the administrator
   pastes the refresh token and the folder ID in *Administración → Zonas → Google Drive*. Alternatively, one Drive for the whole
   deployment: `DRIVE_BACKEND=google`, `GOOGLE_REFRESH_TOKEN` and `GOOGLE_DRIVE_FOLDER_ID` in the API project.

Each zone has its **own** Drive account, connected by the administrator from *Administración → Zonas*
(refresh token + folder ID, stored encrypted; the zonal pastor only sees whether it is connected); zones without one fall back to the deployment-wide `GOOGLE_*` variables, and
zones with neither keep their receipts in Cloudinary. The archive is organised as
`<church>/<yyyy-mm>/<file>`.

## Pipelines

- `backend-ci.yml`: ruff check/format, migrations up/down/up and tests against PostgreSQL.
- `backend-cd.yml`: on `main`, runs `alembic upgrade head` on Neon (Vercel publishes the code by itself in parallel).
  It fails (red) if `DATABASE_URL_DIRECT` is missing, and then polls `GET /api/health/schema` for up to four
  minutes until the database and the code agree; the daily *Scheduled jobs* run checks it too. If it
  reports `outdated`, run `alembic upgrade head` against Neon's direct URL.
- `frontend-ci.yml`: tests and build. `frontend-cd.yml` only deploys if the `VERCEL_*` secrets exist; without
  them it warns and skips, and Vercel's Git integration publishes the app.
- `e2e.yml`: the browser test on pull requests to `main`.
- `scheduled-jobs.yml`: once a day: reminders, receipts archive, backup and schema check. It is scheduled for
  08:00 Bogotá, but GitHub may start it several hours late.

Recommended: protect `main` and `develop`, require the CI check, and merge through pull requests.


## Sending e-mail with Gmail (app password)

1. Use a Google account dedicated to the system and turn on 2-step verification.
2. Create an app password (Google Account → Security → App passwords).
3. Set in the API project: `EMAIL_BACKEND=smtp`, `SMTP_USER=<account>@gmail.com`,
   `SMTP_PASSWORD=<app password>`, `EMAIL_FROM=<account>@gmail.com` (`SMTP_HOST`/`SMTP_PORT` default to
   `smtp.gmail.com`/587). Invitations and password resets are then delivered by e-mail.

A personal Gmail account allows roughly 500 messages a day, far more than this zone needs.

## Second factor by e-mail

With `EMAIL_BACKEND=smtp` (or `resend`) working, the administrator turns the e-mailed code on per role in
*Seguridad*. After the password, those users receive a 6-digit code that expires in 10 minutes, allows 5 tries
and is not re-sent within 30 seconds. `EMAIL_LOGIN_CODE=true` forces it for everybody. Do not turn it on
before sending e-mail is verified (use *Estado del sistema → correo de prueba*). If nobody can sign in,
run `python -m app.cli two-factor-off`; invitation links still work with `python -m app.cli invitation-link`.

## Support (administrator)

The administrator never sees reports. In *Administración → Cuentas* they can unlock an account locked by failed logins, resend invitations,
edit, deactivate and reactivate accounts.


## Sign-in page pictures

The administrator and zonal pastors upload a background and up to twelve gallery pictures (four are shown at
a time) from *Administración → Imágenes del ingreso*. Pictures are validated, shrunk and stored through the same
storage backend as the receipts, so production needs `STORAGE_BACKEND=cloudinary` (with the in-memory
backend they disappear when the server restarts). They are served publicly by the API at
`/api/public/login-images/<id>/file`; the Cloudinary assets themselves stay private. Without pictures the
sign-in page shows a soft gradient.


## Scheduled jobs

`scheduled-jobs.yml` calls the protected job endpoints every day (reminders and receipt archiving). It needs the
repository secrets `API_URL` (the API's base URL, no trailing slash) and `JOBS_TOKEN` (the same value as the
API's `JOBS_TOKEN` variable). Until both exist the workflow only prints a warning and succeeds, so no
failure e-mails are sent. After adding them, run it once from Actions → Scheduled jobs → Run workflow.


## Database backup

A scheduled job (`backup-database`, every day) calls `POST /api/jobs/backup`. It writes every table to a JSON
file, compresses it, encrypts it (AES-256-GCM) and uploads it to the zone's Google Drive, folder `Respaldos`
(the same Drive used for old receipts). If no Drive is configured it answers `skipped` and does nothing.

- Set `BACKUP_PASSPHRASE` in Vercel **and keep a copy somewhere else** (password manager). Without it a
  backup cannot be opened. If it is empty, `SECRET_KEY` is used.
- Receipts are not included: they are in Cloudinary or in the Drive archive.
- The newest 30 are kept (`BACKUP_KEEP`); older ones are deleted. *Estado del sistema* turns red after two
  days without a backup.
- `API_URL` (GitHub secret) must be the bare address, e.g. `https://ministerial-reports-api.vercel.app`.
  The workflow fails (red) on any non-2xx answer and when no backup was made.
- To restore into a **new, empty** database (same schema, run `alembic upgrade head` first), point
  `DATABASE_URL` at it and run `BACKUP_PASSPHRASE=... python -m app.cli restore-backup respaldo-....mrb`.
  It refuses to write if any table already has rows. A restore test runs in CI on every change.
- To read one: download the `.mrb` file and run
  `BACKUP_PASSPHRASE=... python -m app.cli open-backup respaldo-....mrb salida.json`.
  The JSON has one list of rows per table, ready to restore by hand or with a script.

## Sign-in rate limit

Besides the lock of each account (5 failures, 15 minutes), an e-mail that does not exist is locked after the
same number of failures and an address that fails 30 times is blocked for the same window (setting
`IP_MAX_FAILED_LOGINS`). Counters are in the `login_throttles` table, so they work across serverless instances.

## Production start-up check

With `VERCEL_ENV=production` the API refuses to start on development defaults: `SECRET_KEY`,
`DATABASE_URL`, `EMAIL_BACKEND`, `STORAGE_BACKEND` and an `https` `FRONTEND_URL` must be set. The
function logs name the variables that are missing. Python dependencies are pinned in
`backend/requirements.txt`; Dependabot proposes the upgrades.
