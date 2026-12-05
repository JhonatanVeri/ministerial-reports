import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.security import (
    TokenError,
    create_access_token,
    decode_invitation_token,
    decode_reset_token,
    hash_password,
    password_fingerprint,
    verify_password,
)
from app.models import User
from app.schemas.auth import (
    AcceptInvitationIn,
    ChangePasswordIn,
    ForgotPasswordIn,
    LoginIn,
    ResetPasswordIn,
    TokenOut,
    UserOut,
)
from app.services.invitations import send_password_reset

router = APIRouter(prefix="/auth", tags=["auth"])


def _open_session(user: User, db) -> TokenOut:
    user.session_id = uuid.uuid4().hex  # invalidates any previous session
    db.commit()
    return TokenOut(
        access_token=create_access_token(user.id, user.session_id),
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: DbSession) -> TokenOut:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return _open_session(user, db)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(user: CurrentUser, db: DbSession) -> None:
    user.session_id = None
    db.commit()


@router.post("/invitation/accept", response_model=TokenOut)
def accept_invitation(payload: AcceptInvitationIn, db: DbSession) -> TokenOut:
    try:
        claims = decode_invitation_token(payload.token)
    except TokenError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired link") from None
    user = db.get(User, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active or user.password_hash is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired link")
    user.password_hash = hash_password(payload.new_password)
    return _open_session(user, db)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(payload: ForgotPasswordIn, db: DbSession) -> dict[str, str]:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is not None and user.is_active and user.password_hash is not None:
        send_password_reset(user)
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
        or claims["pwf"] != password_fingerprint(user.password_hash)
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired link")
    user.password_hash = hash_password(payload.new_password)
    user.session_id = None  # close every open session
    db.commit()


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: ChangePasswordIn, user: CurrentUser, db: DbSession) -> None:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    user.session_id = None
    db.commit()
