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
