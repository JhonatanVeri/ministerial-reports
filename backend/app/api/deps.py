import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import TokenError, decode_access_token
from app.db import get_db
from app.models import Role, User

bearer = HTTPBearer(auto_error=False)
DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    if credentials is None:
        raise unauthorized
    try:
        claims = decode_access_token(credentials.credentials)
    except TokenError:
        raise unauthorized from None
    user = db.get(User, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active or user.session_id != claims.get("sid"):
        # A newer login (or a logout) invalidates this token: one active session per user.
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role):
    def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed for this role")
        return user

    return checker


def require_notice(user: CurrentUser) -> User:
    """Personal data is only served to whoever accepted the processing notice (Ley 1581)."""
    if user.data_notice_accepted_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "data_notice_required")
    return user
