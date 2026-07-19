import uuid
from datetime import date

from pydantic import BaseModel, EmailStr, Field


class TeacherCreateRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    birth_date: date | None = None
    passport_series: str | None = None
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    phone: str | None = None
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    group_id: uuid.UUID | None = None


class ParentCreateRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    birth_date: date | None = None
    phone: str = Field(min_length=5, max_length=50)
    passport_series: str | None = None
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    child_id: uuid.UUID | None = None


class UserUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_date: date | None = None
    passport_series: str | None = None
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    phone: str | None = None
    email: EmailStr | None = None
    group_id: uuid.UUID | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class OtpRequestRequest(BaseModel):
    phone: str = Field(min_length=5, max_length=50)


class OtpVerifyRequest(BaseModel):
    phone: str = Field(min_length=5, max_length=50)
    code: str = Field(min_length=4, max_length=8)


class UserOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID | None
    role: str
    first_name: str | None
    last_name: str | None
    email: str | None
    phone: str | None

    model_config = {"from_attributes": True}


class UserChildOut(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str

    model_config = {"from_attributes": True}


class UserDetailOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID | None
    role: str
    first_name: str | None
    last_name: str | None
    birth_date: date | None
    pinfl: str | None
    passport_series: str | None
    email: str | None
    phone: str | None
    group_id: uuid.UUID | None = None
    group_name: str | None = None
    children: list[UserChildOut] = []
