"""Base for what people type: control characters pasted from documents break the exports."""

import re

from pydantic import BaseModel, field_validator

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


class CleanModel(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def drop_control_characters(cls, value):
        return _CONTROL.sub("", value) if isinstance(value, str) else value
