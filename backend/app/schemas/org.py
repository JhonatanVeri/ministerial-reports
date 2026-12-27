import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models import AssignmentKind, Role
from app.schemas.clean import CleanModel


class ZoneIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=120)


class ZoneOut(ZoneIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    is_active: bool = True
    # Who leads the zone now (filled in the zone list only)
    zonal_id: uuid.UUID | None = None
    zonal_name: str | None = None
    zonal_until: date | None = None


class ChurchIn(CleanModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    zone_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    place: str = Field(default="", max_length=160)


class ChurchEdit(CleanModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=160)
    place: str = Field(default="", max_length=160)
    # Left out: the state does not change. False closes the pastors' assignments of the church.
    is_active: bool | None = None


class ChurchOut(ChurchIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    is_active: bool


class UserCreate(CleanModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(default="", max_length=40)
    role: Role
    # Required for pastors: the church they are assigned to.
    church_id: uuid.UUID | None = None
    kind: AssignmentKind = AssignmentKind.TITULAR
    # Required for zonal pastors.
    zone_id: uuid.UUID | None = None
    expected_end_date: date | None = None
    start_date: date | None = None


class UserEdit(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(default="", max_length=40)
    email: EmailStr

    @field_validator("full_name", "phone")
    @classmethod
    def trimmed(cls, value: str) -> str:
        return value.strip()


class AssignmentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    user_id: uuid.UUID
    kind: AssignmentKind = AssignmentKind.TITULAR
    start_date: date | None = None


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    church_id: uuid.UUID
    kind: AssignmentKind
    start_date: date
    end_date: date | None


class ZonalAssignmentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    user_id: uuid.UUID
    start_date: date | None = None
    expected_end_date: date | None = None


class DirectoryIn(CleanModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=160)
    document_id: str = Field(min_length=3, max_length=32)
    address: str | None = Field(default=None, max_length=255)
    is_active: bool = True


class DirectoryOut(DirectoryIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class ZoneDriveIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    refresh_token: str = Field(min_length=10, max_length=1000)
    folder_id: str = Field(min_length=5, max_length=128)


class ZoneDriveOut(BaseModel):
    configured: bool
    folder_id: str | None = None


class ZonePastorOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    phone: str
    church_name: str  # empty: not serving any church now
    kind: AssignmentKind | None = None
    pending_invitation: bool
    is_active: bool = True
