import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import ParamKey, RubroKind


class ParameterIn(BaseModel):
    key: ParamKey
    value: int = Field(ge=0)
    round_to: int = Field(default=0, ge=0, le=1_000_000)
    valid_from: date
    church_id: uuid.UUID | None = None  # override for a single church

    @model_validator(mode="after")
    def check_range(self) -> "ParameterIn":
        if self.key in (ParamKey.DISTRICT_PCT, ParamKey.FINCA_PCT) and self.value > 10_000:
            raise ValueError("Percentages are basis points between 0 and 10000")
        if self.key == ParamKey.DEADLINE_DAY and not 1 <= self.value <= 28:
            raise ValueError("The deadline day must be between 1 and 28")
        return self


class ParameterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    key: ParamKey
    value: int
    round_to: int
    church_id: uuid.UUID | None
    valid_from: date
    valid_to: date | None


class RubroIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    kind: RubroKind
    value_bp: int = Field(default=0, ge=0, le=10_000)
    round_to: int = Field(default=0, ge=0, le=1_000_000)
    is_sent: bool = True
    applies_to_all: bool = True
    church_ids: list[uuid.UUID] = []
    first_period: date | None = None  # defaults to the current month
    duration_months: int | None = Field(default=None, ge=1, le=120)  # None = permanent

    @model_validator(mode="after")
    def check_kind(self) -> "RubroIn":
        if self.kind == RubroKind.PERCENT and self.value_bp <= 0:
            raise ValueError("A percentage rubro needs a value greater than zero")
        if not self.applies_to_all and not self.church_ids:
            raise ValueError("Select the churches the rubro applies to")
        return self


class RubroEdit(BaseModel):
    """What can change in a rubro. Its kind and first month stay: they define what was reported."""

    name: str = Field(min_length=2, max_length=160)
    value_bp: int = Field(default=0, ge=0, le=10_000)
    round_to: int = Field(default=0, ge=0, le=1_000_000)
    is_sent: bool = True
    applies_to_all: bool = True
    church_ids: list[uuid.UUID] = []

    @model_validator(mode="after")
    def check_churches(self) -> "RubroEdit":
        if not self.applies_to_all and not self.church_ids:
            raise ValueError("Select the churches the rubro applies to")
        return self


class RubroOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    kind: RubroKind
    value_bp: int
    round_to: int
    is_sent: bool
    applies_to_all: bool
    first_period: date
    last_period: date | None
    church_ids: list[uuid.UUID] = []
