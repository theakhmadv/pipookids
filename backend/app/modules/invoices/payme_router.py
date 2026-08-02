import base64
import binascii
import hmac
import logging

from fastapi import APIRouter, BackgroundTasks, Header, Request
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import async_session_maker
from app.modules.invoices.payme_schemas import (
    ERR_INSUFFICIENT_PRIVILEGE,
    ERR_METHOD_NOT_FOUND,
    ERR_UNABLE_TO_PERFORM,
    PaymeError,
)
from app.modules.invoices.payme_service import (
    cancel_transaction,
    check_perform_transaction,
    check_transaction,
    create_transaction,
    get_statement,
    perform_transaction,
)

logger = logging.getLogger("pipookids.payme")

router = APIRouter(prefix="/payme", tags=["payme"])

METHODS = {
    "CheckPerformTransaction": check_perform_transaction,
    "CreateTransaction": create_transaction,
    "PerformTransaction": perform_transaction,
    "CancelTransaction": cancel_transaction,
    "CheckTransaction": check_transaction,
    "GetStatement": get_statement,
}


def _verify_auth(authorization: str | None) -> bool:
    if not authorization or not authorization.startswith("Basic ") or not settings.payme_key:
        return False
    try:
        decoded = base64.b64decode(authorization.removeprefix("Basic ")).decode()
    except (binascii.Error, ValueError):
        return False
    login, _, key = decoded.partition(":")
    if login != "Paycom":
        return False
    if settings.payme_key and hmac.compare_digest(key, settings.payme_key):
        return True
    # Sinov kaliti Payme kabinetida ochiqroq turadi va uni bilgan har kim invoysni
    # "to'langan" holatiga o'tkaza olardi. Shu sababli production'da qabul qilinmaydi.
    if settings.payme_test_key and not settings.is_production:
        if hmac.compare_digest(key, settings.payme_test_key):
            return True
    return False


@router.post("/webhook", summary="Payme JSON-RPC webhook")
async def payme_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    authorization: str | None = Header(default=None),
) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}

    request_id = body.get("id")
    method = body.get("method")
    params = body.get("params") or {}
    if not isinstance(params, dict):
        params = {}

    if not _verify_auth(authorization):
        return JSONResponse(
            {
                "error": {
                    "code": ERR_INSUFFICIENT_PRIVILEGE,
                    "message": {"uz": "Ruxsat yo'q", "ru": "Недостаточно прав", "en": "Insufficient privilege"},
                },
                "id": request_id,
            }
        )

    handler = METHODS.get(method)
    if handler is None:
        return JSONResponse(
            {
                "error": {
                    "code": ERR_METHOD_NOT_FOUND,
                    "message": {"uz": "Metod topilmadi", "ru": "Метод не найден", "en": "Method not found"},
                },
                "id": request_id,
            }
        )

    async with async_session_maker() as db:
        try:
            if method == "PerformTransaction":
                result = await perform_transaction(db, params, background_tasks=background_tasks)
            else:
                result = await handler(db, params)
        except PaymeError as exc:
            return JSONResponse({"error": {"code": exc.code, "message": exc.message}, "id": request_id})
        except Exception:
            # Kutilmagan xato ham JSON-RPC formatida qaytarilishi kerak — aks holda
            # Payme javobni tushunmaydi. Tranzaksiya holati o'zgarmagan bo'lishi uchun
            # sessiya bekor qilinadi; Payme so'rovni qayta yuboradi.
            logger.exception("Payme webhook xatosi (method=%s)", method)
            await db.rollback()
            return JSONResponse(
                {
                    "error": {
                        "code": ERR_UNABLE_TO_PERFORM,
                        "message": {
                            "uz": "Amalni bajarib bo'lmadi",
                            "ru": "Не удалось выполнить операцию",
                            "en": "Unable to perform operation",
                        },
                    },
                    "id": request_id,
                }
            )

    return JSONResponse({"result": result, "id": request_id})
