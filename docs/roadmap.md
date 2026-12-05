# Roadmap

## Done (backend)
Auth with invitations and password reset · organization and assignments · parameters and rubros ·
reports with workflow, observations, history and access requests · receipts · Excel/PDF export ·
reminder jobs · CI/CD workflows.

## Done (frontend)
PWA shell, login/activation/reset, report list and form, zonal overview with receive/return, zonal consolidated view, parameters and rubros screen, church directory, change history, resolving observations, access requests, administration screens (zones, churches, invitations), `create-admin` command, export download, receipt upload and local drafts in IndexedDB that survive a lost connection (synced when it returns, protected by the report version) and a queue for receipts picked while offline.

## Done (security and archive)
Login lockout, optional TOTP two-factor for zonal/admin, nightly archive of old receipts to Google Drive (needs credentials, see deployment).

## Next
1. Frontend: background sync through the service worker (today the sync runs while the page is open).
2. Per-zone Drive credentials (today one account for the whole deployment), recovery codes for
   two-factor and encryption of the TOTP secret.
3. Resolve open client questions (see questionnaire): percentages and rounding, members total
   formula, month covered by a report, retention period.
4. Verify Cloudinary with a real account and the Vercel deployment.
