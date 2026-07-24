from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.alerts import alert_unhandled_error
from app.modules.attendance.router import router as attendance_router
from app.modules.audit.router import router as audit_router
from app.modules.children.router import router as children_router
from app.modules.invoices.payme_router import router as payme_router
from app.modules.invoices.router import router as invoices_router
from app.modules.messages.router import router as messages_router
from app.modules.reports.router import router as reports_router
from app.modules.tenants.router import router as tenants_router
from app.modules.users.router import router as auth_router
from app.modules.users.router import users_router

app = FastAPI(title="PipooKids API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://pipookids.com",
        "http://localhost:3000",
        "http://localhost:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tenants_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(children_router)
app.include_router(attendance_router)
app.include_router(messages_router)
app.include_router(invoices_router)
app.include_router(payme_router)
app.include_router(reports_router)
app.include_router(audit_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    await alert_unhandled_error(request, exc)
    return JSONResponse(status_code=500, content={"detail": "Ichki server xatosi"})


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
