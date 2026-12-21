# Architecture

## Layout

```
backend/app
  api/        HTTP routers (auth, org, params, reports, attachments, jobs)
  services/   business logic (access, calculations, parameters, reports, exports, reminders…)
  models/     SQLAlchemy 2 models
  schemas/    pydantic request/response models
  core/       settings and security helpers
backend/alembic   migrations
backend/api       Vercel entrypoint
```

## Key decisions

- **Money** is stored as integer COP; **percentages** as basis points (1000 = 10.00 %).
  `percent_amount` rounds down to the configured step (e.g. 6,110,700 → 611,000).
- **Parameters** (percentages, deadline day, rubros) have `valid_from/valid_to` and optional
  per-church overrides, so a change never rewrites past months.
- **Roles**: `admin`, `zonal`, `pastor`. Visibility is centralized in `services/access.py` and
  `services/reports.py`; the admin never sees report or directory data. A zonal sees a report only
  after marking it received, and then sees the last *sent* snapshot, not live edits.
- **Workflow**: Draft → Submitted → Received, plus Returned (with observations). Editing a
  received report requires sending an update, which is auto-received and notifies the zonal.
- **Concurrency**: optimistic locking with `Report.version` (409 returns the current version).
  Child rows use client-generated UUIDs so offline drafts can sync.
- **Sessions**: one active session per user (`User.session_id` rotates at login).
- **Receipts**: behind a storage interface (`MemoryStorage`, `CloudinaryStorage`). Cloudinary assets
  are `authenticated` and served through signed URLs. Uploads are validated by magic bytes, max 4 MB,
  at most 5 per item. The Cloudinary adapter has not been exercised against a real account yet and
  free plans may restrict PDF delivery: verify before production.
- **Scheduled work**: GitHub Actions calls token-protected `/api/jobs/*` endpoints (no server cron
  on Vercel's free tier).
- **Serverless database**: Neon pooled connection with a small SQLAlchemy pool.

## Exports

`GET /api/reports/{id}/export?format=xlsx|pdf` follows the same visibility rules and produces the
report faces, the money-to-send table and the donors list. An optional logo is read from
`LOGO_PATH`.

## Login protection and two-factor

- Five consecutive failed logins lock the account for 15 minutes (`MAX_FAILED_LOGINS`,
  `LOCKOUT_MINUTES`). Unknown e-mails get the same 401 answer. Limitation: attempts against
  non-existent accounts are not counted; add an edge rate limit (Vercel firewall) for volume attacks.
- Second factor: a 6-digit code e-mailed after the password (expires in 10 minutes, 5 tries, not re-sent
  within 30 seconds). The administrator chooses per role who gets asked in *Seguridad*
  (`GET/PUT /system/security`, stored in `app_settings`); `EMAIL_LOGIN_CODE=true` forces it for everybody.
  The login answers `401 two_factor_required` when the code is missing, and `503 code_not_sent` if the mail
  server fails. If e-mail breaks and nobody can sign in: `python -m app.cli two-factor-off`. There is no
  authenticator app or QR code. Rotating `SECRET_KEY` invalidates stored Drive tokens: reconnect Drive.

## Personal-data notice

Every user accepts the data-processing notice (Ley 1581 de 2012) on first login; the acceptance time is
stored in `users.data_notice_accepted_at` and the router guard sends users to `/privacy` until then.
The text lives in `frontend/src/app/features/auth/privacy.ts`; have the church's legal contact review it
before production.


## Visual identity

The interface follows a formal, light "invitation" look: white background, pearl surfaces, silver lines,
navy for titles, navigation and primary buttons. A single serif typeface (Times New Roman and
its metric equivalents) is used for titles, forms, tables and figures. The four institutional logos are used unchanged (`frontend/public/logo.png`; `logo-row.png` lays the same four in a row).
Status colours are functional and soft: green received, blue sent, yellow draft/pending, red returned.
Global styles live in `frontend/src/styles.scss`; icons are inline SVG in `shared/icon.ts`.

## Audit columns

Every table has `created_at` and `updated_at` (UTC, set by the database on insert and refreshed by the
application on every update), defined once in the `Timestamped` mixin (`app/models/common.py`). Reports,
historical totals and login images also keep `created_by`. Migration `0009` added the missing columns.
