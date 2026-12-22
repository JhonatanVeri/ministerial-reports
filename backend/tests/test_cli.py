import pytest
from sqlalchemy import select

from app import cli
from app.core.security import decode_invitation_token
from app.models import Role, User
from app.services.app_settings import set_two_factor_roles, two_factor_roles
from tests.factories import make_user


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


def test_an_existing_password_is_never_replaced_from_the_command_line(db_session):
    make_user(db_session, "boss@example.org", Role.ADMIN)
    with pytest.raises(SystemExit):
        cli.create_admin("boss@example.org", "Admin")
    with pytest.raises(SystemExit):
        cli.invitation_link("boss@example.org")


def test_create_admin_refuses_the_email_of_another_role(db_session):
    make_user(db_session, "pastor@example.org", password=None)
    with pytest.raises(SystemExit):
        cli.create_admin("pastor@example.org", "Admin")


def test_the_commands_print_their_result(db_session, capsys):
    cli.main(["create-admin", "--email", "admin@example.org", "--name", "Admin"])
    cli.main(["invitation-link", "--email", "admin@example.org"])
    assert capsys.readouterr().out.count("/activate?token=") == 2


def test_two_factor_off_asks_nobody_for_a_code(db_session, capsys):
    set_two_factor_roles(db_session, {Role.ADMIN})
    cli.main(["two-factor-off"])
    assert two_factor_roles(db_session) == set()
    assert "Nobody" in capsys.readouterr().out
