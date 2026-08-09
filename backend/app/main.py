import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.alerts import alert_unhandled_error
from app.core.config import settings
from app.core.database import async_session_maker
from app.core.openapi import OPENAPI_TAGS, api_description
from app.core.redis import redis_client
from app.core.telegram import close_telegram_session
from app.modules.attendance.router import router as attendance_router
from app.modules.audit.router import router as audit_router
from app.modules.children.router import router as children_router
from app.modules.health.router import router as health_checks_router
from app.modules.invoices.payme_router import router as payme_router
from app.modules.invoices.router import router as invoices_router
from app.modules.messages.router import router as messages_router
from app.modules.nodavlat.router import router as nodavlat_router
from app.modules.reports.router import router as reports_router
from app.modules.tenants.router import router as tenants_router
from app.modules.users.router import router as auth_router
from app.modules.users.router import users_router

logger = logging.getLogger("pipookids.main")

# Swagger'da ko'rinadi. Ilova versiyasi emas — API shartnomasining versiyasi:
# mavjud maydon olib tashlansa yoki majburiy parametr qo'shilsa oshiriladi.
API_VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    # Umumiy Telegram sessiyasi jarayon to'xtaganda toza yopiladi.
    await close_telegram_session()


app = FastAPI(
    title=f"{settings.brand_name} API",
    description=api_description(),
    version=API_VERSION,
    openapi_tags=OPENAPI_TAGS,
    # Marshrutlashga ta'sir qilmaydi — faqat Swagger yasaydigan manzillarga
    # prefiks qo'shadi (sxema fayli va "Try it out" so'rovlari).
    root_path=settings.root_path,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tenants_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(children_router)
app.include_router(attendance_router)
app.include_router(health_checks_router)
app.include_router(messages_router)
app.include_router(invoices_router)
app.include_router(payme_router)
app.include_router(reports_router)
app.include_router(audit_router)
app.include_router(nodavlat_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    await alert_unhandled_error(request, exc)
    return JSONResponse(status_code=500, content={"detail": "Ichki server xatosi"})


@app.get("/health", summary="Tizim sog'ligi", tags=["service"])
async def health() -> JSONResponse:
    """Monitoring shu endpoint'ga tayanadi, shuning uchun u bazani ham tekshiradi.

    Avval faqat {"status": "ok"} qaytarardi — Postgres o'lgan bo'lsa ham "sog'lom"
    deb ko'rsatardi va monitor.sh hech qanday ogohlantirish yubormasdi.
    """
    database = "ok"
    try:
        async with async_session_maker() as db:
            await db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Health-check: bazaga ulanib bo'lmadi")
        database = "unavailable"

    # Redis'siz OTP kodlarini saqlab bo'lmaydi, ya'ni ota-onalar va tarbiyachilar
    # tizimga kira olmaydi. Bu health-check'da ko'rinmasa, monitoring hech narsa
    # sezmaydi va muammo faqat foydalanuvchi shikoyat qilganda ma'lum bo'ladi.
    cache = "ok"
    try:
        await redis_client.ping()
    except Exception:
        logger.exception("Health-check: Redis javob bermadi")
        cache = "unavailable"

    if database != "ok" or cache != "ok":
        return JSONResponse(
            status_code=503, content={"status": "error", "database": database, "cache": cache}
        )

    return JSONResponse({"status": "ok", "database": "ok", "cache": "ok"})
