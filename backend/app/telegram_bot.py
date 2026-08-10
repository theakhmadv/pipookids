import asyncio
import logging
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from html import escape as html_escape
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BotCommand,
    BotCommandScopeChat,
    CallbackQuery,
    ErrorEvent,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    MenuButtonWebApp,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)

from sqlalchemy.ext.asyncio import AsyncSession

from app import models_registry  # noqa: F401  (barcha modellarni ro'yxatga oladi)
from app.core.alerts import alert_error
from app.core.config import settings
from app.core.database import async_session_maker
from app.core.phone import normalize_phone
from app.core.redis import redis_client
from app.core.roles import Role
from app.modules.attendance.repository import list_attendance
from app.modules.children.repository import (
    get_child,
    get_group_for_teacher,
    is_parent_of_child,
    list_children,
    list_children_for_parent,
)
from app.modules.health.repository import list_health_checks
from app.modules.invoices.notifications import send_invoice_reminders
from app.modules.invoices.payme_service import build_checkout_url
from app.modules.invoices.repository import get_invoice_by_id_only, list_invoices
from app.modules.nodavlat.service import sync_scheduled
from app.modules.users.repository import (
    get_by_telegram_chat_id,
    list_linked_chat_ids,
    list_linked_parent_chat_ids,
    set_telegram_chat_id,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pipookids.telegram_bot")

TASHKENT_TZ = ZoneInfo("Asia/Tashkent")
REMINDER_HOUR = 10
# Davlat tizimidan davomat nusxasi olinadigan vaqt — kun tugashiga bir
# daqiqa qolganda.
#
# Kun ichida emas, chunki nusxa o'sha kunning YAKUNIY holati bo'lishi kerak:
# bola kunning istalgan paytida skanerdan o'tishi mumkin va moderator
# shubhali suratni keyinroq qabul qiladi yoki rad etadi. Kechroq ham emas —
# yarim tundan keyin so'ralgan sana allaqachon "kecha" bo'lib qoladi.
NODAVLAT_SYNC_HOUR = 23
NODAVLAT_SYNC_MINUTE = 59


def _bugun() -> date:
    """Bugungi kun — Toshkent bo'yicha, server soati bo'yicha emas.

    Server UTC'da yuradi. `date.today()` esa yarim tundan soat 5 gacha
    KECHAGI sanani beradi (UTC+5), ya'ni bot o'sha oynada kechagi davomatni
    va kechagi ko'rikni ko'rsatardi — ilovaning o'zi esa allaqachon yangi
    kunga o'tgan bo'lardi. Belgilash qoidalari ham shu vaqt mintaqasiga
    tayanadi, ya'ni ular bir xil kunni tushunishi shart.
    """
    return datetime.now(TASHKENT_TZ).date()


CONTACT_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
    resize_keyboard=True,
    one_time_keyboard=True,
)

BTN_INVOICES = "🧾 To'lov"
BTN_ATTENDANCE = "📋 Davomat"
BTN_DEBTORS = "💰 Qarzdorlar"
BTN_HEALTH = "🩺 Ko'rik"
BTN_ME = "👤 Men"

PARENT_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BTN_INVOICES), KeyboardButton(text=BTN_ATTENDANCE)], [KeyboardButton(text=BTN_ME)]],
    resize_keyboard=True,
)

# Tarbiyachi ham botga ulanadi (kirish kodlari shu yerga keladi), lekin ilgari
# har bosgan tugmasiga "bu buyruq faqat ota-onalar uchun" javobini olardi.
# Endi u o'z guruhining bugungi davomatini va qarzdorlarini ko'ra oladi.
TEACHER_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BTN_ATTENDANCE), KeyboardButton(text=BTN_DEBTORS)], [KeyboardButton(text=BTN_ME)]],
    resize_keyboard=True,
)

# Hamshira butun bog'chani ko'radi, guruhga biriktirilmagan. Botdan unga
# kerak bo'ladigan yagona narsa — kun o'rtasida "kim hali ko'rikdan
# o'tmagan" degan savolga javob.
NURSE_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BTN_HEALTH)], [KeyboardButton(text=BTN_ME)]],
    resize_keyboard=True,
)

PARENT_COMMANDS = [
    BotCommand(command="tolov", description="To'lov holati"),
    BotCommand(command="davomat", description="Shu oygi davomat"),
    BotCommand(command="men", description="Hisobim haqida"),
    BotCommand(command="help", description="Yordam"),
]

TEACHER_COMMANDS = [
    BotCommand(command="davomat", description="Guruhimning bugungi davomati"),
    BotCommand(command="qarzdorlar", description="Guruhimdagi qarzdorlar"),
    BotCommand(command="men", description="Hisobim haqida"),
    BotCommand(command="help", description="Yordam"),
]

NURSE_COMMANDS = [
    BotCommand(command="korik", description="Bugungi ertalabki ko'rik"),
    BotCommand(command="men", description="Hisobim haqida"),
    BotCommand(command="help", description="Yordam"),
]

COMMANDS_BY_ROLE = {
    Role.PARENT.value: PARENT_COMMANDS,
    Role.TEACHER.value: TEACHER_COMMANDS,
    Role.NURSE.value: NURSE_COMMANDS,
}

KEYBOARDS_BY_ROLE = {
    Role.PARENT.value: PARENT_KEYBOARD,
    Role.TEACHER.value: TEACHER_KEYBOARD,
    Role.NURSE.value: NURSE_KEYBOARD,
}


def _keyboard_for(role: str) -> ReplyKeyboardMarkup | ReplyKeyboardRemove:
    return KEYBOARDS_BY_ROLE.get(role, ReplyKeyboardRemove())


INVOICE_STATUS_LABELS = {
    "pending": "To'lanmagan",
    "partially_paid": "Qisman to'langan",
    "pending_confirmation": "Tasdiqlanishi kutilmoqda",
}

ATTENDANCE_STATUS_LABELS = {
    "present": "Bor ✅",
    "absent": "Yo'q ❌",
    "late": "Kech qoldi ⏱️",
    "excused": "Sababli ℹ️",
}

SKIN_STATUS_LABELS = {"clean": "teri toza", "issue": "teri notoza ⚠️"}

# Ko'rik xabarida ismlar to'liq sanab o'tiladigan chegara. 150 bolali bog'chada
# "hali ko'rikdan o'tmaganlar" ro'yxati butunlay yozilsa, xabar Telegram
# chegarasiga tegadi va o'qib bo'lmaydigan devorga aylanadi.
MAX_HEALTH_NAMES = 20

# /tolov da bir yo'la yuboriladigan invoys xabarlari soni. Qolganini ilovada
# ko'radi — chatni o'nlab xabar bilan ko'mib tashlagandan ko'ra shu ma'qul.
MAX_INVOICE_MESSAGES = 8
INVOICE_MESSAGE_DELAY_SECONDS = 0.4


def _format_som(amount: Decimal) -> str:
    return f"{int(amount):,} so'm".replace(",", " ")


async def _require_linked_user(message: Message, *roles: str):
    """Chatga bog'langan foydalanuvchini qaytaradi va rolini tekshiradi.

    `roles` bo'sh bo'lsa — har qanday bog'langan foydalanuvchi o'tadi.
    Ruxsat yo'q bo'lsa foydalanuvchiga sabab aytiladi va None qaytadi.
    """
    async with async_session_maker() as db:
        user = await get_by_telegram_chat_id(db, str(message.chat.id))

    if user is None:
        await message.answer(
            "Hisobingiz ulanmagan. /start bosing va telefon raqamingizni yuboring."
        )
        return None

    if roles and user.role not in roles:
        await message.answer(
            "Bu buyruq sizning hisobingiz uchun mavjud emas. "
            "Nima qila olishingizni /help ko'rsatadi."
        )
        return None

    return user


async def _require_linked_parent(message: Message):
    return await _require_linked_user(message, Role.PARENT.value)


async def handle_start(message: Message) -> None:
    """Ulanmagan foydalanuvchidan telefon so'raydi, ulanganini shunchaki kutib oladi.

    Ilgari /start har doim kontakt so'rardi va tugmalar panelini kontakt
    tugmasiga almashtirardi — ya'ni allaqachon ulangan ota-ona /start bosib
    qo'ysa, o'z tugmalarini yo'qotardi va qaytadan raqam yuborishga majbur
    bo'lardi.
    """
    async with async_session_maker() as db:
        user = await get_by_telegram_chat_id(db, str(message.chat.id))

    if user is None:
        await message.answer(
            f"Salom! {settings.brand_name} hisobingizni ushbu Telegram bilan bog'lash uchun "
            "telefon raqamingizni yuboring. Kirish kodlari shu yerga keladi.",
            reply_markup=CONTACT_KEYBOARD,
        )
        return

    name = f"{user.first_name or ''} {user.last_name or ''}".strip()
    await message.answer(
        f"Salom, {name}! Hisobingiz allaqachon ulangan.\n\n"
        "Nima qila olishingizni ko'rish uchun /help bosing.",
        reply_markup=_keyboard_for(user.role),
    )


async def handle_contact(message: Message, bot: Bot) -> None:
    if message.contact is None or message.contact.user_id != message.from_user.id:
        await message.answer("Iltimos, o'zingizning kontaktingizni yuboring.")
        return

    phone = normalize_phone(message.contact.phone_number)

    async with async_session_maker() as db:
        user = await set_telegram_chat_id(db, phone=phone, chat_id=str(message.chat.id))

    if user is None:
        await message.answer(
            "Bu raqam bog'cha tizimida topilmadi. Avval bog'cha admini sizni tizimga qo'shishi kerak.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    await bot.set_chat_menu_button(
        chat_id=message.chat.id,
        menu_button=MenuButtonWebApp(
            text="Open",
            web_app=WebAppInfo(url=f"{settings.frontend_base_url}/telegram-app"),
        ),
    )

    commands = COMMANDS_BY_ROLE.get(user.role)
    if commands is not None:
        await bot.set_my_commands(commands, scope=BotCommandScopeChat(chat_id=message.chat.id))

    await message.answer(
        "Hisobingiz muvaffaqiyatli bog'landi!\n\n"
        "Nima qila olishingizni /help ko'rsatadi. Pastdagi \"Open\" tugmasi "
        "to'liq ilovani ochadi.",
        reply_markup=_keyboard_for(user.role),
    )


async def handle_invoices_command(message: Message) -> None:
    user = await _require_linked_parent(message)
    if user is None:
        return

    async with async_session_maker() as db:
        children = await list_children_for_parent(db, tenant_id=user.tenant_id, parent_id=user.id)
        if not children:
            await message.answer("Sizga bog'liq farzand topilmadi.")
            return

        children_by_id = {c.id: c for c in children}
        invoices = await list_invoices(db, tenant_id=user.tenant_id, child_ids=list(children_by_id))

    pending = [inv for inv in invoices if inv.status in INVOICE_STATUS_LABELS]
    if not pending:
        await message.answer("✅ Barcha to'lovlar amalga oshirilgan, qarzdorlik yo'q.")
        return

    # Har invoys alohida xabar bo'lib ketadi (tugmalar shuni talab qiladi).
    # Ikki farzand va bir yillik qarz — bu 24 ta xabar ketma-ket, ya'ni
    # Telegram cheklovi va chatning ko'milishi. Shuning uchun avval umumiy
    # holat, keyin eng eskilaridan boshlab cheklangan soni yuboriladi.
    pending.sort(key=lambda inv: inv.period)
    total_debt = sum(Decimal(inv.amount) - Decimal(inv.paid_amount) for inv in pending)

    if len(pending) > 1:
        await message.answer(
            f"🧾 To'lanmagan hisoblar: <b>{len(pending)}</b> ta\n"
            f"📌 Jami qarz: <b>{_format_som(total_debt)}</b>",
            parse_mode="HTML",
        )

    shown = pending[:MAX_INVOICE_MESSAGES]
    for index, invoice in enumerate(shown):
        child = children_by_id.get(invoice.child_id)
        child_name = f"{child.first_name} {child.last_name}" if child else ""
        remaining = Decimal(invoice.amount) - Decimal(invoice.paid_amount)

        lines = [f"🧾 {child_name}", f"📅 Davr: {invoice.period}"]
        if Decimal(invoice.paid_amount) > 0:
            lines.append(f"💰 Jami: {_format_som(invoice.amount)}")
            lines.append(f"✅ To'langan: {_format_som(invoice.paid_amount)}")
            lines.append(f"📌 Qolgan qarz: {_format_som(remaining)}")
        else:
            lines.append(f"💰 Summa: {_format_som(invoice.amount)}")
        lines.append(f"Holat: {INVOICE_STATUS_LABELS[invoice.status]}")

        reply_markup = None
        if invoice.status in ("pending", "partially_paid") and settings.payme_merchant_id:
            # "To'lash" qolgan qarzni to'liq yopadi. "Bo'lib to'lash" bosilganda
            # bot shu chatning o'zida summani so'raydi — ilova ochilmaydi.
            buttons = [
                [
                    InlineKeyboardButton(
                        text="💳 To'lash",
                        url=build_checkout_url(invoice_id=invoice.id, amount=remaining),
                    )
                ],
                [
                    InlineKeyboardButton(
                        text="✂️ Bo'lib to'lash",
                        callback_data=f"{PARTIAL_CALLBACK_PREFIX}{invoice.id}",
                    )
                ],
            ]
            reply_markup = InlineKeyboardMarkup(inline_keyboard=buttons)

        await message.answer("\n".join(lines), reply_markup=reply_markup)
        # Bitta chatga ketma-ket yuborishda Telegram sekundiga ~1 ta xabarni
        # bemalol o'tkazadi; bu pauza 429 ga tegib ketmaslik uchun.
        if index < len(shown) - 1:
            await asyncio.sleep(INVOICE_MESSAGE_DELAY_SECONDS)

    if len(pending) > len(shown):
        await message.answer(
            f"Yana {len(pending) - len(shown)} ta hisob bor. Hammasini ko'rish uchun "
            "pastdagi \"Open\" tugmasi orqali ilovani oching."
        )


# "Bo'lib to'lash" bosilgandan keyin bot summani kutadi. Qaysi invoys uchun
# kutayotgani shu kalitda saqlanadi — ota-ona javob bermay ketsa, kalit o'zi
# eskiradi va keyingi xabarlar oddiy matn sifatida qabul qilinadi.
PARTIAL_CALLBACK_PREFIX = "partial:"
PARTIAL_WAIT_KEY_PREFIX = "bot:partial_wait:"
PARTIAL_WAIT_TTL_SECONDS = 15 * 60


# Ajratuvchidan keyin 1-2 ta raqam kelib, keyin raqam kelmasa — bu o'nlik kasr
# ("1.5", "1,5", "2.50"). Minglik ajratuvchisida esa har doim 3 ta raqam bo'ladi
# ("1,000,000", "1.500.000"), shuning uchun ular bu naqshga tushmaydi.
DECIMAL_PART = re.compile(r"[.,]\d{1,2}(?!\d)")


def has_decimal_part(text: str | None) -> bool:
    """Matnda o'nlik kasr bormi.

    `parse_amount` raqam bo'lmagan hamma narsani olib tashlaydi, ya'ni "1.5 mln"
    dan "15" qoladi — ota-ona 1 500 000 deb o'ylagan narsa 15 so'mga aylanadi.
    Shuning uchun bunday matn jimgina noto'g'ri talqin qilinmaydi, balki
    butun son so'raladi.
    """
    return bool(text and DECIMAL_PART.search(text))


def parse_amount(text: str | None) -> Decimal | None:
    """Ota-ona yozgan matndan summani ajratadi.

    "1 000 000", "1,000,000", "1000000 so'm" — hammasi bir xil tushuniladi,
    chunki odamlar summani turlicha yozadi. Raqam topilmasa None qaytadi.
    O'nlik kasrni chaqiruvchi `has_decimal_part` bilan oldindan tekshiradi.
    """
    digits = re.sub(r"[^\d]", "", text or "")
    if not digits:
        return None
    return Decimal(digits)


async def load_parent_invoice(db: AsyncSession, user, invoice_id: uuid.UUID):
    """Invoysni yuklaydi va u shu ota-onaga tegishli ekanini tekshiradi.

    Callback ma'lumoti mijoz tomonidan o'zgartirilishi mumkin, shuning uchun
    invoys egasi har safar qaytadan tekshiriladi — boshqa oilaning yoki boshqa
    bog'chaning invoysi ochilmasligi kerak.

    Qaytadi: (invoice, child) yoki (None, None) — begona/topilmagan invoys uchun.
    """
    invoice = await get_invoice_by_id_only(db, invoice_id=invoice_id)
    if invoice is None or invoice.tenant_id != user.tenant_id:
        return None, None
    if not await is_parent_of_child(db, parent_id=user.id, child_id=invoice.child_id):
        return None, None
    child = await get_child(db, tenant_id=invoice.tenant_id, child_id=invoice.child_id)
    return invoice, child


async def handle_partial_payment_callback(callback: CallbackQuery) -> None:
    """"Bo'lib to'lash" bosilganda — summani shu chatda so'raydi."""
    await callback.answer()

    if callback.message is None:
        return

    user = await _require_linked_parent(callback.message)
    if user is None:
        return

    try:
        invoice_id = uuid.UUID(callback.data.removeprefix(PARTIAL_CALLBACK_PREFIX))
    except ValueError:
        return

    async with async_session_maker() as db:
        invoice, child = await load_parent_invoice(db, user, invoice_id)
    if invoice is None:
        await callback.message.answer("Bu invoys topilmadi.")
        return

    remaining = Decimal(invoice.amount) - Decimal(invoice.paid_amount)
    if invoice.status not in ("pending", "partially_paid") or remaining <= 0:
        await callback.message.answer("Bu invoys bo'yicha qarz qolmagan.")
        return

    # Qaysi invoys uchun summa kutilayotgani Redis'da saqlanadi. Uni yozib
    # bo'lmasa, ota-onadan summa so'ramaymiz — aks holda u yozadi-yu, bot
    # nimaga tegishli ekanini eslay olmay, javobsiz qoladi.
    try:
        await redis_client.set(
            f"{PARTIAL_WAIT_KEY_PREFIX}{callback.message.chat.id}",
            str(invoice.id),
            ex=PARTIAL_WAIT_TTL_SECONDS,
        )
    except Exception:
        logger.warning("Redis javob bermadi — bo'lib to'lash boshlanmadi (chat_id=%s)", callback.message.chat.id)
        await callback.message.answer(
            "Hozir bo'lib to'lashni boshlab bo'lmadi. Birozdan so'ng qayta urinib ko'ring "
            "yoki \"💳 To'lash\" tugmasi orqali to'liq to'lang."
        )
        return

    child_name = f"{child.first_name} {child.last_name}" if child else ""
    await callback.message.answer(
        f"✂️ <b>{html_escape(child_name)}</b> — {invoice.period}\n"
        f"📌 Qolgan qarz: <b>{_format_som(remaining)}</b>\n\n"
        "Qancha to'lamoqchisiz? Summani raqamlarda yozib yuboring.\n"
        f"Masalan: <code>{int(remaining) // 2}</code>\n\n"
        "Bekor qilish uchun /tolov bosing.",
        parse_mode="HTML",
    )


async def _clear_partial_wait(key: str) -> None:
    """Bo'lib to'lash kutuvini tozalaydi. Redis javob bermasa ham jarayon
    to'xtamasligi kerak — kalit o'zi 15 daqiqada eskiradi.

    Ilgari bu yerda `redis_client.delete` o'rniga funksiyaning o'zi chaqirilardi.
    Cheksiz rekursiya `RecursionError` beradi, uni esa quyidagi `except` yutib
    yuborardi — ya'ni xato ko'rinmasdi, lekin kalit hech qachon o'chmasdi.
    Natijada ota-ona summani yozib havolani olgach, bot yana 15 daqiqa summa
    kutib turardi va uning har bir xabarini to'lov summasi deb o'qirdi.
    """
    try:
        await redis_client.delete(key)
    except Exception:
        logger.warning("Redis javob bermadi — bo'lib to'lash kutuvi tozalanmadi")


async def handle_partial_amount(message: Message) -> None:
    """Ota-ona summani yozganda — o'sha summa uchun to'lov havolasini beradi.

    Bot summa kutmayotgan bo'lsa, xabar e'tiborsiz qoldiriladi.
    """
    key = f"{PARTIAL_WAIT_KEY_PREFIX}{message.chat.id}"
    # Bu handler HAR BIR matn xabarida ishlaydi. Redis javob bermay qolsa,
    # himoyasiz `get` butun erkin matnli suhbatni buzardi — har bir xabarga
    # xato. Bo'lib to'lash imkoniyati vaqtincha yo'qolgani ma'qul.
    try:
        raw_invoice_id = await redis_client.get(key)
    except Exception:
        logger.warning("Redis javob bermadi — bo'lib to'lash kutuvi o'qilmadi (chat_id=%s)", message.chat.id)
        return
    if raw_invoice_id is None:
        return

    user = await _require_linked_parent(message)
    if user is None:
        return

    if has_decimal_part(message.text):
        await message.answer(
            "Summani so'mda, butun son bilan yozing — vergul yoki nuqtasiz.\n"
            "Masalan, 1,5 million uchun: 1500000"
        )
        return

    amount = parse_amount(message.text)
    if amount is None:
        await message.answer("Summani faqat raqamlarda yozing. Masalan: 500000")
        return

    async with async_session_maker() as db:
        invoice, _ = await load_parent_invoice(db, user, uuid.UUID(raw_invoice_id))
    if invoice is None:
        await _clear_partial_wait(key)
        await message.answer("Bu invoys topilmadi.")
        return

    # Qoldiq oradan o'tgan vaqtda o'zgargan bo'lishi mumkin — qaytadan tekshiriladi.
    remaining = Decimal(invoice.amount) - Decimal(invoice.paid_amount)
    if invoice.status not in ("pending", "partially_paid") or remaining <= 0:
        await _clear_partial_wait(key)
        await message.answer("Bu invoys bo'yicha qarz qolmagan.")
        return

    if amount <= 0:
        await message.answer("Summa noldan katta bo'lishi kerak.")
        return
    if amount > remaining:
        await message.answer(
            f"Summa qolgan qarzdan ({_format_som(remaining)}) katta bo'lishi mumkin emas.\n"
            "Kichikroq summa yozing."
        )
        return

    await _clear_partial_wait(key)

    await message.answer(
        f"💳 To'lov: <b>{_format_som(amount)}</b>\n"
        f"To'lagandan keyin qoldiq: {_format_som(remaining - amount)}",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=f"💳 {_format_som(amount)} to'lash",
                        url=build_checkout_url(invoice_id=invoice.id, amount=amount),
                    )
                ]
            ]
        ),
    )


async def handle_attendance_command(message: Message) -> None:
    """Davomat — rolga qarab turlicha.

    Ota-onaga: o'z farzandlarining shu oygi davomati.
    Tarbiyachiga: o'z guruhining bugungi holati — u kun davomida telefon
    yonida bo'ladi, kompyuter oldida emas.
    """
    user = await _require_linked_user(message, Role.PARENT.value, Role.TEACHER.value)
    if user is None:
        return

    if user.role == Role.TEACHER.value:
        await _send_teacher_attendance(message, user)
        return

    today = _bugun()
    month_start = today.replace(day=1)

    async with async_session_maker() as db:
        children = await list_children_for_parent(db, tenant_id=user.tenant_id, parent_id=user.id)
        if not children:
            await message.answer("Sizga bog'liq farzand topilmadi.")
            return

        children_by_id = {c.id: c for c in children}
        records = await list_attendance(
            db, tenant_id=user.tenant_id, child_ids=list(children_by_id), date_from=month_start, date_to=today
        )

    if not records:
        await message.answer("Bu oy uchun hali davomat belgilanmagan.")
        return

    by_child: dict[uuid.UUID, list] = {}
    for record in records:
        by_child.setdefault(record.child_id, []).append(record)

    lines: list[str] = []
    for child_id, child_records in by_child.items():
        child = children_by_id.get(child_id)
        child_name = html_escape(f"{child.first_name} {child.last_name}") if child else ""
        lines.append(f"👶 <b>{child_name}</b>")
        for record in sorted(child_records, key=lambda r: r.date):
            label = ATTENDANCE_STATUS_LABELS.get(record.status, record.status)
            lines.append(f"{record.date.strftime('%d.%m')} — {label}")
        lines.append("")

    await message.answer("\n".join(lines).strip(), parse_mode="HTML")


async def _send_teacher_attendance(message: Message, user) -> None:
    """Tarbiyachining guruhi bo'yicha bugungi davomat."""
    today = _bugun()

    async with async_session_maker() as db:
        group = await get_group_for_teacher(db, tenant_id=user.tenant_id, teacher_id=user.id)
        if group is None:
            await message.answer("Sizga hali guruh biriktirilmagan. Bog'cha adminiga murojaat qiling.")
            return

        children = await list_children(db, tenant_id=user.tenant_id, group_id=group.id, is_active=True)
        if not children:
            await message.answer(f"«{group.name}» guruhida faol bola yo'q.")
            return

        records = await list_attendance(
            db,
            tenant_id=user.tenant_id,
            child_ids=[c.id for c in children],
            date_from=today,
            date_to=today,
        )

    status_by_child = {r.child_id: r.status for r in records}
    marked = [c for c in children if c.id in status_by_child]

    lines = [
        f"📋 <b>{html_escape(group.name)}</b> — {today.strftime('%d.%m.%Y')}",
        f"Belgilangan: {len(marked)}/{len(children)}",
        "",
    ]
    for child in children:
        status = status_by_child.get(child.id)
        label = ATTENDANCE_STATUS_LABELS.get(status, status) if status else "— belgilanmagan"
        lines.append(f"{html_escape(child.first_name)} {html_escape(child.last_name)} — {label}")

    if len(marked) < len(children):
        lines.append("")
        lines.append("Belgilash uchun pastdagi \"Open\" tugmasi orqali ilovani oching.")

    await message.answer("\n".join(lines), parse_mode="HTML")


async def handle_debtors_command(message: Message) -> None:
    """Tarbiyachining guruhidagi qarzdorlar — kim bilan gaplashish kerakligi."""
    user = await _require_linked_user(message, Role.TEACHER.value)
    if user is None:
        return

    async with async_session_maker() as db:
        group = await get_group_for_teacher(db, tenant_id=user.tenant_id, teacher_id=user.id)
        if group is None:
            await message.answer("Sizga hali guruh biriktirilmagan. Bog'cha adminiga murojaat qiling.")
            return

        children = await list_children(db, tenant_id=user.tenant_id, group_id=group.id, is_active=True)
        if not children:
            await message.answer(f"«{group.name}» guruhida faol bola yo'q.")
            return

        children_by_id = {c.id: c for c in children}
        invoices = await list_invoices(db, tenant_id=user.tenant_id, child_ids=list(children_by_id))

    debt_by_child: dict[uuid.UUID, Decimal] = {}
    for invoice in invoices:
        if invoice.status not in ("pending", "partially_paid"):
            continue
        remaining = Decimal(invoice.amount) - Decimal(invoice.paid_amount)
        if remaining > 0:
            debt_by_child[invoice.child_id] = debt_by_child.get(invoice.child_id, Decimal(0)) + remaining

    if not debt_by_child:
        await message.answer(f"✅ «{group.name}» guruhida qarzdorlik yo'q.")
        return

    # Eng katta qarzdan boshlab — tarbiyachi avval kim bilan gaplashishini ko'rsin.
    ordered = sorted(debt_by_child.items(), key=lambda item: item[1], reverse=True)

    lines = [
        f"💰 <b>{html_escape(group.name)}</b> — qarzdorlar",
        f"Jami: {_format_som(sum(debt_by_child.values()))} ({len(ordered)} ta bola)",
        "",
    ]
    for child_id, debt in ordered:
        child = children_by_id.get(child_id)
        if child is None:
            continue
        name = html_escape(f"{child.first_name} {child.last_name}")
        lines.append(f"{name} — {_format_som(debt)}")

    await message.answer("\n".join(lines), parse_mode="HTML")


def _health_problem_labels(record) -> list[str]:
    """Yozuvdagi diqqatga sazovor holatlar. Hammasi joyida bo'lsa — bo'sh ro'yxat."""
    labels = []
    if record.skin_status == "issue":
        labels.append(SKIN_STATUS_LABELS["issue"])
    if record.temperature_status == "high":
        # Aynan qaysi son o'lchangani muhim: 37.1 bilan 39.4 orasidagi farq
        # "yuqori" so'zida yo'qolib ketardi, hamshiraga esa u qaror uchun kerak.
        labels.append(f"harorat {record.temperature} 🌡️" if record.temperature else "harorat yuqori 🌡️")
    return labels


async def handle_health_command(message: Message) -> None:
    """Hamshiraga: bugungi ko'rikning holati.

    Xabar uch savolga javob beradi va shu tartibda: nechta bola ko'rikdan
    o'tdi, kimda muammo bor, kim qolib ketdi. Ismlar faqat oxirgi ikkitasida
    kerak — sog'lom bolalarning ro'yxati hech qanday qaror talab qilmaydi.
    """
    user = await _require_linked_user(message, Role.NURSE.value)
    if user is None:
        return

    today = _bugun()

    async with async_session_maker() as db:
        children = await list_children(db, tenant_id=user.tenant_id, is_active=True)
        if not children:
            await message.answer("Bog'chada faol bola yo'q.")
            return

        records = await list_health_checks(
            db,
            tenant_id=user.tenant_id,
            child_ids=[c.id for c in children],
            date_from=today,
            date_to=today,
        )

    by_child = {r.child_id: r for r in records}

    # "Ko'rikdan o'tgan" — ikkala ustun ham to'ldirilgan. Yarim to'ldirilgani
    # tugallanmagan ish: bola kelgan, terisi ko'rilgan, harorati esa yo'q.
    done_ids = {
        c.id for c in children if (r := by_child.get(c.id)) and r.skin_status and r.temperature
    }
    pending = [c for c in children if c.id not in done_ids]
    problems = [(c, labels) for c in children if (r := by_child.get(c.id)) and (labels := _health_problem_labels(r))]

    lines = [
        f"🩺 <b>Ertalabki ko'rik</b> — {today.strftime('%d.%m.%Y')}",
        f"Ko'rikdan o'tdi: {len(done_ids)}/{len(children)}",
    ]

    if problems:
        lines += ["", f"⚠️ <b>E'tibor talab qiladi ({len(problems)} ta):</b>"]
        for child, labels in problems[:MAX_HEALTH_NAMES]:
            name = html_escape(f"{child.first_name} {child.last_name}")
            lines.append(f"{name} — {', '.join(labels)}")
        if len(problems) > MAX_HEALTH_NAMES:
            lines.append(f"...va yana {len(problems) - MAX_HEALTH_NAMES} ta")

    if pending:
        lines += ["", f"⏳ <b>Hali ko'rilmagan ({len(pending)} ta):</b>"]
        for child in pending[:MAX_HEALTH_NAMES]:
            lines.append(html_escape(f"{child.first_name} {child.last_name}"))
        if len(pending) > MAX_HEALTH_NAMES:
            lines.append(f"...va yana {len(pending) - MAX_HEALTH_NAMES} ta")
        lines += ["", "Belgilash uchun pastdagi \"Open\" tugmasi orqali ilovani oching."]
    elif not problems:
        lines += ["", "✅ Barcha bolalar ko'rikdan o'tdi, muammo yo'q."]

    await message.answer("\n".join(lines), parse_mode="HTML")


PARENT_HELP = (
    "🧾 <b>To'lov</b> (/tolov) — to'lanmagan hisoblaringiz va to'lash tugmalari.\n"
    "Bir yo'la to'lash qiyin bo'lsa \"✂️ Bo'lib to'lash\" tugmasini bosing.\n\n"
    "📋 <b>Davomat</b> (/davomat) — farzandingizning shu oygi davomati.\n\n"
    "👤 <b>Men</b> (/men) — hisobingiz ma'lumotlari.\n\n"
    "Pastdagi \"Open\" tugmasi to'liq ilovani ochadi."
)

TEACHER_HELP = (
    "📋 <b>Davomat</b> (/davomat) — guruhingizning bugungi holati: kim belgilangan, kim yo'q.\n\n"
    "💰 <b>Qarzdorlar</b> (/qarzdorlar) — guruhingizdagi to'lanmagan qarzlar, eng kattadan boshlab.\n\n"
    "👤 <b>Men</b> (/men) — hisobingiz ma'lumotlari.\n\n"
    "Davomat belgilash va to'lov qayd etish uchun pastdagi \"Open\" tugmasi orqali ilovani oching."
)


NURSE_HELP = (
    "🩺 <b>Ko'rik</b> (/korik) — bugungi ertalabki ko'rik: kim o'tdi, kimda muammo bor, kim qolib ketdi.\n\n"
    "👤 <b>Men</b> (/men) — hisobingiz ma'lumotlari.\n\n"
    "Teri va tana haroratini belgilash uchun pastdagi \"Open\" tugmasi orqali ilovani oching."
)

HELP_BY_ROLE = {
    Role.PARENT.value: PARENT_HELP,
    Role.TEACHER.value: TEACHER_HELP,
    Role.NURSE.value: NURSE_HELP,
}


async def handle_help_command(message: Message) -> None:
    user = await _require_linked_user(message)
    if user is None:
        return

    body = HELP_BY_ROLE.get(user.role, TEACHER_HELP)
    await message.answer(body, parse_mode="HTML", reply_markup=_keyboard_for(user.role))


ROLE_LABELS = {
    Role.PARENT.value: "ota-ona",
    Role.TEACHER.value: "tarbiyachi",
    Role.NURSE.value: "hamshira",
}


async def handle_me_command(message: Message) -> None:
    user = await _require_linked_user(message)
    if user is None:
        return

    role_label = ROLE_LABELS.get(user.role, user.role)
    await message.answer(
        f"👤 {user.first_name} {user.last_name}\n"
        f"📱 +{user.phone}\n\n"
        f"Hisobingiz {role_label} sifatida ulangan."
    )


# Chat-darajasidagi menyularni qayta sinxronlash faqat shu qiymat o'zgarganda
# bajariladi. PARENT_COMMANDS/TEACHER_COMMANDS ro'yxati yoki WebApp manzili
# o'zgarsa — raqamni oshiring.
# 2 — /help qo'shildi va tarbiyachilar o'z buyruqlarini oldi.
# 3 — hamshira roli va uning /korik buyrug'i qo'shildi.
MENU_SYNC_VERSION = "3"
MENU_SYNC_REDIS_KEY = f"bot:menu_sync:{MENU_SYNC_VERSION}"

# Telegram'ning umumiy chegarasi ~30 so'rov/sekund. Startup sinxronizatsiyasi fon
# rejimida ishlaydi, shuning uchun bemalol sekinroq yuritamiz.
MENU_SYNC_DELAY_SECONDS = 0.05


async def _sync_chat_menus(bot: Bot) -> None:
    """Allaqachon bog'langan chatlar uchun buyruqlar menyusi va "Open" tugmasini
    yangilaydi (yangi bog'langanlar buni handle_contact orqali darhol olishadi).

    Ilgari bu har bir botni ishga tushirishda bajarilardi: 250 ta ota-ona uchun
    ~500 ta Telegram chaqiruvi, har deployda 429 xatolar to'plami va sekin startup.
    Endi u faqat menyu tarkibi o'zgarganda bir marta ishlaydi va so'rovlar
    oralig'ida pauza qiladi.
    """
    if await redis_client.get(MENU_SYNC_REDIS_KEY):
        logger.info("Chat menyulari allaqachon sinxronlangan (versiya %s), o'tkazib yuborildi", MENU_SYNC_VERSION)
        return

    async with async_session_maker() as db:
        parent_chat_ids = await list_linked_parent_chat_ids(db)
        teacher_chat_ids = await list_linked_chat_ids(db, roles=[Role.TEACHER.value])
        nurse_chat_ids = await list_linked_chat_ids(db, roles=[Role.NURSE.value])
        all_chat_ids = await list_linked_chat_ids(
            db, roles=[Role.PARENT.value, Role.TEACHER.value, Role.NURSE.value]
        )

    web_app = MenuButtonWebApp(
        text="Open", web_app=WebAppInfo(url=f"{settings.frontend_base_url}/telegram-app")
    )

    for commands, chat_ids in (
        (PARENT_COMMANDS, parent_chat_ids),
        (TEACHER_COMMANDS, teacher_chat_ids),
        (NURSE_COMMANDS, nurse_chat_ids),
    ):
        for chat_id in chat_ids:
            try:
                await bot.set_my_commands(commands, scope=BotCommandScopeChat(chat_id=chat_id))
            except Exception:
                logger.exception("Buyruqlar menyusini o'rnatishda xatolik (chat_id=%s)", chat_id)
            await asyncio.sleep(MENU_SYNC_DELAY_SECONDS)

    for chat_id in all_chat_ids:
        try:
            await bot.set_chat_menu_button(chat_id=chat_id, menu_button=web_app)
        except Exception:
            logger.exception("Menyu tugmasini yangilashda xatolik (chat_id=%s)", chat_id)
        await asyncio.sleep(MENU_SYNC_DELAY_SECONDS)

    await redis_client.set(MENU_SYNC_REDIS_KEY, "1")
    logger.info("Chat menyulari sinxronlandi (%s ta chat)", len(all_chat_ids))


REMINDER_LAST_RUN_KEY = "bot:reminders:last_run_date"
NODAVLAT_SYNC_LAST_RUN_KEY = "bot:nodavlat:last_run_date"


def _seconds_until_daily_run(hour: int, minute: int = 0) -> float:
    now = datetime.now(TASHKENT_TZ)
    next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if next_run <= now:
        next_run += timedelta(days=1)
    return (next_run - now).total_seconds()


async def _send_reminders_once() -> None:
    """Bugungi eslatmalarni yuboradi — agar allaqachon yuborilgan bo'lmasa.

    Oxirgi yuborilgan sana Redis'da saqlanadi. Bu ikki narsani ta'minlaydi:
    bot bir kunda bir necha marta restart bo'lsa eslatma takrorlanmaydi, va
    eslatma vaqtidan keyin restart bo'lsa o'sha kun butunlay o'tkazib
    yuborilmaydi (ilgari shunday bo'lardi — hech qanday xabarsiz).
    """
    today = datetime.now(TASHKENT_TZ).date().isoformat()
    if await redis_client.get(REMINDER_LAST_RUN_KEY) == today:
        return

    await send_invoice_reminders()
    await redis_client.set(REMINDER_LAST_RUN_KEY, today)
    logger.info("Kunlik to'lov eslatmalari yuborildi (%s)", today)


async def _run_daily_reminders_loop() -> None:
    # Ishga tushishda: agar bugungi eslatma vaqti o'tgan bo'lsa-yu, hali
    # yuborilmagan bo'lsa (masalan, bot 10:00 dan keyin qayta ishga tushgan
    # bo'lsa) — darhol yuboriladi.
    if datetime.now(TASHKENT_TZ).hour >= REMINDER_HOUR:
        try:
            await _send_reminders_once()
        except Exception:
            logger.exception("O'tkazib yuborilgan kunlik eslatmalarni yuborishda xatolik")

    while True:
        await asyncio.sleep(_seconds_until_daily_run(REMINDER_HOUR))
        try:
            await _send_reminders_once()
        except Exception:
            logger.exception("Kunlik to'lov eslatmalarini yuborishda xatolik")


async def _sync_nodavlat_once() -> None:
    """Bugungi davomat nusxasini davlat tizimidan oladi — bir kunda bir marta."""
    today = datetime.now(TASHKENT_TZ).date()
    if await redis_client.get(NODAVLAT_SYNC_LAST_RUN_KEY) == today.isoformat():
        return

    await sync_scheduled(today)
    await redis_client.set(NODAVLAT_SYNC_LAST_RUN_KEY, today.isoformat())


async def _run_daily_nodavlat_sync_loop() -> None:
    """Davlat tizimidagi davomatni har kuni kun oxirida ko'chirib oladi.

    Kunning yakuniy holati saqlanadi: bola kunning istalgan paytida
    skanerdan o'tishi mumkin, moderator esa shubhali suratni keyinroq qabul
    qiladi yoki rad etadi. Shu sababli ertalab yoki kunduzi olingan nusxa
    to'liq bo'lmasdi.

    Sinsa, o'sha kun nusxasiz qoladi va uni `POST /nodavlat/sync` orqali
    yoki `app.backfill_nodavlat` skripti bilan qaytadan olsa bo'ladi — bu
    sikl davomatning o'ziga tegmaydi, shuning uchun uzilishi hech narsani
    to'xtatmaydi.
    """
    if not settings.nodavlat_enabled:
        return

    now = datetime.now(TASHKENT_TZ)
    if (now.hour, now.minute) >= (NODAVLAT_SYNC_HOUR, NODAVLAT_SYNC_MINUTE):
        try:
            await _sync_nodavlat_once()
        except Exception:
            logger.exception("O'tkazib yuborilgan nodavlat sinxronlashda xatolik")

    while True:
        await asyncio.sleep(_seconds_until_daily_run(NODAVLAT_SYNC_HOUR, NODAVLAT_SYNC_MINUTE))
        try:
            await _sync_nodavlat_once()
        except Exception:
            logger.exception("Nodavlat davomatini sinxronlashda xatolik")


def _update_chat_id(event: ErrorEvent) -> int | None:
    """Xato bergan yangilanish qaysi chatdan kelganini topadi."""
    update = event.update
    if update.message is not None:
        return update.message.chat.id
    if update.callback_query is not None and update.callback_query.message is not None:
        return update.callback_query.message.chat.id
    return None


def _update_context(event: ErrorEvent) -> str:
    """Ogohlantirishda ko'rinadigan qisqa tavsif: qaysi buyruq buzildi."""
    update = event.update
    if update.message is not None and update.message.text:
        return update.message.text[:40]
    if update.callback_query is not None and update.callback_query.data:
        return f"callback: {update.callback_query.data[:40]}"
    return "noma'lum yangilanish"


async def handle_bot_error(event: ErrorEvent, bot: Bot) -> bool:
    """Handlerdagi har qanday kutilmagan xatoni ushlaydi.

    Bunisiz bot butunlay jim edi: handler xato bersa aiogram uni logga yozardi,
    ota-ona esa hech qanday javob olmasdi va admin ham bilmasdi. Ya'ni buzilgan
    buyruq haftalab shu holatda qolishi mumkin edi — xuddi zaxira va monitoring
    13 kun jimgina o'lgani kabi.

    Endi uch narsa bo'ladi: xato logga tushadi, adminga (cooldown bilan)
    Telegram orqali ogohlantirish ketadi va foydalanuvchi javobsiz qolmaydi.
    """
    await alert_error(source="bot", context=_update_context(event), exc=event.exception)

    chat_id = _update_chat_id(event)
    if chat_id is not None:
        try:
            await bot.send_message(
                chat_id,
                "Kutilmagan xatolik yuz berdi. Birozdan so'ng qayta urinib ko'ring — "
                "muammo saqlansa bog'chaga xabar bering.",
            )
        except Exception:
            logger.exception("Xato haqidagi javobni yuborib bo'lmadi (chat_id=%s)", chat_id)

    return True


def build_dispatcher() -> Dispatcher:
    """Handlerlarni ro'yxatga oladi. Ro'yxat tartibi muhim — pastga qarang."""
    dp = Dispatcher()
    dp.message.register(handle_start, CommandStart())
    dp.message.register(handle_contact, F.contact)
    dp.message.register(handle_help_command, Command("help"))
    dp.message.register(handle_invoices_command, Command("tolov"))
    dp.message.register(handle_attendance_command, Command("davomat"))
    dp.message.register(handle_debtors_command, Command("qarzdorlar"))
    dp.message.register(handle_health_command, Command("korik"))
    dp.message.register(handle_me_command, Command("men"))
    dp.message.register(handle_invoices_command, F.text == BTN_INVOICES)
    dp.message.register(handle_attendance_command, F.text == BTN_ATTENDANCE)
    dp.message.register(handle_debtors_command, F.text == BTN_DEBTORS)
    dp.message.register(handle_health_command, F.text == BTN_HEALTH)
    dp.message.register(handle_me_command, F.text == BTN_ME)

    dp.callback_query.register(
        handle_partial_payment_callback, F.data.startswith(PARTIAL_CALLBACK_PREFIX)
    )
    # Eng oxirida: yuqoridagi tugma matnlari va buyruqlar allaqachon ushlangan
    # bo'ladi, bu yerga faqat erkin matn yetib keladi. Bot summa kutmayotgan
    # bo'lsa, handler jimgina qaytadi.
    dp.message.register(handle_partial_amount, F.text)

    dp.errors.register(handle_bot_error)
    return dp


# Telegram nginx orqali shu manzilga yangilanish yuboradi. Manzilning o'zi sir
# emas — himoya `telegram_webhook_secret` sarlavhasida.
WEBHOOK_PATH = "/tg/webhook"

# Bot faqat shu ikkisini ishlatadi. Ro'yxatni cheklash Telegram'dan keladigan
# keraksiz yangilanishlarni (chat a'zolari o'zgarishi, tahrirlangan xabarlar)
# umuman kesib tashlaydi.
ALLOWED_UPDATES = ["message", "callback_query"]


async def _run_polling(bot: Bot, dp: Dispatcher) -> None:
    # Ilgari webhook o'rnatilgan bo'lsa, polling 409 bilan qulaydi. Shuning
    # uchun rejimni orqaga qaytarish har doim ishlashi kerak.
    await bot.delete_webhook(drop_pending_updates=False)
    logger.info("%s Telegram bot ishga tushdi (polling)", settings.brand_name)
    await dp.start_polling(bot, allowed_updates=ALLOWED_UPDATES)


def build_webhook_app(bot: Bot, dp: Dispatcher, *, secret: str):
    """Telegram yangilanishlarini qabul qiladigan aiohttp ilovasini quradi.

    Ishga tushirishdan ajratilgan — shunda uni test ichida ham ko'tarib,
    maxfiy sarlavha tekshiruvini haqiqiy so'rov bilan sinash mumkin.
    """
    from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
    from aiohttp import web

    app = web.Application()

    async def healthz(_: web.Request) -> web.Response:
        """Monitoring uchun. Ilgari bot ishlayotganini faqat konteyner holati
        bilan bilish mumkin edi — jarayon tirik, lekin yangilanishlarni qabul
        qilmayotgan holatni hech kim ko'rmasdi."""
        return web.json_response({"status": "ok", "mode": "webhook"})

    app.router.add_get("/healthz", healthz)

    # secret_token — Telegram har so'rovda qaytaradigan parol. Mos kelmasa
    # SimpleRequestHandler so'rovni 401 bilan rad etadi, ya'ni manzilni bilgan
    # begona odam botga soxta yangilanish yubora olmaydi.
    SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=secret).register(
        app, path=WEBHOOK_PATH
    )
    setup_application(app, dp, bot=bot)
    return app


async def _run_webhook(bot: Bot, dp: Dispatcher) -> None:
    from aiohttp import web

    app = build_webhook_app(bot, dp, secret=settings.telegram_webhook_secret)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=settings.telegram_webhook_port)
    await site.start()

    # Manzil Telegram'ga server tinglay boshlaganidan KEYIN beriladi. Aks holda
    # oradagi bir necha yuz millisekundda kelgan yangilanish "connection
    # refused" bo'lib, Telegram uni qayta yuborishga urinib yurardi.
    url = f"{settings.frontend_base_url.rstrip('/')}{WEBHOOK_PATH}"
    await bot.set_webhook(
        url=url,
        secret_token=settings.telegram_webhook_secret,
        allowed_updates=ALLOWED_UPDATES,
        drop_pending_updates=False,
    )

    logger.info("%s Telegram bot ishga tushdi (webhook: %s)", settings.brand_name, url)
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def main() -> None:
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN sozlanmagan")

    bot = Bot(token=settings.telegram_bot_token)
    dp = build_dispatcher()

    try:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="Open",
                web_app=WebAppInfo(url=f"{settings.frontend_base_url}/telegram-app"),
            )
        )
    except Exception:
        logger.exception("Global menyu tugmasini o'rnatishda xatolik")

    # Vazifalarga havola saqlanadi — aks holda ularni chiqindi yig'uvchi
    # to'xtatib qo'yishi mumkin.
    background_tasks = {
        asyncio.create_task(_sync_chat_menus(bot)),
        asyncio.create_task(_run_daily_reminders_loop()),
        asyncio.create_task(_run_daily_nodavlat_sync_loop()),
    }

    try:
        if settings.telegram_webhook_secret:
            await _run_webhook(bot, dp)
        else:
            await _run_polling(bot, dp)
    finally:
        for task in background_tasks:
            task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
