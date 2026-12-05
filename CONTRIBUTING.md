# Contributing

- **Branches** (English, from `develop`): `feat/…`, `fix/…`, `docs/…`, `chore/…`, `ci/…`.
- **Commits**: Conventional Commits in English (`feat(reports): …`). No co-author trailers.
- **Flow**: branch → pull request into `develop` → release merge `develop` → `main` (deploys).
- **Before pushing**: `ruff check . && ruff format --check . && pytest` in `backend/`; `npm run lint && npm run format:check && npx ng test --watch=false` in `frontend/`.
- Never commit client files or secrets.
