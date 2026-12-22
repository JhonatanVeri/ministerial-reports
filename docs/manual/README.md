# User manuals

Three PDF manuals (pastor, zonal pastor, administrator) built from real screenshots of the running system.
The PDFs are **not committed** (see `CLAUDE.md`); regenerate them when the screens change.

1. Start the API and the frontend with sample data (the same users `e2e/smoke.py` creates, e.g. after a run of
   the e2e and `python -m app.cli two-factor-off`).
2. Take the screenshots: `python docs/manual/capture.py <screenshots folder>` (needs `playwright` and Chrome).
3. Build the PDFs: `backend/.venv/Scripts/python docs/manual/build_manuals.py <screenshots folder> <output folder>`
   (needs `reportlab` and `Pillow`, both backend dependencies).

The text of each step lives in `build_manuals.py`. Keep it in line with the in-app help
(`frontend/src/app/shared/help-content.ts`).
