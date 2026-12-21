"""The migration the code expects the database to be on.

Bump it together with every new Alembic migration; ``tests/test_schema_version.py`` fails if it is
forgotten. ``GET /api/health/schema`` compares it with the database so a deploy that skipped the
migration is caught at once instead of surfacing as errors at sign-in.
"""

SCHEMA_VERSION = "0013"
