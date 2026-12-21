import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import AssignmentKind, Role


class ZoneIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class ZoneOut(ZoneIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class ChurchIn(BaseModel):
    zone_id: uuid.UUID
    name: str = Field(min_length=2, max_length=160)
    place: str = ""


class ChurchEdit(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    place: str = ""


class ChurchOut(ChurchIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    is_active: bool


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    phone: str = ""
    role: Role
    # Required for pastors: the church they are assigned to.
    church_id: uuid.UUID | None = None
    kind: AssignmentKind = AssignmentKind.TITULAR
    # Required for zonal pastors.
    zone_id: uuid.UUID | None = None
    expected_end_date: date | None = None
    start_date: date | None = None


class AssignmentIn(BaseModel):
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
    user_id: uuid.UUID
    start_date: date | None = None
    expected_end_date: date | None = None


class DirectoryIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    document_id: str = Field(min_length=3, max_length=32)
    address: str | None = None
    is_active: bool = True


class DirectoryOut(DirectoryIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class ZoneDriveIn(BaseModel):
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
    church_name: str
    kind: AssignmentKind
    pending_invitation: bool
