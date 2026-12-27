import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import AccessRequestStatus, ReportStatus, ServiceKind
from app.schemas.clean import CleanModel

# The money columns are 32-bit integers; these keep any sum of a report inside them
MAX_MONEY = 2_000_000_000
MAX_COUNT = 1_000_000


class ServiceIn(CleanModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None  # clients create ids offline; the server keeps them
    date: date
    kind: ServiceKind = ServiceKind.SUNDAY
    adults: int = Field(default=0, ge=0, le=MAX_COUNT)
    children: int = Field(default=0, ge=0, le=MAX_COUNT)
    tithes: int = Field(default=0, ge=0, le=MAX_MONEY)
    offerings: int = Field(default=0, ge=0, le=MAX_MONEY)


class DonorIn(CleanModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    directory_id: uuid.UUID | None = None
    full_name: str = Field(min_length=2, max_length=160)
    document_id: str = Field(min_length=3, max_length=32)
    amount: int = Field(default=0, ge=0, le=MAX_MONEY)


class ExpenseIn(CleanModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    rubro_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=200)
    amount: int = Field(default=0, ge=0, le=MAX_MONEY)
    is_sent: bool = False


class ReportDocument(CleanModel):
    """Everything the pastor edits in a report."""

    model_config = ConfigDict(from_attributes=True)

    place: str = Field(default="", max_length=160)
    pastor_name: str = Field(default="", max_length=160)
    converts: int = Field(default=0, ge=0, le=MAX_COUNT)
    reinstated: int = Field(default=0, ge=0, le=MAX_COUNT)
    integrated: int = Field(default=0, ge=0, le=MAX_COUNT)
    transferred: int = Field(default=0, ge=0, le=MAX_COUNT)
    retired: int = Field(default=0, ge=0, le=MAX_COUNT)
    baptized_water: int = Field(default=0, ge=0, le=MAX_COUNT)
    baptized_spirit: int = Field(default=0, ge=0, le=MAX_COUNT)
    divine_healing: int = Field(default=0, ge=0, le=MAX_COUNT)
    lay_members: int = Field(default=0, ge=0, le=MAX_COUNT)
    deaths: int = Field(default=0, ge=0, le=MAX_COUNT)
    active_members: int = Field(default=0, ge=0, le=MAX_COUNT)
    inactive_members: int = Field(default=0, ge=0, le=MAX_COUNT)
    adherents: int = Field(default=0, ge=0, le=MAX_COUNT)
    averages: dict[str, Annotated[int, Field(ge=0, le=MAX_COUNT)]] = Field(
        default={}, max_length=30
    )
    previous_balance: int = Field(default=0, ge=-MAX_MONEY, le=MAX_MONEY)
    special_sunday_offering: int = Field(default=0, ge=0, le=MAX_MONEY)
    various_offerings: int = Field(default=0, ge=0, le=MAX_MONEY)
    services: list[ServiceIn] = []
    donors: list[DonorIn] = []
    expenses: list[ExpenseIn] = []

    @model_validator(mode="after")
    def unique_documents(self) -> "ReportDocument":
        for rows in (self.services, self.donors, self.expenses):
            ids = [row.id for row in rows if row.id]
            if len(ids) != len(set(ids)):
                raise ValueError("A row appears more than once")
        documents = [d.document_id for d in self.donors]
        if len(documents) != len(set(documents)):
            raise ValueError("A person can only appear once in the donors list")
        return self


class ReportUpdate(ReportDocument):
    version: int  # optimistic lock: the version the client started from


class ReportCreate(BaseModel):
    church_id: uuid.UUID
    period: date
    copy_from_previous: bool = False


class SummaryOut(BaseModel):
    tithes: int
    offerings: int
    total_entries: int
    district: int
    finca: int
    manual_expenses: int
    total_expenses: int
    cash_balance: int
    total_to_send: int
    donors_total: int
    tithes_match: bool
    offerings_match: bool
    members_total: int
    is_consistent: bool
    percent_lines: list[dict]
    to_send: list[dict]


class ReportOut(BaseModel):
    id: uuid.UUID
    church_id: uuid.UUID
    church_name: str
    period: date
    status: ReportStatus
    version: int
    due_date: date | None
    late_days: int
    submitted_at: datetime | None
    received_at: datetime | None
    self_reviewed: bool
    pending_update: bool  # edited after being received; the zonal still sees the last sent copy
    editable: bool
    # zone rubros whose expense line the pastor may not rename or remove
    required_rubro_ids: list[uuid.UUID] = []
    # closing balance of the month before (only while editable)
    carried_balance: int | None = None
    document: ReportDocument
    summary: SummaryOut


class ReportListItem(BaseModel):
    id: uuid.UUID | None
    church_id: uuid.UUID
    church_name: str
    pastor_name: str
    period: date
    status: str  # draft | submitted | received | returned | missing
    due_date: date | None
    late_days: int
    submitted_at: datetime | None
    pending_update: bool = False


class ObservationIn(BaseModel):
    text: str = Field(min_length=3, max_length=2000)
    attachment_id: uuid.UUID | None = None


class ObservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    author_id: uuid.UUID
    attachment_id: uuid.UUID | None
    text: str
    resolved: bool
    created_at: datetime


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    actor_id: uuid.UUID
    event_type: str
    payload: dict
    created_at: datetime


class AccessRequestIn(BaseModel):
    church_id: uuid.UUID
    period: date


class AccessRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    requester_id: uuid.UUID
    requester_name: str = ""
    church_id: uuid.UUID
    period: date
    status: AccessRequestStatus
    created_at: datetime


class AccessDecisionIn(BaseModel):
    approve: bool
