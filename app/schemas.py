from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, HttpUrl, StringConstraints, field_validator


def field(length):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=length)]


class JobCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')

    source: field(50)
    external_id: field(100)
    company: field(200)
    title: field(250)
    location: field(250)
    url: HttpUrl

    @field_validator('source')
    @classmethod
    def normalize_source(cls, value):
        return value.lower()


class JobRead(JobCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class ImportReport(BaseModel):
    added: int
    skipped: int
    invalid: int
