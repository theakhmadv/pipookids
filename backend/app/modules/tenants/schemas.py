import uuid

from pydantic import BaseModel, EmailStr, Field


class TenantOnboardRequest(BaseModel):
    tenant_name: str = Field(min_length=2, max_length=255)
    admin_email: EmailStr
    admin_phone: str | None = None
    admin_password: str = Field(min_length=8, max_length=128)


class TenantOut(BaseModel):
    id: uuid.UUID
    name: str
    plan: str
    status: str

    model_config = {"from_attributes": True}


class TenantOnboardResponse(BaseModel):
    tenant: TenantOut
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
