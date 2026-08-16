import uuid

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.cookies import clear_refresh_cookie, set_refresh_cookie
from app.core.database import get_db
from app.core.deps import get_current_claims, get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.users.repository import get_by_id
from app.modules.users.schemas import (
    AccessTokenResponse,
    LoginRequest,
    LoginResponse,
    LoginVerifyRequest,
    NurseCreateRequest,
    OtpRequestRequest,
    OtpVerifyRequest,
    ParentCreateRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    TeacherCreateRequest,
    TelegramWebAppAuthRequest,
    TokenResponse,
    UserDetailOut,
    UserOut,
    UserUpdate,
)
from app.modules.users.service import (
    AuthError,
    RateLimitError,
    UserCreateError,
    UserDetailError,
    authenticate_telegram_webapp,
    confirm_password_reset,
    create_nurse,
    create_parent,
    create_teacher,
    get_user_detail,
    list_users_with_groups,
    login,
    refresh_session,
    remove_user,
    request_otp,
    request_password_reset,
    revoke_user_sessions,
    update_user_detail,
    verify_login_code,
    verify_otp,
)

router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/users", tags=["users"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.post("/login", summary="Kirish: email va parol (1-qadam)", response_model=LoginResponse)
async def login_route(
    payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    try:
        result = await login(db, payload.email, payload.password)
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    # Parol bilan kiradigan hamma rol pochtadagi kodni ham tasdiqlaydi, ya'ni
    # amalda bu yerdan "ok" chiqmaydi. Chiqadigan bo'lsa esa cookie shu yerda
    # qo'yilishi kerak: ilgari qo'yilmasdi va o'sha yo'l bilan kirgan odam
    # yarim soatdan keyin sessiyasini yangilay olmay qolardi.
    refresh_token = result.pop("refresh_token", None)
    if refresh_token is not None:
        set_refresh_cookie(response, refresh_token)
    return LoginResponse(**result)


@router.post("/login/verify", summary="Kirish: pochtadagi kodni tasdiqlash (2-qadam)", response_model=TokenResponse)
async def login_verify_route(
    payload: LoginVerifyRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    try:
        tokens = await verify_login_code(db, email=payload.email, code=payload.code)
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    set_refresh_cookie(response, tokens["refresh_token"])
    return TokenResponse(access_token=tokens["access_token"])


@router.post("/refresh", summary="Access tokenni yangilash", response_model=AccessTokenResponse)
async def refresh_route(
    payload: RefreshRequest | None = None,
    refresh_cookie: str | None = Cookie(default=None, alias=settings.refresh_cookie_name),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Refresh token cookie'dan olinadi.

    Tana orqali yuborish ham qoldirilgan: bot skriptlari va sinov vositalari
    brauzersiz ishlaydi, ularda cookie yo'q.
    """
    token = refresh_cookie or (payload.refresh_token if payload else None)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessiya topilmadi. Qaytadan kiring."
        )

    try:
        tokens = await refresh_session(db, token)
    except AuthError as exc:
        # Yaroqsiz cookie brauzerda qolib ketmasin — har so'rovda bekorga urinilardi.
        # Javob shu yerda quriladi: HTTPException ko'tarilsa, unga qo'yilgan
        # cookie sarlavhasi yo'qolib ketadi.
        failure = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": str(exc)}
        )
        clear_refresh_cookie(failure)
        return failure

    # Cookie ham yangilanadi — bir soatlik hisob shu yerdan qaytadan boshlanadi.
    # Bunisiz muddat "tegilmagan vaqt" emas, sessiyaning umri bo'lib qolardi.
    success = JSONResponse(content=AccessTokenResponse(access_token=tokens["access_token"]).model_dump())
    set_refresh_cookie(success, tokens["refresh_token"])
    return success


@router.post("/otp/request", summary="Telefon uchun kod so'rash", status_code=status.HTTP_204_NO_CONTENT)
async def otp_request_route(payload: OtpRequestRequest, db: AsyncSession = Depends(get_db)) -> None:
    try:
        await request_otp(db, phone=payload.phone)
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/otp/verify", summary="Telefon kodini tasdiqlash", response_model=TokenResponse)
async def otp_verify_route(
    payload: OtpVerifyRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    try:
        tokens = await verify_otp(db, phone=payload.phone, code=payload.code)
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    set_refresh_cookie(response, tokens["refresh_token"])
    return TokenResponse(access_token=tokens["access_token"])


@router.post("/password-reset/request", summary="Parolni tiklash havolasini so'rash", status_code=status.HTTP_204_NO_CONTENT)
async def password_reset_request_route(
    payload: PasswordResetRequest, db: AsyncSession = Depends(get_db)
) -> None:
    try:
        await request_password_reset(db, email=payload.email)
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc


@router.post("/password-reset/confirm", summary="Yangi parolni o'rnatish", status_code=status.HTTP_204_NO_CONTENT)
async def password_reset_confirm_route(
    payload: PasswordResetConfirm, db: AsyncSession = Depends(get_db)
) -> None:
    try:
        await confirm_password_reset(db, token=payload.token, new_password=payload.new_password)
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/telegram-webapp", summary="Telegram ilovasi orqali kirish", response_model=TokenResponse)
async def telegram_webapp_route(
    payload: TelegramWebAppAuthRequest, response: Response, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    try:
        tokens = await authenticate_telegram_webapp(db, init_data=payload.init_data)
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    set_refresh_cookie(response, tokens["refresh_token"])
    return TokenResponse(access_token=tokens["access_token"])


@router.post("/logout", summary="Chiqish", status_code=status.HTTP_204_NO_CONTENT)
async def logout_route(response: Response, claims: dict = Depends(get_current_claims)) -> None:
    """Chiqishda sessiyani ikki tomondan yopadi: serverdagi refresh tokenlarni
    bekor qiladi va brauzerdagi cookie'ni o'chiradi.

    Bunisiz "Chiqish" faqat brauzer xotirasini tozalardi — o'g'irlangan token
    muddati tugagunicha ishlayverardi.
    """
    await revoke_user_sessions(uuid.UUID(claims["sub"]))
    clear_refresh_cookie(response)


@router.get("/me", summary="Joriy foydalanuvchi", response_model=UserOut)
async def me_route(
    claims: dict = Depends(get_current_claims), db: AsyncSession = Depends(get_db)
) -> UserOut:
    user = await get_by_id(db, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active:
        # Nofaol qilingan hisob amaldagi access token bilan ham ishlay olmasligi kerak.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Hisobingiz faol emas"
        )
    return user


@users_router.post(
    "/teachers",
    summary="Tarbiyachi qo'shish",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def create_teacher_route(
    payload: TeacherCreateRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    try:
        return await create_teacher(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except UserCreateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@users_router.post(
    "/nurses",
    summary="Hamshira qo'shish",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def create_nurse_route(
    payload: NurseCreateRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    try:
        return await create_nurse(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except UserCreateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@users_router.post(
    "/parents",
    summary="Ota-ona qo'shish",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def create_parent_route(
    payload: ParentCreateRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    try:
        return await create_parent(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except UserCreateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@users_router.get(
    "",
    summary="Foydalanuvchilar ro'yxati",
    response_model=list[UserOut],
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def list_users_route(
    role: str | None = None,
    is_active: bool | None = None,
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> list[UserOut]:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return await list_users_with_groups(
        db, tenant_id=uuid.UUID(tenant_id), role=role, is_active=is_active, limit=limit, offset=offset
    )


@users_router.get(
    "/{user_id}",
    summary="Foydalanuvchi ma'lumotlari",
    response_model=UserDetailOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def get_user_route(
    user_id: uuid.UUID,
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> UserDetailOut:
    try:
        return await get_user_detail(db, tenant_id=_require_tenant(tenant_id), user_id=user_id)
    except UserDetailError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@users_router.patch(
    "/{user_id}",
    summary="Foydalanuvchini tahrirlash",
    response_model=UserDetailOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def update_user_route(
    user_id: uuid.UUID,
    payload: UserUpdate,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> UserDetailOut:
    try:
        return await update_user_detail(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            user_id=user_id,
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except UserDetailError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UserCreateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@users_router.delete(
    "/{user_id}",
    summary="Foydalanuvchini o'chirish",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def delete_user_route(
    user_id: uuid.UUID,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> None:
    if str(user_id) == claims["sub"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="O'zingizni o'chira olmaysiz")
    try:
        await remove_user(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            user_id=user_id,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except UserDetailError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
