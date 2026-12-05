# End-to-end smoke test

Real API + PostgreSQL + Angular dev server + headless Chrome (Playwright). It walks through the whole
flow: administrator → zone → zonal pastor → church → pastor → report with receipt → zonal receives →
consolidated totals → Excel/PDF export.

```bash
./e2e/reset-db.sh                         # fresh database app_e2e (PostgreSQL user app/app)
# terminal 1 (backend/):  DATABASE_URL=postgresql://app:app@localhost:5432/app_e2e SECRET_KEY=<32+ chars> \
#                         FRONTEND_URL=http://localhost:4200 uvicorn app.main:app --port 8000
# terminal 2 (frontend/): npx ng serve          # proxies /api to :8000
pip install playwright && python e2e/smoke.py  # needs Google Chrome; screenshots land in /tmp/e2e
```

The CI workflow `e2e.yml` runs the same thing on pull requests to `main`.
