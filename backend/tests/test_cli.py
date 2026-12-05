import pytest
from sqlalchemy import select

from app import cli
from app.core.security import decode_invitation_token
from app.models import Role, User


@pytest.fixture(autouse=True)
def use_test_session(monkeypatch, db_session):
    monkeypatch.setattr(cli, "SessionLocal", lambda: _Wrap(db_session))


class _Wrap:
    def __init__(self, session):
        self.session = session

    def __enter__(self):
        return self.session

    def __exit__(self, *args):
        return False


def test_create_admin_returns_a_working_activation_link(db_session):
    link = cli.create_admin("Admin@Example.org", "District Admin")
    user = db_session.scalar(select(User).where(User.email == "admin@example.org"))
    assert user.role == Role.ADMIN and user.password_hash is None
    token = link.split("token=")[1]
    assert decode_invitation_token(token)["sub"] == str(user.id)
    assert "/activate?" in link


def test_create_admin_twice_reuses_the_pending_user(db_session):
    cli.create_admin("admin@example.org", "Admin")
    cli.create_admin("admin@example.org", "Admin")
    assert len(db_session.scalars(select(User)).all()) == 1


def test_invitation_link_for_pending_user_only(db_session):
    cli.create_admin("admin@example.org", "Admin")
    assert "/activate?token=" in cli.invitation_link("admin@example.org")
    with pytest.raises(SystemExit):
        cli.invitation_link("nobody@example.org")
