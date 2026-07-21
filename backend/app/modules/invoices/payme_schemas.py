from typing import Any

from pydantic import BaseModel


class PaymeRpcRequest(BaseModel):
    method: str
    params: dict[str, Any] = {}
    id: int | str | None = None


class PaymeError(Exception):
    """Payme JSON-RPC xatosi. `code` — Payme spetsifikatsiyasidagi standart xato kodi."""

    def __init__(self, code: int, message_uz: str, message_ru: str = "", message_en: str = "") -> None:
        self.code = code
        self.message = {
            "uz": message_uz,
            "ru": message_ru or message_uz,
            "en": message_en or message_uz,
        }
        super().__init__(message_uz)


# Payme standart xato kodlari (ochiq hujjatlashtirilgan spetsifikatsiya)
ERR_INSUFFICIENT_PRIVILEGE = -32504
ERR_INVALID_PARAMS = -32602
ERR_METHOD_NOT_FOUND = -32601
ERR_TRANSACTION_NOT_FOUND = -31003
ERR_UNABLE_TO_PERFORM = -31008
ERR_UNABLE_TO_CANCEL = -31007
# -31050..-31099 oralig'i merchant tomonidan "account" (invoice) xatolari uchun ajratilgan
ERR_INVOICE_NOT_FOUND = -31050
ERR_INVOICE_ALREADY_PAID = -31051
ERR_INVOICE_HAS_PENDING_TRANSACTION = -31052
ERR_INVOICE_CANCELLED = -31053
ERR_INCORRECT_AMOUNT = -31001
