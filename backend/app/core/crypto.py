"""Encryption at rest for small secrets (TOTP seeds, OAuth refresh tokens).

AES-256-GCM with a key derived from SECRET_KEY. Rotating SECRET_KEY makes stored secrets unreadable,
so rotate it together with re-enrolling two-factor and re-entering the Drive token.
"""

import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

PREFIX = "enc1:"


def _key() -> bytes:
    return hashlib.sha256(
        b"ministerial-reports/secrets/" + get_settings().secret_key.encode()
    ).digest()


def encrypt(plaintext: str) -> str:
    nonce = os.urandom(12)
    sealed = AESGCM(_key()).encrypt(nonce, plaintext.encode(), None)
    return PREFIX + base64.urlsafe_b64encode(nonce + sealed).decode()


def decrypt(value: str) -> str:
    """Decrypt a stored value. Values written before encryption existed are returned as they are."""
    if not value.startswith(PREFIX):
        return value
    raw = base64.urlsafe_b64decode(value[len(PREFIX) :])
    return AESGCM(_key()).decrypt(raw[:12], raw[12:], None).decode()
