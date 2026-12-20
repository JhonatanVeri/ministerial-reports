import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import validate_password_strength
from app.models import Role


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str
    role: Role
    is_active: bool
    totp_enabled: bool = False
    data_notice_accepted_at: datetime | None = None
    last_login_at: datetime | None = None
    last_login_device: str | None = None


class AccountOut(UserOut):
    """Support view of an account: no report data, only what is needed to help the person."""

    is_locked: bool = False
    pending_invitation: bool = False


class ProfileIn(BaseModel):
    full_name: str = Field(min_length=3, max_length=160)
    phone: str = Field(default="", max_length=40)

    @field_validator("full_name", "phone")
    @classmethod
    def trimmed(cls, value: str) -> str:
        return value.strip()


class LoginIn(BaseModel):
    email: EmailStr
    password: str
    code: str | None = None  # TOTP code, only for accounts with two-factor enabled


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class _NewPassword(BaseModel):
    new_password: str

    @field_validator("new_password")
    @classmethod
    def strong(cls, value: str) -> str:
        validate_password_strength(value)
        return value


class AcceptInvitationIn(_NewPassword):
    token: str


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(_NewPassword):
    token: str


class ChangePasswordIn(_NewPassword):
    current_password: str


class TotpSetupOut(BaseModel):
    secret: str
    uri: str


class TotpCodeIn(BaseModel):
    code: str


class TotpDisableIn(BaseModel):
    password: str
    code: str  # a current authenticator code or an unused recovery code


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]
