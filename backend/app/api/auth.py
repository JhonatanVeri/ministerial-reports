import logging
import uuid
from datetime import timedelta
from functools import lru_cache

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.security import (
    TokenError,
    create_access_token,
    decode_invitation_token,
    decode_reset_token,
    email_fingerprint,
    hash_password,
    password_fingerprint,
    verify_password,
)
from app.models import User
from app.models.common import utcnow
from app.schemas.auth import (
    AcceptInvitationIn,
    ChangePasswordIn,
    ForgotPasswordIn,
    LoginIn,
    ProfileIn,
    ResetPasswordIn,
    TokenOut,
    UserOut,
)
from app.services import activity, app_settings, login_code, throttle
from app.services.invitations import send_password_reset

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger("auth")


def _open_session(user: User, db, request: Request) -> TokenOut:
    user.session_id = uuid.uuid4().hex  # invalidates any previous session
    user.last_login_at = utcnow()
    user.last_login_device = activity.device_name(request.headers.get("user-agent", ""))
    db.commit()
    return TokenOut(
        access_token=create_access_token(user.id, user.session_id),
        user=UserOut.model_validate(user),
    )


def _aware(moment):
    """SQLite returns naive datetimes; treat them as UTC."""
    from datetime import UTC

    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


@lru_cache
def _nobody() -> str:
    return hash_password("no account has this password")


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: DbSession) -> TokenOut:
    settings = get_settings()
    invalid = HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    keys = throttle.keys_for(request, payload.email)
    if throttle.is_locked(db, keys):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed attempts. Try again in a few minutes.",
        )
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.is_active:
        # Same answer (and the same limit) for unknown accounts, so e-mails cannot be probed.
        verify_password(payload.password, _nobody())  # same work as for a real account
        throttle.record_failure(db, keys)
        raise invalid
    if user.locked_until is not None and _aware(user.locked_until) > utcnow():
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed attempts. Try again in a few minutes.",
        )
    valid = verify_password(payload.password, user.password_hash)
    if valid and (settings.email_login_code or user.role in app_settings.two_factor_roles(db)):
        if not payload.code:
            try:
                login_code.issue(user)
            except Exception:  # noqa: BLE001 - the mail server is the likely cause
                logger.exception("could not send the login code to user %s", user.id)
                raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "code_not_sent") from None
            db.commit()
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "two_factor_required")
        valid = login_code.verify(user, payload.code)
    if not valid:
        user.failed_logins += 1
        if user.failed_logins >= settings.max_failed_logins:
            user.locked_until = utcnow() + timedelta(minutes=settings.lockout_minutes)
            user.failed_logins = 0
        db.commit()
        throttle.record_failure(db, keys[1:])  # the account has its own lock; count the address
        raise invalid
    user.failed_logins = 0
    user.locked_until = None
    return _open_session(user, db, request)


@router.post("/accept-data-notice", response_model=UserOut)
def accept_data_notice(user: CurrentUser, db: DbSession) -> User:
    """Record that the user read the personal-data processing notice (Ley 1581 de 2012)."""
    if user.data_notice_accepted_at is None:
        user.data_notice_accepted_at = utcnow()
        db.commit()
    return user


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(payload: ProfileIn, user: CurrentUser, db: DbSession) -> User:
    """The person's own name and phone. The e-mail is the account and cannot change here."""
    user.full_name = payload.full_name
    user.phone = payload.phone
    db.commit()
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(user: CurrentUser, db: DbSession) -> None:
    user.session_id = None
    db.commit()


@router.post("/invitation/accept", response_model=TokenOut)
def accept_invitation(payload: AcceptInvitationIn, request: Request, db: DbSession) -> TokenOut:
    try:
        claims = decode_invitation_token(payload.token)
    except TokenError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired link") from None
    user = db.get(User, uuid.UUID(claims["sub"]))
    if (
        user is None
        or not user.is_active
        or user.password_hash is not None
        or claims.get("emf") != email_fingerprint(user.email)
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired link")
    user.password_hash = hash_password(payload.new_password)
    return _open_session(user, db, request)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(payload: ForgotPasswordIn, request: Request, db: DbSession) -> dict[str, str]:
    # A few e-mails per account and per address, so nobody can burn the sending quota.
    by_email, by_address = throttle.keys_for(request, payload.email)
    keys = [("f" + by_email[0], 3), ("f" + by_address[0], 10)]
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not throttle.is_locked(db, keys):
        throttle.record_failure(db, keys)
        if user is not None and user.is_active and user.password_hash is not None:
            try:
                send_password_reset(user)
            except Exception:  # noqa: BLE001 - an error here would reveal that the account exists
                logger.exception("password reset e-mail failed")
    # Same answer whether or not the account exists.
    return {"detail": "If the account exists, an email was sent"}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(payload: ResetPasswordIn, db: DbSession) -> None:
    try:
        claims = decode_reset_token(payload.token)
    except TokenError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired link") from None
    user = db.get(User, uuid.UUID(claims["sub"]))
    if (
        user is None
        or not user.is_active
        or claims["pwf"] != password_fingerprint(user.password_hash, user.email)
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired link")
    user.password_hash = hash_password(payload.new_password)
    user.session_id = None  # close every open session
    user.failed_logins, user.locked_until = 0, None
    throttle.clear_email(db, user.email)
    db.commit()


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: ChangePasswordIn, user: CurrentUser, db: DbSession) -> None:
    keys = [(f"c:{user.id}", get_settings().max_failed_logins)]
    if throttle.is_locked(db, keys):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed attempts. Try again in a few minutes.",
        )
    if not verify_password(payload.current_password, user.password_hash):
        throttle.record_failure(db, keys)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    user.session_id = None
    db.commit()
