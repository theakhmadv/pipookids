import uuid
from datetime import date

from pydantic import BaseModel, EmailStr, Field


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    age_range: str | None = None


class GroupOut(BaseModel):
    id: uuid.UUID
    name: str
    age_range: str | None

    model_config = {"from_attributes": True}


class ChildCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    birth_date: date | None = None
    group_id: uuid.UUID | None = None


class ChildOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID | None
    full_name: str
    birth_date: date | None

    model_config = {"from_attributes": True}


class LinkParentRequest(BaseModel):
    parent_email: EmailStr
