# ADR 0005: Secrets at rest and login protection

**Status:** accepted · TOTP seeds and Drive refresh tokens are encrypted with AES-256-GCM using a key derived
from `SECRET_KEY` (rotating it requires re-enrolling 2FA and reconnecting Drive). Passwords use Argon2.
Recovery codes are stored as hashes. Five failed logins lock an account for 15 minutes. Attempts against
non-existent accounts are not counted: add an edge rate limit if volume attacks appear.

**Update:** a second factor by e-mail (`EMAIL_LOGIN_CODE`) was added at the client's request. The code is
stored as an HMAC, expires, limits tries and wrong codes also count toward the account lock. It depends on
e-mail delivery; the authenticator-app option remains in the code but is bypassed while this mode is on.

**Update (2026-12):** the authenticator app, QR code and recovery codes were removed. The only second factor is
the e-mailed code, chosen per role by the administrator.
