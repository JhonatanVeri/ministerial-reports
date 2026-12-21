from app.services.email import SmtpEmailSender
from app.services.email_templates import compose


def test_user_text_is_escaped_and_plain_version_keeps_the_link():
    message = compose(
        "a@example.org",
        "Asunto",
        "Título",
        ["Hola <script>alert(1)</script>"],
        quote='<a href="http://evil">clic</a>',
        button=("Abrir", "http://localhost:4200/activate?token=abc"),
    )
    assert "<script>" not in message.html
    assert '<a href="http://evil">' not in message.html
    assert 'href="http://localhost:4200/activate?token=abc"' in message.html
    assert message.body.split("token=")[1].split()[0] == "abc"


def test_smtp_sends_text_and_html(monkeypatch):
    sent = []

    class FakeSmtp:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self, **kwargs):
            pass

        def login(self, *args):
            pass

        def send_message(self, mime):
            sent.append(mime)

    monkeypatch.setattr("smtplib.SMTP", FakeSmtp)
    SmtpEmailSender("host", 587, "u", "p", "from@example.org").send(
        compose("a@example.org", "Asunto", "Título", ["Hola"])
    )
    types = [part.get_content_type() for part in sent[0].walk()]
    # text for plain readers; the HTML travels with its logo (multipart/related)
    assert types == [
        "multipart/alternative",
        "text/plain",
        "multipart/related",
        "text/html",
        "image/png",
    ]


def test_the_not_spam_hint_is_in_invitations_reset_and_login_codes_only(db_session):
    from app.models import Role
    from app.services.email import LogEmailSender, set_email_sender
    from app.services.email_templates import SPAM_HINT, compose
    from app.services.invitations import send_invitation, send_password_reset
    from app.services.login_code import issue
    from tests.factories import make_user

    sender = LogEmailSender()
    set_email_sender(sender)
    try:
        user = make_user(db_session, "pastor@example.org", Role.PASTOR)
        send_invitation(user)
        send_password_reset(user)
        issue(user)
        assert len(sender.outbox) == 3
        for message in sender.outbox:
            assert "No es spam" in message.body and "No es spam" in message.html
        assert "No es spam" not in compose("a@b.co", "Hola", "Hola", ["texto"]).html
        assert SPAM_HINT.startswith("¿Este mensaje llegó a Spam?")
    finally:
        set_email_sender(None)
