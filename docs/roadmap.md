# Roadmap

## Done (backend)
Auth with invitations and password reset · organization and assignments · parameters and rubros ·
reports with workflow, observations, history and access requests · receipts · Excel/PDF export ·
reminder jobs · CI/CD workflows.

## Done (frontend)
PWA shell, login/activation/reset, report list and form, zonal overview with receive/return, zonal consolidated view, parameters and rubros screen, church directory, change history, resolving observations, access requests, administration screens (zones, churches, invitations), `create-admin` command, export download, receipt upload and local drafts that survive a lost connection (stored in `localStorage`; sync happens when the connection returns, protected by the report version).

## Next
1. Frontend: move drafts to IndexedDB and queue receipt uploads while offline, 
2. Google Drive archive of old receipts (one account per zone) and clean-up job.
3. TOTP two-factor authentication for zonal and admin; login rate limiting.
4. Resolve open client questions (see questionnaire): percentages and rounding, members total
   formula, month covered by a report, retention period.
5. Verify Cloudinary with a real account and the Vercel deployment.
