import uuid
from datetime import date

from pydantic import BaseModel, Field

PHONE_PATTERN = r"^\+998\d{9}$"
BIRTH_CERTIFICATE_PATTERN = r"^[A-Z]{1,3}(-[A-Z]{1,3})?\d{6,7}$"


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    age_range: str | None = None


class GroupOut(BaseModel):
    id: uuid.UUID
    name: str
    age_range: str | None
    teacher_id: uuid.UUID | None

    model_config = {"from_attributes": True}


class ChildCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    birth_date: date | None = None
    birth_certificate_number: str | None = Field(default=None, pattern=BIRTH_CERTIFICATE_PATTERN)
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    group_id: uuid.UUID | None = None


class ChildOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID | None
    first_name: str
    last_name: str
    birth_date: date | None
    birth_certificate_number: str | None
    pinfl: str | None

    model_config = {"from_attributes": True}


class ChildUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_date: date | None = None
    birth_certificate_number: str | None = Field(default=None, pattern=BIRTH_CERTIFICATE_PATTERN)
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    group_id: uuid.UUID | None = None


class LinkParentRequest(BaseModel):
    parent_phone: str = Field(pattern=PHONE_PATTERN)


class ChildParentOut(BaseModel):
    id: uuid.UUID
    first_name: str | None
    last_name: str | None
    phone: str | None

    model_config = {"from_attributes": True}


class ChildDetailOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID | None
    group_name: str | None
    first_name: str
    last_name: str
    birth_date: date | None
    birth_certificate_number: str | None
    pinfl: str | None
    parents: list[ChildParentOut]
