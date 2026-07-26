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
from app.core.config import settings
from app.core.database import async_session_maker
from app.core.phone import normalize_phone
from app.core.redis import redis_client
from app.core.roles import Role
from app.modules.attendance.repository import list_attendance
from app.modules.children.repository import (
    get_child,
    is_parent_of_child,
    list_children_for_parent,
)
from app.modules.invoices.notifications import send_invoice_reminders
from app.modules.invoices.payme_service import build_checkout_url
from app.modules.invoices.repository import get_invoice_by_id_only, list_invoices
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

CONTACT_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
    resize_keyboard=True,
    one_time_keyboard=True,
)

BTN_INVOICES = "🧾 To'lov"
BTN_ATTENDANCE = "📋 Davomat"
BTN_ME = "👤 Men"

PARENT_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BTN_INVOICES), KeyboardButton(text=BTN_ATTENDANCE)], [KeyboardButton(text=BTN_ME)]],
    resize_keyboard=True,
)

PARENT_COMMANDS = [
    BotCommand(command="tolov", description="To'lov holati"),
    BotCommand(command="davomat", description="Shu oygi davomat"),
    BotCommand(command="men", description="Hisobim haqida"),
]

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


def _format_som(amount: Decimal) -> str:
    return f"{int(amount):,} so'm".replace(",", " ")


async def _require_linked_parent(message: Message):
    async with async_session_maker() as db:
        user = await get_by_telegram_chat_id(db, str(message.chat.id))

    if user is None:
        await message.answer(
            "Hisobingiz ulanmagan. /start bosing va telefon raqamingizni yuboring."
        )
        return None

    if user.role != Role.PARENT.value:
        await message.answer("Bu buyruq faqat ota-onalar uchun mavjud.")
        return None

    return user


async def handle_start(message: Message) -> None:
    await message.answer(
        f"Salom! {settings.brand_name} hisobingizni ushbu Telegram bilan bog'lash uchun "
        "telefon raqamingizni yuboring. Kirish kodlari shu yerga keladi.",
        reply_markup=CONTACT_KEYBOARD,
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

    reply_markup: ReplyKeyboardMarkup | ReplyKeyboardRemove = ReplyKeyboardRemove()
    if user.role == Role.PARENT.value:
        await bot.set_my_commands(PARENT_COMMANDS, scope=BotCommandScopeChat(chat_id=message.chat.id))
        reply_markup = PARENT_KEYBOARD

    await message.answer(
        "Hisobingiz muvaffaqiyatli bog'landi! Endi pastdagi \"Open\" tugmasi orqali "
        "ilovaga to'g'ridan-to'g'ri kirishingiz mumkin.",
        reply_markup=reply_markup,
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

    for invoice in pending:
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


# "Bo'lib to'lash" bosilgandan keyin bot summani kutadi. Qaysi invoys uchun
# kutayotgani shu kalitda saqlanadi — ota-ona javob bermay ketsa, kalit o'zi
# eskiradi va keyingi xabarlar oddiy matn sifatida qabul qilinadi.
PARTIAL_CALLBACK_PREFIX = "partial:"
PARTIAL_WAIT_KEY_PREFIX = "bot:partial_wait:"
PARTIAL_WAIT_TTL_SECONDS = 15 * 60


def parse_amount(text: str | None) -> Decimal | None:
    """Ota-ona yozgan matndan summani ajratadi.

    "1 000 000", "1,000,000", "1000000 so'm" — hammasi bir xil tushuniladi,
    chunki odamlar summani turlicha yozadi. Raqam topilmasa None qaytadi.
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

    await redis_client.set(
        f"{PARTIAL_WAIT_KEY_PREFIX}{callback.message.chat.id}",
        str(invoice.id),
        ex=PARTIAL_WAIT_TTL_SECONDS,
    )

    child_name = f"{child.first_name} {child.last_name}" if child else ""
    await callback.message.answer(
        f"✂️ <b>{html_escape(child_name)}</b> — {invoice.period}\n"
        f"📌 Qolgan qarz: <b>{_format_som(remaining)}</b>\n\n"
        "Qancha to'lamoqchisiz? Summani raqamlarda yozib yuboring.\n"
        f"Masalan: <code>{int(remaining) // 2}</code>\n\n"
        "Bekor qilish uchun /tolov bosing.",
        parse_mode="HTML",
    )


async def handle_partial_amount(message: Message) -> None:
    """Ota-ona summani yozganda — o'sha summa uchun to'lov havolasini beradi.

    Bot summa kutmayotgan bo'lsa, xabar e'tiborsiz qoldiriladi.
    """
    key = f"{PARTIAL_WAIT_KEY_PREFIX}{message.chat.id}"
    raw_invoice_id = await redis_client.get(key)
    if raw_invoice_id is None:
        return

    user = await _require_linked_parent(message)
    if user is None:
        return

    amount = parse_amount(message.text)
    if amount is None:
        await message.answer("Summani faqat raqamlarda yozing. Masalan: 500000")
        return

    async with async_session_maker() as db:
        invoice, _ = await load_parent_invoice(db, user, uuid.UUID(raw_invoice_id))
    if invoice is None:
        await redis_client.delete(key)
        await message.answer("Bu invoys topilmadi.")
        return

    # Qoldiq oradan o'tgan vaqtda o'zgargan bo'lishi mumkin — qaytadan tekshiriladi.
    remaining = Decimal(invoice.amount) - Decimal(invoice.paid_amount)
    if invoice.status not in ("pending", "partially_paid") or remaining <= 0:
        await redis_client.delete(key)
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

    await redis_client.delete(key)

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
    user = await _require_linked_parent(message)
    if user is None:
        return

    today = date.today()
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


async def handle_me_command(message: Message) -> None:
    user = await _require_linked_parent(message)
    if user is None:
        return

    await message.answer(
        f"👤 {user.first_name} {user.last_name}\n"
        f"📱 +{user.phone}\n\n"
        "Hisobingiz ota-ona sifatida ulangan."
    )


# Chat-darajasidagi menyularni qayta sinxronlash faqat shu qiymat o'zgarganda
# bajariladi. PARENT_COMMANDS ro'yxati yoki WebApp manzili o'zgarsa — raqamni oshiring.
MENU_SYNC_VERSION = "1"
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
        all_chat_ids = await list_linked_chat_ids(db, roles=[Role.PARENT.value, Role.TEACHER.value])

    web_app = MenuButtonWebApp(
        text="Open", web_app=WebAppInfo(url=f"{settings.frontend_base_url}/telegram-app")
    )

    for chat_id in parent_chat_ids:
        try:
            await bot.set_my_commands(PARENT_COMMANDS, scope=BotCommandScopeChat(chat_id=chat_id))
        except Exception:
            logger.exception("Ota-ona uchun buyruqlar menyusini o'rnatishda xatolik (chat_id=%s)", chat_id)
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


def _seconds_until_next_reminder_run() -> float:
    now = datetime.now(TASHKENT_TZ)
    next_run = now.replace(hour=REMINDER_HOUR, minute=0, second=0, microsecond=0)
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
        await asyncio.sleep(_seconds_until_next_reminder_run())
        try:
            await _send_reminders_once()
        except Exception:
            logger.exception("Kunlik to'lov eslatmalarini yuborishda xatolik")


async def main() -> None:
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN sozlanmagan")

    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher()
    dp.message.register(handle_start, CommandStart())
    dp.message.register(handle_contact, F.contact)
    dp.message.register(handle_invoices_command, Command("tolov"))
    dp.message.register(handle_attendance_command, Command("davomat"))
    dp.message.register(handle_me_command, Command("men"))
    dp.message.register(handle_invoices_command, F.text == BTN_INVOICES)
    dp.message.register(handle_attendance_command, F.text == BTN_ATTENDANCE)
    dp.message.register(handle_me_command, F.text == BTN_ME)

    dp.callback_query.register(
        handle_partial_payment_callback, F.data.startswith(PARTIAL_CALLBACK_PREFIX)
    )
    # Eng oxirida: yuqoridagi tugma matnlari va buyruqlar allaqachon ushlangan
    # bo'ladi, bu yerga faqat erkin matn yetib keladi. Bot summa kutmayotgan
    # bo'lsa, handler jimgina qaytadi.
    dp.message.register(handle_partial_amount, F.text)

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
    }

    logger.info("%s Telegram bot ishga tushdi (polling)", settings.brand_name)
    try:
        await dp.start_polling(bot)
    finally:
        for task in background_tasks:
            task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
