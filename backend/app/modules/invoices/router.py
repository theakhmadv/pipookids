import uuid
from decimal import Decimal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_claims, require_roles
from app.core.roles import Role
from app.modules.invoices.payme_service import build_checkout_url
from app.modules.invoices.schemas import (
    CheckoutOut,
    InvoiceBulkGenerateOut,
    InvoiceBulkGenerateRequest,
    InvoiceCancelRequest,
    InvoiceCreate,
    InvoiceDetailOut,
    InvoiceOut,
    InvoiceUpdateAmountRequest,
    RecordManualPaymentRequest,
    RejectPaymentRequest,
)
from app.modules.invoices.service import (
    InvoiceError,
    add_invoice,
    cancel_invoice_by_id,
    confirm_manual_payment,
    generate_monthly_invoices,
    get_invoice_detail,
    get_invoices_for_claims,
    record_manual_payment,
    reject_manual_payment,
    update_invoice_amount_by_id,
)

router = APIRouter(prefix="/invoices", tags=["invoices"])

# Nima uchun to'lov ochilmasligini ota-onaning o'z tilida aytadi — "holat
# mos emas" degan javob unga hech narsa bermaydi.
CHECKOUT_BLOCKED_REASONS = {
    "paid": "Bu invoys allaqachon to'langan",
    "cancelled": "Bu invoys bekor qilingan",
    "pending_confirmation": "Bu invoys bo'yicha to'lov tasdiqlanishini kutmoqda",
}


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.post(
    "",
    summary="Qo'shimcha hisob yaratish",
    response_model=InvoiceOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def create_invoice_route(
    payload: InvoiceCreate,
    background_tasks: BackgroundTasks,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> InvoiceOut:
    try:
        return await add_invoice(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
            background_tasks=background_tasks,
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/generate",
    summary="Oylik hisoblarni generatsiya qilish",
    response_model=InvoiceBulkGenerateOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def generate_invoices_route(
    payload: InvoiceBulkGenerateRequest,
    background_tasks: BackgroundTasks,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> InvoiceBulkGenerateOut:
    try:
        result = await generate_monthly_invoices(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
            background_tasks=background_tasks,
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return InvoiceBulkGenerateOut(
        created=[InvoiceOut.model_validate(invoice) for invoice in result.created],
        skipped=result.skipped,
    )


@router.get(
    "",
    summary="Hisoblar ro'yxati",
    response_model=list[InvoiceOut],
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER, Role.PARENT))],
)
async def list_invoices_route(
    period: str | None = Query(None),
    child_id: uuid.UUID | None = Query(None),
    # "Barcha oylar" ko'rinishi uchun yuqori chegara kerak: 150 bola × 12 oy ≈ 1800
    # invoys. Frontend qaytgan son limitga teng bo'lsa foydalanuvchini ogohlantiradi.
    limit: int = Query(200, ge=1, le=3000),
    offset: int = Query(0, ge=0),
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[InvoiceOut]:
    return await get_invoices_for_claims(
        db,
        tenant_id=_require_tenant(claims.get("tenant_id")),
        role=claims["role"],
        user_id=uuid.UUID(claims["sub"]),
        period=period,
        child_id=child_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{invoice_id}",
    summary="Hisob tafsilotlari",
    response_model=InvoiceDetailOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER, Role.PARENT))],
)
async def get_invoice_route(
    invoice_id: uuid.UUID,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> InvoiceDetailOut:
    try:
        return await get_invoice_detail(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            invoice_id=invoice_id,
            role=claims["role"],
            user_id=uuid.UUID(claims["sub"]),
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/{invoice_id}/cancel",
    summary="Hisobni bekor qilish",
    response_model=InvoiceOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def cancel_invoice_route(
    invoice_id: uuid.UUID,
    payload: InvoiceCancelRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> InvoiceOut:
    try:
        return await cancel_invoice_by_id(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            invoice_id=invoice_id,
            comment=payload.comment,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch(
    "/{invoice_id}/amount",
    summary="Hisob summasini o'zgartirish",
    response_model=InvoiceOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def update_invoice_amount_route(
    invoice_id: uuid.UUID,
    payload: InvoiceUpdateAmountRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> InvoiceOut:
    try:
        return await update_invoice_amount_by_id(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            invoice_id=invoice_id,
            amount=payload.amount,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/{invoice_id}/record-payment",
    summary="Naqd yoki bank to'lovini qayd etish",
    response_model=InvoiceOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER))],
)
async def record_manual_payment_route(
    invoice_id: uuid.UUID,
    payload: RecordManualPaymentRequest,
    background_tasks: BackgroundTasks,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> InvoiceOut:
    try:
        return await record_manual_payment(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            invoice_id=invoice_id,
            role=claims["role"],
            user_id=uuid.UUID(claims["sub"]),
            method=payload.method,
            note=payload.note,
            paid_date=payload.paid_date,
            amount=payload.amount,
            background_tasks=background_tasks,
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/{invoice_id}/confirm-payment",
    summary="Qayd etilgan to'lovni tasdiqlash",
    response_model=InvoiceOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def confirm_manual_payment_route(
    invoice_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> InvoiceOut:
    try:
        return await confirm_manual_payment(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            invoice_id=invoice_id,
            actor_user_id=uuid.UUID(claims["sub"]),
            background_tasks=background_tasks,
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/{invoice_id}/reject-payment",
    summary="Qayd etilgan to'lovni rad etish",
    response_model=InvoiceOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def reject_manual_payment_route(
    invoice_id: uuid.UUID,
    payload: RejectPaymentRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> InvoiceOut:
    try:
        return await reject_manual_payment(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            invoice_id=invoice_id,
            comment=payload.comment,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/{invoice_id}/checkout",
    summary="Payme to'lov havolasi",
    response_model=CheckoutOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.PARENT))],
)
async def get_checkout_route(
    invoice_id: uuid.UUID,
    # Bo'lib to'lash uchun: ota-ona to'lamoqchi bo'lgan summa. Ko'rsatilmasa
    # qolgan qarzning hammasi olinadi.
    amount: Decimal | None = Query(None, gt=0),
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> CheckoutOut:
    if not settings.payme_merchant_id:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Payme sozlanmagan")

    try:
        detail = await get_invoice_detail(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            invoice_id=invoice_id,
            role=claims["role"],
            user_id=uuid.UUID(claims["sub"]),
        )
    except InvoiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    # Holat ham tekshiriladi, faqat qoldiq emas.
    #
    # Ilgari bekor qilingan invoysga ham havola berilardi: ota-ona uni bosib
    # Payme'ga o'tardi va xatoni O'SHA YERDA ko'rardi — bog'chaning ilovasi
    # emas, begona to'lov sahifasi "bu hisob mavjud emas" deb turardi.
    # Tasdiqlanishini kutayotgan to'lovli invoys ham shunday: tarbiyachi
    # naqdni qayd etgan, admin hali ko'rmagan — bunda onlayn to'lash bitta
    # qarzni ikki marta to'lashga olib kelishi mumkin.
    if detail.status not in ("pending", "partially_paid"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=CHECKOUT_BLOCKED_REASONS.get(detail.status, "Bu invoys uchun to'lov ochib bo'lmaydi"),
        )

    remaining = detail.amount - detail.paid_amount
    if remaining <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Bu invoys bo'yicha qarz qolmagan"
        )

    pay_amount = remaining if amount is None else amount
    if pay_amount > remaining:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"To'lov summasi qoldiqdan ({remaining:.0f} so'm) katta bo'lishi mumkin emas",
        )

    url = build_checkout_url(invoice_id=detail.id, amount=pay_amount)
    return CheckoutOut(checkout_url=url)
