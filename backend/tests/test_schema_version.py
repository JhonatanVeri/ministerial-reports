from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.schema_version import SCHEMA_VERSION


def test_the_expected_schema_is_the_latest_migration():
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    head = ScriptDirectory.from_config(config).get_current_head()
    assert SCHEMA_VERSION == head, f"set SCHEMA_VERSION to {head} in app/schema_version.py"


def test_schema_health_reports_a_database_that_is_behind(client, db_session):
    assert client.get("/api/health/schema").status_code == 503  # tests build tables without Alembic
    db_session.execute(text("create table alembic_version (version_num varchar(32) not null)"))
    db_session.execute(text("insert into alembic_version values ('0012')"))
    db_session.commit()
    behind = client.get("/api/health/schema")
    assert behind.status_code == 503 and behind.json()["schema"] == "outdated"
    assert behind.json()["database"] == "0012"
    db_session.execute(text(f"update alembic_version set version_num = '{SCHEMA_VERSION}'"))
    db_session.commit()
    ok = client.get("/api/health/schema")
    assert ok.status_code == 200 and ok.json()["schema"] == "ok"
