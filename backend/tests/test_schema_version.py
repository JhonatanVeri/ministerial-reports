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
    # SQLite builds tables without Alembic; PostgreSQL in CI already has the table at head.
    existed = (
        db_session.execute(text("select to_regclass('alembic_version')")).scalar() is not None
        if db_session.bind.dialect.name == "postgresql"
        else db_session.execute(
            text("select name from sqlite_master where name = 'alembic_version'")
        ).first()
        is not None
    )
    if not existed:
        db_session.execute(text("create table alembic_version (version_num varchar(32) not null)"))
        db_session.execute(text("insert into alembic_version values ('x')"))
    previous = db_session.execute(text("select version_num from alembic_version")).scalar()

    def set_version(value):
        db_session.execute(text("update alembic_version set version_num = :v"), {"v": value})
        db_session.commit()

    try:
        set_version("0001")
        behind = client.get("/api/health/schema")
        assert behind.status_code == 503 and behind.json()["schema"] == "outdated"
        assert behind.json()["database"] == "0001"
        set_version(SCHEMA_VERSION)
        ok = client.get("/api/health/schema")
        assert ok.status_code == 200 and ok.json()["schema"] == "ok"
    finally:
        if existed:
            set_version(previous)
        else:
            db_session.execute(text("drop table alembic_version"))
            db_session.commit()


def test_schema_health_is_behind_when_there_is_no_version_table(client, db_session):
    if db_session.bind.dialect.name == "postgresql":
        return  # CI's database always went through Alembic
    assert client.get("/api/health/schema").status_code == 503
