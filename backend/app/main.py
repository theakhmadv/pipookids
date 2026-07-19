from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.modules.attendance.router import router as attendance_router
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
    allow_origins=["*"],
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


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
