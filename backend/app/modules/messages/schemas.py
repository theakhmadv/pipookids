import uuid
from datetime import datetime

from pydantic import BaseModel, Field

# `+` ixtiyoriy — bazada raqam `998901234567` ko'rinishida yotadi va bu yerga
# ham o'sha ko'rinishda kelishi mumkin. Qabul qilingach `normalize_phone` dan
# o'tadi. Batafsil izoh: `app/modules/users/schemas.py`.
PHONE_PATTERN = r"^\+?998\d{9}$"


class MessageCreate(BaseModel):
    scope: str = Field(pattern="^(tenant|group|individual)$")
    content: str = Field(min_length=1, max_length=4000)
    target_group_id: uuid.UUID | None = None
    target_parent_phone: str | None = Field(default=None, pattern=PHONE_PATTERN)


class MessageOut(BaseModel):
    id: uuid.UUID
    sender_id: uuid.UUID
    scope: str
    content: str
    target_group_id: uuid.UUID | None
    target_user_id: uuid.UUID | None
    sent_at: datetime

    model_config = {"from_attributes": True}
