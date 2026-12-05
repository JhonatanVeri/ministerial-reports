# ADR 0001: Stack and hosting

**Status:** accepted · **Context:** free tiers only, a small team that must be able to maintain it, a
zonal pastor with ~25 churches, mobile use with weak connectivity.

**Decision:** Angular PWA + FastAPI + PostgreSQL (Neon), hosted on Vercel (web and API as two projects),
receipts in Cloudinary, scheduled work through GitHub Actions calling protected endpoints.

**Consequences:** no always-on server and no cron on the host; functions are short-lived, so the database
pool is tiny and uses Neon's pooled endpoint. The first request after idle is slower. If PDF generation
or request time limits become a problem, the API can move to Render without changing the code.
