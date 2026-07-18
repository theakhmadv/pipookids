import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class MessageCreate(BaseModel):
    scope: str = Field(pattern="^(tenant|group|individual)$")
    content: str = Field(min_length=1, max_length=4000)
    target_group_id: uuid.UUID | None = None
    target_parent_email: EmailStr | None = None


class MessageOut(BaseModel):
    id: uuid.UUID
    sender_id: uuid.UUID
    scope: str
    content: str
    target_group_id: uuid.UUID | None
    target_user_id: uuid.UUID | None
    sent_at: datetime

    model_config = {"from_attributes": True}


class TelegramLinkOut(BaseModel):
    deep_link: str
    expires_in_minutes: int
