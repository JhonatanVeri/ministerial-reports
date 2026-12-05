# ADR 0005: Secrets at rest and login protection

**Status:** accepted · TOTP seeds and Drive refresh tokens are encrypted with AES-256-GCM using a key derived
from `SECRET_KEY` (rotating it requires re-enrolling 2FA and reconnecting Drive). Passwords use Argon2.
Recovery codes are stored as hashes. Five failed logins lock an account for 15 minutes. Attempts against
non-existent accounts are not counted: add an edge rate limit if volume attacks appear.
