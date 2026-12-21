"""One-time login code sent by e-mail as the second factor."""

import hashlib
import hmac
import secrets
from datetime import timedelta

from app.core.config import get_settings
from app.models import User
from app.models.common import utcnow
from app.services.email import get_email_sender
from app.services.email_templates import compose


def _aware(moment):
    from datetime import UTC

    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _digest(code: str) -> str:
    key = get_settings().secret_key.encode()
    return hmac.new(key, code.strip().encode(), hashlib.sha256).hexdigest()


def issue(user: User) -> bool:
    """E-mail a new code; returns False (sending nothing) if one went out a moment ago."""
    settings = get_settings()
    now = utcnow()
    sent = user.login_code_sent_at
    if (
        sent is not None
        and _aware(sent) + timedelta(seconds=settings.login_code_resend_seconds) > now
    ):
        return False
    code = f"{secrets.randbelow(1_000_000):06d}"
    user.login_code_hash = _digest(code)
    user.login_code_expires_at = now + timedelta(minutes=settings.login_code_minutes)
    user.login_code_attempts = 0
    user.login_code_sent_at = now
    get_email_sender().send(
        compose(
            user.email,
            "Tu código de acceso",
            "Tu código de acceso",
            [f"Hola {user.full_name},", "Escribe este código para ingresar:"],
            code=code,
            note=(
                f"Vence en {settings.login_code_minutes} minutos. Si no intentaste iniciar "
                "sesión, ignora este mensaje y cambia tu contraseña."
            ),
            spam_hint=True,
        )
    )
    return True


def verify(user: User, code: str) -> bool:
    """Check and consume the code. Too many wrong tries or expiry invalidate it."""
    settings = get_settings()
    if not user.login_code_hash or user.login_code_expires_at is None:
        return False
    if _aware(user.login_code_expires_at) < utcnow():
        user.login_code_hash = None
        return False
    user.login_code_attempts += 1
    if user.login_code_attempts > settings.login_code_max_attempts:
        user.login_code_hash = None
        return False
    if not hmac.compare_digest(user.login_code_hash, _digest(code)):
        return False
    user.login_code_hash = None
    user.login_code_expires_at = None
    return True
