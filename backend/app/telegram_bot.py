import asyncio
import logging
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
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    MenuButtonWebApp,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)

from app import models_registry  # noqa: F401  (barcha modellarni ro'yxatga oladi)
from app.core.config import settings
from app.core.database import async_session_maker
from app.core.phone import normalize_phone
from app.core.roles import Role
from app.modules.attendance.repository import list_attendance
from app.modules.children.repository import list_children_for_parent
from app.modules.invoices.notifications import send_invoice_reminders
from app.modules.invoices.payme_service import build_checkout_url
from app.modules.invoices.repository import list_invoices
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
        "Salom! PipooKids hisobingizni ushbu Telegram bilan bog'lash uchun "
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
        text = (
            f"🧾 {child_name}\n"
            f"📅 Davr: {invoice.period}\n"
            f"💰 Summa: {_format_som(invoice.amount)}\n"
            f"Holat: {INVOICE_STATUS_LABELS[invoice.status]}"
        )

        reply_markup = None
        if invoice.status == "pending" and settings.payme_merchant_id:
            url = build_checkout_url(invoice_id=invoice.id, amount=invoice.amount)
            reply_markup = InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="💳 To'lash", url=url)]]
            )

        await message.answer(text, reply_markup=reply_markup)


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


async def _sync_parent_command_menus(bot: Bot) -> None:
    """Bot qayta ishga tushganda — allaqachon bog'langan barcha ota-onalar uchun
    ham /tolov, /davomat, /men buyruqlari ko'rinishini ta'minlaydi (yangi
    bog'langanlar buni handle_contact orqali darhol olishadi)."""
    async with async_session_maker() as db:
        chat_ids = await list_linked_parent_chat_ids(db)

    for chat_id in chat_ids:
        try:
            await bot.set_my_commands(PARENT_COMMANDS, scope=BotCommandScopeChat(chat_id=chat_id))
        except Exception:
            logger.exception("Ota-ona uchun buyruqlar menyusini o'rnatishda xatolik (chat_id=%s)", chat_id)


async def _sync_menu_button_label(bot: Bot) -> None:
    """Har bir bog'langan chat uchun "Open" tugmasi matnini yangilaydi — chunki
    handle_contact uni chat-darajasida qayd etadi va bu global sozlamani ustidan bosadi."""
    async with async_session_maker() as db:
        chat_ids = await list_linked_chat_ids(db, roles=[Role.PARENT.value, Role.TEACHER.value])

    for chat_id in chat_ids:
        try:
            await bot.set_chat_menu_button(
                chat_id=chat_id,
                menu_button=MenuButtonWebApp(
                    text="Open",
                    web_app=WebAppInfo(url=f"{settings.frontend_base_url}/telegram-app"),
                ),
            )
        except Exception:
            logger.exception("Menyu tugmasini yangilashda xatolik (chat_id=%s)", chat_id)


def _seconds_until_next_reminder_run() -> float:
    now = datetime.now(TASHKENT_TZ)
    next_run = now.replace(hour=REMINDER_HOUR, minute=0, second=0, microsecond=0)
    if next_run <= now:
        next_run += timedelta(days=1)
    return (next_run - now).total_seconds()


async def _run_daily_reminders_loop() -> None:
    while True:
        await asyncio.sleep(_seconds_until_next_reminder_run())
        try:
            await send_invoice_reminders()
            logger.info("Kunlik to'lov eslatmalari yuborildi")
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

    try:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="Open",
                web_app=WebAppInfo(url=f"{settings.frontend_base_url}/telegram-app"),
            )
        )
    except Exception:
        logger.exception("Global menyu tugmasini o'rnatishda xatolik")

    await _sync_parent_command_menus(bot)
    await _sync_menu_button_label(bot)
    asyncio.create_task(_run_daily_reminders_loop())

    logger.info("PipooKids Telegram bot ishga tushdi (polling)")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
