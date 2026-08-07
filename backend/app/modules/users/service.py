import hmac
import logging
import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.alerts import alert_error
from app.core.config import settings
from app.core.phone import normalize_phone
from app.core.redis import redis_client
from app.core.roles import Role
from app.core.email import send_email
from app.core.security import create_access_token, create_refresh_token, decode_token, hash_password, verify_password
from app.core.telegram import send_telegram_message
from app.core.telegram_auth import verify_telegram_init_data
from app.modules.audit.repository import create_audit_log
from app.modules.children.repository import (
    delete_parent_links_for_parent,
    get_child,
    get_group,
    get_group_for_teacher,
    group_names_by_parent,
    group_names_by_teacher,
    has_father_link,
    link_parent,
    list_children_for_parent,
    set_group_teacher,
)
from app.modules.users.models import User
from app.modules.users.repository import (
    create_user,
    delete_user,
    get_by_email,
    get_by_id,
    get_by_phone,
    get_by_telegram_chat_id,
    list_by_tenant,
    update_user,
)
from app.modules.users.schemas import (
    NurseCreateRequest,
    ParentCreateRequest,
    StaffCreateRequest,
    TeacherCreateRequest,
    UserChildOut,
    UserDetailOut,
    UserOut,
    UserUpdate,
)


logger = logging.getLogger("pipookids.users")


class AuthError(Exception):
    pass


class RateLimitError(AuthError):
    pass


class UserCreateError(Exception):
    pass


MAX_VERIFY_ATTEMPTS = 5
VERIFY_LOCKOUT_SECONDS = 15 * 60


# Urinishlarni sanash — himoya qatlami, tizimning ishlash sharti emas. Redis
# javob bermay qolsa, hamma kirishdan mahrum bo'lgandan ko'ra, cheklovsiz
# davom etgan ma'qul: parol va OTP tekshiruvi baribir o'z joyida qoladi.
# Bunday holat logga yoziladi va monitoring /health orqali ko'radi.
async def _enforce_attempt_limit(scope: str, identifier: str) -> None:
    try:
        locked = await redis_client.get(f"lockout:{scope}:{identifier}")
    except Exception:
        logger.warning("Redis javob bermadi — urinishlar cheklovi vaqtincha o'tkazib yuborildi")
        return

    if locked:
        raise RateLimitError(
            "Juda ko'p noto'g'ri urinish qilindi. Iltimos, 15 daqiqadan so'ng qayta urinib ko'ring."
        )


async def _register_failed_attempt(scope: str, identifier: str) -> None:
    attempts_key = f"attempts:{scope}:{identifier}"
    try:
        attempts = await redis_client.incr(attempts_key)
        if attempts == 1:
            await redis_client.expire(attempts_key, VERIFY_LOCKOUT_SECONDS)
        if attempts >= MAX_VERIFY_ATTEMPTS:
            await redis_client.set(f"lockout:{scope}:{identifier}", "1", ex=VERIFY_LOCKOUT_SECONDS)
    except Exception:
        logger.warning("Redis javob bermadi — muvaffaqiyatsiz urinish qayd etilmadi")


async def _clear_attempts(scope: str, identifier: str) -> None:
    try:
        await redis_client.delete(f"attempts:{scope}:{identifier}", f"lockout:{scope}:{identifier}")
    except Exception:
        logger.warning("Redis javob bermadi — urinishlar hisobi tozalanmadi")


async def _enforce_request_throttle(scope: str, identifier: str, *, limit: int, window_seconds: int) -> None:
    key = f"requests:{scope}:{identifier}"
    try:
        count = await redis_client.incr(key)
        if count == 1:
            await redis_client.expire(key, window_seconds)
    except Exception:
        logger.warning("Redis javob bermadi — so'rovlar cheklovi vaqtincha o'tkazib yuborildi")
        return

    if count > limit:
        raise RateLimitError("Juda ko'p so'rov yuborildi. Iltimos, birozdan so'ng qayta urinib ko'ring.")


async def _create_staff(
    db: AsyncSession, *, tenant_id: uuid.UUID, role: str, payload: StaffCreateRequest
) -> User:
    """Telefon orqali kiradigan xodimni yaratadi (tarbiyachi, hamshira).

    Rolga bog'liq bo'lmagan qism shu yerda: raqamning bandligini tekshirish va
    yozuvni qo'shish. Guruh biriktirish faqat tarbiyachiga tegishli va u
    chaqiruvchida qoladi.
    """
    phone = normalize_phone(payload.phone)
    if await get_by_phone(db, phone) is not None:
        raise UserCreateError("Bu telefon raqami allaqachon ro'yxatdan o'tgan")

    return await create_user(
        db,
        tenant_id=tenant_id,
        role=role,
        first_name=payload.first_name,
        last_name=payload.last_name,
        birth_date=payload.birth_date,
        pinfl=payload.pinfl,
        passport_series=payload.passport_series,
        phone=phone,
    )


async def create_teacher(
    db: AsyncSession, *, tenant_id: uuid.UUID, payload: TeacherCreateRequest, actor_user_id: uuid.UUID
) -> User:
    # Guruh yaratishdan OLDIN tekshiriladi: aks holda mavjud bo'lmagan guruh
    # ko'rsatilganda xodim yaratilib, keyin xato qaytardi.
    group = None
    if payload.group_id is not None:
        group = await get_group(db, tenant_id=tenant_id, group_id=payload.group_id)
        if group is None:
            raise UserCreateError("Guruh topilmadi")

    teacher = await _create_staff(db, tenant_id=tenant_id, role=Role.TEACHER.value, payload=payload)

    if group is not None:
        await set_group_teacher(db, group=group, teacher_id=teacher.id)

    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="user.create_teacher",
        entity_type="user",
        entity_id=teacher.id,
        details={"first_name": teacher.first_name, "last_name": teacher.last_name},
    )
    await db.commit()
    return teacher


async def create_nurse(
    db: AsyncSession, *, tenant_id: uuid.UUID, payload: NurseCreateRequest, actor_user_id: uuid.UUID
) -> User:
    nurse = await _create_staff(db, tenant_id=tenant_id, role=Role.NURSE.value, payload=payload)

    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="user.create_nurse",
        entity_type="user",
        entity_id=nurse.id,
        details={"first_name": nurse.first_name, "last_name": nurse.last_name},
    )
    await db.commit()
    return nurse


async def create_parent(
    db: AsyncSession, *, tenant_id: uuid.UUID, payload: ParentCreateRequest, actor_user_id: uuid.UUID
) -> User:
    # Telefon ixtiyoriy. Berilmasa takrorlanish tekshiruvi ham o'tkazib
    # yuboriladi: ustun `UNIQUE`, lekin Postgres'da NULL'lar bir-biriga
    # to'qnashmaydi, ya'ni telefonsiz ota-onalar istagancha bo'lishi mumkin.
    phone = normalize_phone(payload.phone) if payload.phone else None
    if phone is not None and await get_by_phone(db, phone) is not None:
        raise UserCreateError("Bu telefon raqami allaqachon ro'yxatdan o'tgan")

    # Farzand ham ixtiyoriy — bog'lanmagan ota-ona yaratilaveradi. Tanlangan
    # bo'lsa esa tekshiruvlar avvalgidek qat'iy qoladi.
    if payload.child_id is not None:
        if await get_child(db, tenant_id=tenant_id, child_id=payload.child_id) is None:
            raise UserCreateError("Bola topilmadi")

        if payload.relation == "father" and await has_father_link(db, child_id=payload.child_id):
            raise UserCreateError("Bu farzandga allaqachon otasi biriktirilgan")

    parent = await create_user(
        db,
        tenant_id=tenant_id,
        role=Role.PARENT.value,
        first_name=payload.first_name,
        last_name=payload.last_name,
        middle_name=payload.middle_name,
        birth_date=payload.birth_date,
        pinfl=payload.pinfl,
        passport_series=payload.passport_series,
        phone=phone,
    )

    if payload.child_id is not None:
        await link_parent(db, parent_id=parent.id, child_id=payload.child_id, relation=payload.relation)

    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="user.create_parent",
        entity_type="user",
        entity_id=parent.id,
        details={
            "first_name": parent.first_name,
            "last_name": parent.last_name,
            "child_id": str(payload.child_id) if payload.child_id is not None else None,
        },
    )
    await db.commit()
    return parent


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    await _enforce_attempt_limit("password", email)

    user = await get_by_email(db, email)
    if (
        user is None
        or not user.is_active
        or user.password_hash is None
        or not verify_password(password, user.password_hash)
    ):
        await _register_failed_attempt("password", email)
        raise AuthError("Email yoki parol noto'g'ri")

    await _clear_attempts("password", email)
    return user


def _issue_tokens(user: User) -> dict:
    access_token = create_access_token(
        user_id=str(user.id),
        tenant_id=str(user.tenant_id) if user.tenant_id else None,
        role=user.role,
    )
    refresh_token = create_refresh_token(user_id=str(user.id))
    return {"access_token": access_token, "refresh_token": refresh_token}


LOGIN_OTP_KEY_PREFIX = "login_otp:"
LOGIN_OTP_EXPIRE_MINUTES = 5

# Emailga tasdiqlash kodi yuboriladigan rollar. Parol bilan kiradigan hamma shu
# yerda: bog'cha admini ham super-admin kabi ikki bosqichli kiradi, chunki uning
# hisobi bog'chaning butun ma'lumotiga — bolalar, ota-onalar, pul — kalit beradi.
# Tarbiyachi va ota-ona bu ro'yxatda emas: ular Telegram orqali kod oladi.
EMAIL_OTP_ROLES = {Role.SUPER_ADMIN.value, Role.TENANT_ADMIN.value}

# Parolni bilgan odam kodni qayta-qayta so'rab, pochtani ko'mib tashlamasligi
# (va Resend limitini yeb qo'ymasligi) uchun cheklov. Kodni noto'g'ri kiritib
# qaytadan urinish uchun yetarlicha keng.
LOGIN_OTP_REQUEST_LIMIT = 5
LOGIN_OTP_REQUEST_WINDOW_SECONDS = 10 * 60


async def login(db: AsyncSession, email: str, password: str) -> dict:
    user = await authenticate(db, email, password)

    if user.role in EMAIL_OTP_ROLES:
        await _enforce_request_throttle(
            "login_otp_request",
            email,
            limit=LOGIN_OTP_REQUEST_LIMIT,
            window_seconds=LOGIN_OTP_REQUEST_WINDOW_SECONDS,
        )

        code = f"{secrets.randbelow(1_000_000):06d}"
        await redis_client.set(
            f"{LOGIN_OTP_KEY_PREFIX}{user.email}", code, ex=LOGIN_OTP_EXPIRE_MINUTES * 60
        )
        sent = await send_email(
            user.email,
            f"{settings.brand_name} tasdiqlash kodi",
            f"<p>Tizimga kirish uchun tasdiqlash kodingiz:</p><h2>{code}</h2>"
            f"<p>Kod {LOGIN_OTP_EXPIRE_MINUTES} daqiqa amal qiladi.</p>",
        )
        if not sent:
            # Kod Redis'da allaqachon turibdi — buzilgan narsa faqat YETKAZISH.
            #
            # Ilgari bu yerda xato ko'tarilardi va kirish shu joyda tugardi.
            # Ya'ni Resend o'chsa, kaliti eskirsa yoki hisobi to'xtatilsa,
            # bog'chaning BARCHA adminlari tizimdan butunlay chiqib qolardi va
            # ichkariga boshqa yo'l qolmasdi — email yagona kanal edi.
            #
            # Endi jarayon davom etadi va kod ekrani ochiladi. Bu xavfsizlikni
            # susaytirmaydi: kodni bilmagan odam baribir kira olmaydi, kod esa
            # avvalgidek 5 daqiqada eskiradi va bir marta ishlaydi. Faqat
            # kodni boshqa yo'l bilan olish imkoni qoladi
            # (docs/02 — "Admin tizimga kira olmayapti").
            await alert_error(
                source="login",
                context=f"tasdiqlash kodi yuborilmadi ({user.email})",
                exc=RuntimeError("send_email muvaffaqiyatsiz tugadi"),
            )
        return {"status": "verification_required", "code_delivered": sent}

    return {"status": "ok", **_issue_tokens(user)}


async def verify_login_code(db: AsyncSession, *, email: str, code: str) -> dict:
    await _enforce_attempt_limit("login_otp", email)

    key = f"{LOGIN_OTP_KEY_PREFIX}{email}"
    stored_code = await redis_client.get(key)
    if stored_code is None or not hmac.compare_digest(stored_code, code):
        await _register_failed_attempt("login_otp", email)
        raise AuthError("Kod noto'g'ri yoki muddati o'tgan")

    await redis_client.delete(key)
    await _clear_attempts("login_otp", email)

    user = await get_by_email(db, email)
    if user is None or not user.is_active or user.role not in EMAIL_OTP_ROLES:
        raise AuthError("Foydalanuvchi topilmadi")

    return _issue_tokens(user)


REVOKED_BEFORE_KEY_PREFIX = "auth:revoked_before:"


async def revoke_user_sessions(user_id: uuid.UUID) -> None:
    """Foydalanuvchining shu paytgacha berilgan barcha refresh tokenlarini bekor qiladi.

    JWT holatsiz bo'lgani uchun tokenning o'zini "o'chirib" bo'lmaydi. Buning
    o'rniga bekor qilingan vaqt Redis'da saqlanadi va undan oldin berilgan
    tokenlar rad etiladi. Kalit refresh token muddatidan keyin o'zi eskiradi.
    """
    # Vaqt soniyaning kasr qismi bilan saqlanadi. Ilgari u butun soniyaga
    # yaxlitlanardi va JWT'ning `iat` i ham soniyalarda bo'lgani uchun, aynan
    # chiqish soniyasida berilgan token "bekor qilingandan oldin emas" deb
    # hisoblanib, ishlab qolaverardi.
    await redis_client.set(
        f"{REVOKED_BEFORE_KEY_PREFIX}{user_id}",
        str(datetime.now(timezone.utc).timestamp()),
        ex=settings.refresh_token_expire_hours * 3600,
    )


async def _is_revoked(user_id: str, issued_at: int | None) -> bool:
    revoked_before = await redis_client.get(f"{REVOKED_BEFORE_KEY_PREFIX}{user_id}")
    if revoked_before is None:
        return False
    if issued_at is None:
        # Eski formatdagi token — ehtiyot yuzasidan bekor qilingan deb hisoblanadi
        return True
    # Shubhali holatda (token chiqish bilan bir soniyada berilgan) token bekor
    # qilingan deb hisoblanadi — xavfsiz tomonga og'ish shu.
    return issued_at < float(revoked_before)


async def refresh_session(db: AsyncSession, refresh_token: str) -> dict:
    """Access tokenni yangilaydi va refresh tokenni ham QAYTA BERADI.

    Refresh token bir soat yashaydi. Agar u faqat kirishda berilsa, o'sha soat
    sessiyaning umri bo'lib qolardi va ishlab o'tirgan odam soat to'lganda
    ishning o'rtasida chiqarib yuborilardi.

    Yangisi har safar berilgani uchun soat "tegilmagan vaqt" ni sanaydi:
    frontend access token eskirganda (30 daqiqa) yoki 401 olganda yangilaydi,
    ya'ni faol ishlash sessiyani uzaytiradi, bir soat jimlik esa uni yopadi.
    """
    try:
        claims = decode_token(refresh_token)
    except Exception as exc:
        raise AuthError("Yaroqsiz yoki muddati o'tgan refresh token") from exc

    if claims.get("type") != "refresh":
        raise AuthError("Refresh token talab qilinadi")

    if await _is_revoked(claims["sub"], claims.get("iat")):
        raise AuthError("Sessiya tugatilgan. Qaytadan kiring.")

    user = await get_by_id(db, uuid.UUID(claims["sub"]))
    # is_active bu yerda ham tekshirilishi shart: aks holda hisobi nofaol qilingan
    # (masalan, ishdan bo'shagan tarbiyachi) foydalanuvchi refresh token muddati
    # tugagunicha yangi access token olib, tizimdan foydalanishda davom etadi.
    if user is None or not user.is_active:
        raise AuthError("Foydalanuvchi topilmadi yoki hisobi faol emas")

    return _issue_tokens(user)


PASSWORD_RESET_KEY_PREFIX = "password_reset:"
PASSWORD_RESET_EXPIRE_MINUTES = 30
PASSWORD_RESET_REQUEST_LIMIT = 3
PASSWORD_RESET_REQUEST_WINDOW_SECONDS = 10 * 60


async def request_password_reset(db: AsyncSession, *, email: str) -> None:
    await _enforce_request_throttle(
        "password_reset",
        email,
        limit=PASSWORD_RESET_REQUEST_LIMIT,
        window_seconds=PASSWORD_RESET_REQUEST_WINDOW_SECONDS,
    )

    user = await get_by_email(db, email)
    if user is None or user.password_hash is None or user.email is None:
        # Email mavjudligini oshkor qilmaslik uchun jim qolamiz
        return

    token = secrets.token_urlsafe(32)
    await redis_client.set(
        f"{PASSWORD_RESET_KEY_PREFIX}{token}", str(user.id), ex=PASSWORD_RESET_EXPIRE_MINUTES * 60
    )

    reset_url = f"{settings.frontend_base_url}/reset-password?token={token}"
    await send_email(
        user.email,
        f"{settings.brand_name}: parolni tiklash",
        "<p>Parolni tiklash uchun quyidagi havolaga o'ting:</p>"
        f'<p><a href="{reset_url}">{reset_url}</a></p>'
        f"<p>Havola {PASSWORD_RESET_EXPIRE_MINUTES} daqiqa amal qiladi. "
        "Agar buni siz so'ramagan bo'lsangiz, xatni e'tiborsiz qoldiring.</p>",
    )


async def confirm_password_reset(db: AsyncSession, *, token: str, new_password: str) -> None:
    key = f"{PASSWORD_RESET_KEY_PREFIX}{token}"
    user_id = await redis_client.get(key)
    if user_id is None:
        raise AuthError("Havola yaroqsiz yoki muddati o'tgan")

    user = await get_by_id(db, uuid.UUID(user_id))
    if user is None:
        raise AuthError("Havola yaroqsiz yoki muddati o'tgan")

    await update_user(db, user=user, password_hash=hash_password(new_password))
    await db.commit()

    # Parol o'zgargach eski sessiyalar ishlashda davom etmasligi kerak — aks holda
    # parolni o'g'irlagan odam tiklashdan keyin ham kirib turaveradi.
    await revoke_user_sessions(user.id)

    await redis_client.delete(key)
    if user.email is not None:
        await _clear_attempts("password", user.email)


OTP_KEY_PREFIX = "otp:"
OTP_REQUEST_LIMIT = 3
OTP_REQUEST_WINDOW_SECONDS = 10 * 60


PHONE_LOGIN_ROLES = {Role.PARENT.value, Role.TEACHER.value, Role.NURSE.value}


async def request_otp(db: AsyncSession, *, phone: str) -> None:
    normalized = normalize_phone(phone)
    await _enforce_request_throttle(
        "otp_request", normalized, limit=OTP_REQUEST_LIMIT, window_seconds=OTP_REQUEST_WINDOW_SECONDS
    )

    user = await get_by_phone(db, normalized)
    if user is None or not user.is_active or user.role not in PHONE_LOGIN_ROLES:
        raise AuthError("Bu raqam ro'yxatdan o'tmagan")

    if user.telegram_chat_id is None:
        raise AuthError(
            "Telegram hisobingiz ulanmagan. Avval botga o'ting, /start bosing va telefon raqamingizni yuboring."
        )

    code = f"{secrets.randbelow(1_000_000):06d}"
    await redis_client.set(f"{OTP_KEY_PREFIX}{normalized}", code, ex=settings.otp_expire_minutes * 60)

    sent = await send_telegram_message(user.telegram_chat_id, f"{settings.brand_name} tasdiqlash kodi: {code}")
    if not sent:
        raise AuthError("Kodni Telegram orqali yuborib bo'lmadi. Botni bloklamaganingizga ishonch hosil qiling.")


async def verify_otp(db: AsyncSession, *, phone: str, code: str) -> dict:
    normalized = normalize_phone(phone)
    await _enforce_attempt_limit("otp", normalized)

    key = f"{OTP_KEY_PREFIX}{normalized}"
    stored_code = await redis_client.get(key)
    if stored_code is None or not hmac.compare_digest(stored_code, code):
        await _register_failed_attempt("otp", normalized)
        raise AuthError("Kod noto'g'ri yoki muddati o'tgan")

    await redis_client.delete(key)
    await _clear_attempts("otp", normalized)

    user = await get_by_phone(db, normalized)
    if user is None or not user.is_active:
        raise AuthError("Bu raqam ro'yxatdan o'tmagan")

    return _issue_tokens(user)


async def authenticate_telegram_webapp(db: AsyncSession, *, init_data: str) -> dict:
    if not settings.telegram_bot_token:
        raise AuthError("Telegram bot sozlanmagan")

    data = verify_telegram_init_data(init_data, bot_token=settings.telegram_bot_token)
    if data is None:
        raise AuthError("Telegram ma'lumotlari yaroqsiz")

    telegram_user = data.get("user")
    if not telegram_user or "id" not in telegram_user:
        raise AuthError("Telegram foydalanuvchisi aniqlanmadi")

    user = await get_by_telegram_chat_id(db, str(telegram_user["id"]))
    if user is None or not user.is_active or user.role not in PHONE_LOGIN_ROLES:
        raise AuthError(
            f"Bu Telegram hisobi {settings.brand_name}'ga ulanmagan. Avval botga /start bosib, "
            "telefon raqamingizni yuboring."
        )

    return _issue_tokens(user)


async def list_users_with_groups(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    role: str | None = None,
    is_active: bool | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[UserOut]:
    """Foydalanuvchilar ro'yxati, har biriga tegishli guruh nomlari bilan.

    Guruhlar ikkita qo'shimcha so'rovda olinadi va xotirada biriktiriladi — har bir
    qator uchun alohida so'rov yuborilsa 250 ta ota-onali ro'yxat 250 ta so'rovga
    aylanardi.
    """
    users = await list_by_tenant(
        db, tenant_id=tenant_id, role=role, is_active=is_active, limit=limit, offset=offset
    )
    if not users:
        return []

    roles_present = {user.role for user in users}
    by_teacher: dict[uuid.UUID, list[str]] = {}
    by_parent: dict[uuid.UUID, list[str]] = {}
    if Role.TEACHER.value in roles_present:
        by_teacher = await group_names_by_teacher(db, tenant_id=tenant_id)
    if Role.PARENT.value in roles_present:
        by_parent = await group_names_by_parent(db, tenant_id=tenant_id)

    results: list[UserOut] = []
    for user in users:
        if user.role == Role.TEACHER.value:
            group_names = by_teacher.get(user.id, [])
        elif user.role == Role.PARENT.value:
            group_names = by_parent.get(user.id, [])
        else:
            group_names = []
        results.append(UserOut.model_validate(user).model_copy(update={"group_names": sorted(group_names)}))
    return results


class UserDetailError(Exception):
    pass


async def get_user_detail(db: AsyncSession, *, tenant_id: uuid.UUID, user_id: uuid.UUID) -> UserDetailOut:
    user = await get_by_id(db, user_id)
    if user is None or user.tenant_id != tenant_id:
        raise UserDetailError("Foydalanuvchi topilmadi")

    group_id: uuid.UUID | None = None
    group_name: str | None = None
    children: list[UserChildOut] = []

    if user.role == Role.TEACHER.value:
        group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=user.id)
        if group is not None:
            group_id = group.id
            group_name = group.name
    elif user.role == Role.PARENT.value:
        kids = await list_children_for_parent(db, tenant_id=tenant_id, parent_id=user.id)
        children = [UserChildOut.model_validate(c) for c in kids]

    return UserDetailOut(
        id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        first_name=user.first_name,
        last_name=user.last_name,
        middle_name=user.middle_name,
        birth_date=user.birth_date,
        pinfl=user.pinfl,
        passport_series=user.passport_series,
        email=user.email,
        phone=user.phone,
        is_active=user.is_active,
        group_id=group_id,
        group_name=group_name,
        children=children,
    )


async def update_user_detail(
    db: AsyncSession, *, tenant_id: uuid.UUID, user_id: uuid.UUID, payload: UserUpdate, actor_user_id: uuid.UUID
) -> UserDetailOut:
    user = await get_by_id(db, user_id)
    if user is None or user.tenant_id != tenant_id:
        raise UserDetailError("Foydalanuvchi topilmadi")

    updates = payload.model_dump(exclude_unset=True)
    group_id_set = "group_id" in updates
    new_group_id = updates.pop("group_id", None)

    if "email" in updates and updates["email"] != user.email:
        if updates["email"] is not None and await get_by_email(db, updates["email"]) is not None:
            raise UserCreateError("Bu email allaqachon ro'yxatdan o'tgan")

    if "phone" in updates:
        normalized = normalize_phone(updates["phone"]) if updates["phone"] else None
        if normalized is not None and normalized != user.phone and await get_by_phone(db, normalized) is not None:
            raise UserCreateError("Bu telefon raqami allaqachon ro'yxatdan o'tgan")
        updates["phone"] = normalized

    await update_user(db, user=user, **updates)

    if group_id_set and user.role == Role.TEACHER.value:
        current_group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=user.id)
        if current_group is not None and (new_group_id is None or current_group.id != new_group_id):
            await set_group_teacher(db, group=current_group, teacher_id=None)
        if new_group_id is not None:
            new_group = await get_group(db, tenant_id=tenant_id, group_id=new_group_id)
            if new_group is None:
                raise UserCreateError("Guruh topilmadi")
            await set_group_teacher(db, group=new_group, teacher_id=user.id)

    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="user.update",
        entity_type="user",
        entity_id=user.id,
        details={k: str(v) for k, v in updates.items()},
    )
    await db.commit()
    return await get_user_detail(db, tenant_id=tenant_id, user_id=user_id)


async def remove_user(
    db: AsyncSession, *, tenant_id: uuid.UUID, user_id: uuid.UUID, actor_user_id: uuid.UUID
) -> None:
    user = await get_by_id(db, user_id)
    if user is None or user.tenant_id != tenant_id:
        raise UserDetailError("Foydalanuvchi topilmadi")

    if user.role == Role.TEACHER.value:
        group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=user.id)
        if group is not None:
            await set_group_teacher(db, group=group, teacher_id=None)
    elif user.role == Role.PARENT.value:
        await delete_parent_links_for_parent(db, parent_id=user.id)

    user_name = {"first_name": user.first_name, "last_name": user.last_name, "role": user.role}

    try:
        await delete_user(db, user=user)
        await create_audit_log(
            db,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action="user.delete",
            entity_type="user",
            entity_id=user_id,
            details=user_name,
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise UserDetailError(
            "Bu foydalanuvchini o'chirib bo'lmaydi, chunki unga tegishli yozuvlar mavjud (masalan, belgilangan davomat)"
        ) from exc
