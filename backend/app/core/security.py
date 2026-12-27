import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_hasher = PasswordHasher()
ALGORITHM = "HS256"
MIN_PASSWORD_LENGTH = 10


class TokenError(Exception):
    pass


def validate_password_strength(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must have at least {MIN_PASSWORD_LENGTH} characters")
    if password.isdigit() or password.isalpha():
        raise ValueError("Password must mix letters and numbers or symbols")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def email_fingerprint(email: str) -> str:
    """Ties a link to the address it was sent to: correcting the address voids the old link."""
    return hashlib.sha256(email.lower().encode()).hexdigest()[:16]


def password_fingerprint(password_hash: str | None, email: str) -> str:
    """Changes with the password or the e-mail (makes reset links single-use)."""
    raw = f"{password_hash or 'none'}|{email.lower()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _encode(payload: dict, expires: timedelta) -> str:
    claims = {**payload, "exp": datetime.now(UTC) + expires, "jti": uuid.uuid4().hex}
    return jwt.encode(claims, get_settings().secret_key, algorithm=ALGORITHM)


def _decode(token: str, purpose: str) -> dict:
    try:
        claims = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid or expired token") from exc
    if claims.get("purpose") != purpose:
        raise TokenError("Invalid token purpose")
    return claims


def create_access_token(user_id: uuid.UUID, session_id: str) -> str:
    minutes = get_settings().access_token_minutes
    return _encode(
        {"sub": str(user_id), "sid": session_id, "purpose": "access"}, timedelta(minutes=minutes)
    )


def decode_access_token(token: str) -> dict:
    return _decode(token, "access")


def create_invitation_token(user_id: uuid.UUID, email: str) -> str:
    hours = get_settings().invitation_hours
    return _encode(
        {"sub": str(user_id), "purpose": "invitation", "emf": email_fingerprint(email)},
        timedelta(hours=hours),
    )


def decode_invitation_token(token: str) -> dict:
    return _decode(token, "invitation")


def create_reset_token(user_id: uuid.UUID, password_hash: str | None, email: str) -> str:
    minutes = get_settings().password_reset_minutes
    return _encode(
        {
            "sub": str(user_id),
            "purpose": "reset",
            "pwf": password_fingerprint(password_hash, email),
        },
        timedelta(minutes=minutes),
    )


def decode_reset_token(token: str) -> dict:
    return _decode(token, "reset")
