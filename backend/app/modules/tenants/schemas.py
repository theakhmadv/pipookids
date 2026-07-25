import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class TenantCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    inn: str = Field(min_length=1, max_length=20)
    license_number: str = Field(min_length=1, max_length=100)
    address: str = Field(min_length=1, max_length=500)
    phone: str | None = None
    plan: str = "trial"


class TenantUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    inn: str | None = Field(default=None, min_length=1, max_length=20)
    license_number: str | None = Field(default=None, min_length=1, max_length=100)
    address: str | None = Field(default=None, min_length=1, max_length=500)
    phone: str | None = None


class TenantOut(BaseModel):
    id: uuid.UUID
    name: str
    plan: str
    status: str
    subscription_status: str
    inn: str | None
    license_number: str | None
    address: str | None
    phone: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TenantSummaryOut(TenantOut):
    children_count: int = 0
    staff_count: int = 0


class TenantAdminOut(BaseModel):
    id: uuid.UUID
    first_name: str | None
    last_name: str | None
    email: str | None
    is_active: bool

    model_config = {"from_attributes": True}


class TenantDetailOut(TenantOut):
    admins: list[TenantAdminOut] = []
    children_count: int = 0
    staff_count: int = 0
    parents_count: int = 0


class TenantAdminCreateRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = None


class TenantStatusUpdateRequest(BaseModel):
    status: str = Field(pattern="^(active|suspended)$")


class TenantAdminUpdateRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    phone: str | None = None
    is_active: bool | None = None


class PlatformSummaryOut(BaseModel):
    total_tenants: int
    active_tenants: int
    suspended_tenants: int
    total_children: int
    total_staff: int
    total_parents: int
    month: str
    monthly_revenue: str
