import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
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


def password_fingerprint(password_hash: str | None) -> str:
    """Short digest that changes whenever the password changes (makes reset links single-use)."""
    return hashlib.sha256((password_hash or "none").encode()).hexdigest()[:16]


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


def create_invitation_token(user_id: uuid.UUID) -> str:
    hours = get_settings().invitation_hours
    return _encode({"sub": str(user_id), "purpose": "invitation"}, timedelta(hours=hours))


def decode_invitation_token(token: str) -> dict:
    return _decode(token, "invitation")


def create_reset_token(user_id: uuid.UUID, password_hash: str | None) -> str:
    minutes = get_settings().password_reset_minutes
    return _encode(
        {"sub": str(user_id), "purpose": "reset", "pwf": password_fingerprint(password_hash)},
        timedelta(minutes=minutes),
    )


def decode_reset_token(token: str) -> dict:
    return _decode(token, "reset")


# ---------------------------------------------------------------- TOTP (RFC 6238)
def new_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode().rstrip("=")


def _totp_at(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{code:06d}"


def verify_totp(secret: str, code: str, now: float | None = None, window: int = 1) -> bool:
    """Accept the current 30 s code and `window` steps either side (clock drift)."""
    counter = int((time.time() if now is None else now) // 30)
    code = code.strip().replace(" ", "")
    return any(
        hmac.compare_digest(_totp_at(secret, counter + step), code)
        for step in range(-window, window + 1)
    )


def totp_uri(secret: str, email: str, issuer: str = "ICC Distrito Nororiente") -> str:
    from urllib.parse import quote

    return f"otpauth://totp/{quote(issuer)}:{quote(email)}?secret={secret}&issuer={quote(issuer)}"


# ---------------------------------------------------------------- recovery codes
def new_recovery_codes(count: int = 8) -> list[str]:
    """One-time codes such as ``k3f9-x2m7q`` (about 40 bits each), shown to the user once."""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return [
        "".join(secrets.choice(alphabet) for _ in range(4))
        + "-"
        + "".join(secrets.choice(alphabet) for _ in range(5))
        for _ in range(count)
    ]


def hash_recovery_code(code: str) -> str:
    return hashlib.sha256(code.strip().lower().encode()).hexdigest()
