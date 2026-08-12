"""Telegram bot handlerlari uchun testlar.

Ilgari bot faqat `parse_amount` va invoysga kirish huquqi darajasida sinalardi —
handlerlar umuman qamrab olinmagan edi. Bu yerdagi testlar aynan foydalanuvchi
ko'radigan xatti-harakatni tekshiradi: kim nimani ko'ra oladi, xato bo'lganda
nima bo'ladi va chat ortiqcha xabar bilan ko'milib qolmaydimi.

Telegram'ga haqiqiy so'rov yuborilmaydi — `Message` o'rniga javoblarni yig'ib
turadigan soxta obyekt beriladi.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import telegram_bot as bot_module
from app.core.roles import Role
from app.modules.invoices.repository import create_invoice
from app.telegram_bot import (
    BTN_DEBTORS,
    MAX_INVOICE_MESSAGES,
    handle_attendance_command,
    handle_contact,
    handle_debtors_command,
    handle_health_command,
    handle_help_command,
    handle_invoices_command,
    handle_me_command,
    handle_start,
    has_decimal_part,
    parse_amount,
)
from tests.conftest import TODAY, make_user


@pytest_asyncio.fixture(autouse=True)
async def _bot_uses_test_engine(engine, monkeypatch):
    """Handlerlar so'rov kelganda o'z DB sessiyasini ochadi (`async_session_maker`),
    chunki ular HTTP so'rovi kontekstida emas. Test esa o'z engine'ida ishlaydi,
    shuning uchun modul global'i shu testning engine'iga qaratiladi — aks holda
    "attached to a different loop" chiqadi."""
    monkeypatch.setattr(
        bot_module, "async_session_maker", async_sessionmaker(engine, expire_on_commit=False)
    )


# --- Soxta Telegram obyektlari ---------------------------------------------


@dataclass
class FakeChat:
    id: int


@dataclass
class FakeContact:
    phone_number: str
    #: Kontakt kimga tegishli. Telegram buni ishonchli to'ldiradi — handler
    #: uni yuboruvchi bilan solishtiradi.
    user_id: int


@dataclass
class FakeFrom:
    id: int


@dataclass
class FakeBot:
    """`handle_contact` menyu tugmasi va buyruqlar ro'yxatini o'rnatadi.
    Telegram'ga so'rov ketmaydi — chaqiruvlar shu yerda yig'iladi."""

    menu_buttons: list[dict[str, Any]] = field(default_factory=list)
    commands: list[dict[str, Any]] = field(default_factory=list)

    async def set_chat_menu_button(self, **kwargs: Any) -> None:
        self.menu_buttons.append(kwargs)

    async def set_my_commands(self, commands: Any, **kwargs: Any) -> None:
        self.commands.append({"commands": commands, **kwargs})


@dataclass
class FakeMessage:
    """`Message.answer` ni yozib boradigan minimal o'rnini bosuvchi."""

    chat_id: int
    text: str | None = None
    replies: list[dict[str, Any]] = field(default_factory=list)
    contact: FakeContact | None = None
    from_user: FakeFrom | None = None

    @property
    def chat(self) -> FakeChat:
        return FakeChat(id=self.chat_id)

    async def answer(self, text: str, **kwargs: Any) -> None:
        self.replies.append({"text": text, **kwargs})

    @property
    def texts(self) -> list[str]:
        return [reply["text"] for reply in self.replies]

    def joined(self) -> str:
        return "\n".join(self.texts)


async def linked(db, user, chat_id: str):
    """Foydalanuvchini Telegram chatiga bog'laydi va shu chat uchun xabar qaytaradi."""
    user.telegram_chat_id = chat_id
    await db.commit()
    return FakeMessage(chat_id=int(chat_id))


# --- O'nlik kasr ------------------------------------------------------------


@pytest.mark.parametrize("text", ["1.5", "1,5", "2.50 mln", "1.5 million"])
def test_decimal_input_is_detected(text):
    """"1.5 mln" dagi nuqta olib tashlansa 15 so'm chiqadi — ota-ona 1 500 000
    deb o'ylagan narsa 15 so'mga aylanadi. Bu jimgina bo'lmasligi kerak."""
    assert has_decimal_part(text) is True


@pytest.mark.parametrize("text", ["1 000 000", "1,000,000", "1.000.000", "500000", "500000 so'm"])
def test_thousand_separators_are_not_decimals(text):
    """Minglik ajratuvchisida har doim 3 ta raqam bo'ladi — u kasr emas."""
    assert has_decimal_part(text) is False
    assert parse_amount(text) is not None


# --- /start -----------------------------------------------------------------


async def test_start_asks_for_phone_when_not_linked(db):
    message = FakeMessage(chat_id=555000111)

    await handle_start(message)

    assert "telefon raqamingizni yuboring" in message.joined()


async def test_start_greets_already_linked_user_without_asking_again(db, tenant, child, parent_user):
    """Ilgari /start har doim kontakt so'rardi va ota-ona tugmalar panelini
    yo'qotardi. Endi ulangan foydalanuvchi shunchaki kutib olinadi."""
    message = await linked(db, parent_user, "555000222")

    await handle_start(message)

    joined = message.joined()
    assert "telefon raqamingizni yuboring" not in joined
    assert parent_user.first_name in joined
    assert message.replies[0]["reply_markup"] is bot_module.PARENT_KEYBOARD


# --- Kontakt yuborib hisobni bog'lash ---------------------------------------
#
# Bu — Telegram tomonidagi autentifikatsiya chegarasi: shu qadamdan keyin
# o'sha chatga kirish kodlari kela boshlaydi. Ya'ni "kimning raqami" degan
# savolga noto'g'ri javob berilsa, begona odam birovning hisobiga ulanib
# olardi.


def contact_message(*, chat_id: int, phone: str, owner_id: int, sender_id: int | None = None):
    return FakeMessage(
        chat_id=chat_id,
        contact=FakeContact(phone_number=phone, user_id=owner_id),
        from_user=FakeFrom(id=sender_id if sender_id is not None else owner_id),
    )


async def test_someone_elses_contact_is_refused(db, tenant, child, parent_user):
    """Telegramda birovning kontaktini yuborish oson.

    Tekshiruvsiz shu yo'l bilan o'sha odamning hisobiga ulanib, uning kirish
    kodlarini o'z chatiga oldirib olish mumkin bo'lardi.
    """
    parent_user.phone = "998901110022"
    await db.commit()

    message = contact_message(chat_id=777000111, phone="+998901110022", owner_id=999, sender_id=111)

    await handle_contact(message, FakeBot())
    await db.refresh(parent_user)

    assert "o'zingizning kontaktingizni" in message.joined()
    assert parent_user.telegram_chat_id is None


async def test_message_without_a_contact_is_refused(db):
    message = FakeMessage(chat_id=777000112, from_user=FakeFrom(id=111))

    await handle_contact(message, FakeBot())

    assert "o'zingizning kontaktingizni" in message.joined()


async def test_unknown_phone_is_not_linked(db):
    """Bog'chaga kiritilmagan raqam — bog'lanmaydi.

    Aks holda tizimda umuman yo'q odam botga ulanib turardi."""
    message = contact_message(chat_id=777000113, phone="+998900000000", owner_id=222)

    await handle_contact(message, FakeBot())

    assert "topilmadi" in message.joined()


async def test_known_phone_links_the_chat(db, tenant, child, parent_user):
    parent_user.phone = "998901110033"
    await db.commit()

    bot = FakeBot()
    message = contact_message(chat_id=777000114, phone="+998901110033", owner_id=333)

    await handle_contact(message, bot)
    await db.refresh(parent_user)

    assert parent_user.telegram_chat_id == "777000114"
    assert "muvaffaqiyatli bog'landi" in message.joined()
    # Ilova tugmasi va rolga mos buyruqlar darhol o'rnatiladi — foydalanuvchi
    # keyingi sinxronizatsiyani kutib o'tirmasligi kerak.
    assert len(bot.menu_buttons) == 1
    assert bot.commands[0]["commands"] is bot_module.PARENT_COMMANDS


async def test_the_same_telegram_account_can_move_to_another_record(db, tenant, child, parent_user, nurse_user):
    """Bitta Telegram hisobi, ikkita yozuv — chat yangisiga ko'chadi.

    Bog'chada bir odam ham ota-ona, ham xodim bo'ladi (o'z bolasi shu yerda)
    va u ikkita raqam bilan ikkita yozuvda turadi. Telefon raqamini
    almashtirgan odam ham shu yo'lga tushadi. `telegram_chat_id` ustuni unique
    bo'lgani uchun eskisini uzmasdan yozish xatoga olib borardi va odam botga
    umuman ulana olmasdi.
    """
    parent_user.phone = "998901110055"
    nurse_user.phone = "998901110066"
    await db.commit()

    await handle_contact(contact_message(chat_id=777000116, phone="+998901110055", owner_id=555), FakeBot())
    await db.refresh(parent_user)
    assert parent_user.telegram_chat_id == "777000116"

    message = contact_message(chat_id=777000116, phone="+998901110066", owner_id=555)
    await handle_contact(message, FakeBot())
    await db.refresh(parent_user)
    await db.refresh(nurse_user)

    assert nurse_user.telegram_chat_id == "777000116"
    assert parent_user.telegram_chat_id is None
    assert "muvaffaqiyatli bog'landi" in message.joined()


async def test_phone_is_matched_after_normalising(db, tenant, nurse_user):
    """Telegram raqamni `+998 90 …` ko'rinishida yuborishi mumkin, bazada esa
    u faqat raqamlardan iborat. Ular solishtirilmasdan oldin bir ko'rinishga
    keltirilmasa, hisob hech qachon topilmasdi."""
    nurse_user.phone = "998901110044"
    await db.commit()

    bot = FakeBot()
    message = contact_message(chat_id=777000115, phone="+998 90 111 00 44", owner_id=444)

    await handle_contact(message, bot)
    await db.refresh(nurse_user)

    assert nurse_user.telegram_chat_id == "777000115"
    # Hamshiraga o'z buyruqlari beriladi, ota-onaniki emas.
    assert bot.commands[0]["commands"] is bot_module.NURSE_COMMANDS


# --- /help ------------------------------------------------------------------


async def test_help_is_role_specific(db, tenant, child, parent_user, teacher_user):
    parent_message = await linked(db, parent_user, "555000333")
    teacher_message = await linked(db, teacher_user, "555000444")

    await handle_help_command(parent_message)
    await handle_help_command(teacher_message)

    # Ota-ona to'lov haqida o'qiydi, tarbiyachi — qarzdorlar haqida
    assert "/tolov" in parent_message.joined()
    assert "/qarzdorlar" not in parent_message.joined()
    assert "/qarzdorlar" in teacher_message.joined()
    assert "/tolov" not in teacher_message.joined()


async def test_help_refuses_unlinked_chat(db):
    message = FakeMessage(chat_id=555000555)

    await handle_help_command(message)

    assert "ulanmagan" in message.joined()


# --- /men -------------------------------------------------------------------


async def test_me_names_the_role(db, tenant, group, teacher_user):
    """Ilgari /men faqat ota-onalarga ochiq edi va har doim "ota-ona sifatida
    ulangan" derdi."""
    message = await linked(db, teacher_user, "555000666")

    await handle_me_command(message)

    assert "tarbiyachi" in message.joined()


# --- /tolov: chat ko'milib qolmasligi ---------------------------------------


async def test_invoice_list_is_capped_and_reports_the_rest(db, tenant, child, parent_user, monkeypatch):
    """Ikki farzand va bir yillik qarz — bu o'nlab xabar degani. Bot avval
    umumiy holatni beradi, keyin cheklangan sonini."""
    monkeypatch.setattr(bot_module, "INVOICE_MESSAGE_DELAY_SECONDS", 0)
    message = await linked(db, parent_user, "555001000")

    total = MAX_INVOICE_MESSAGES + 4
    for index in range(total):
        await create_invoice(
            db,
            tenant_id=tenant.id,
            child_id=child.id,
            period=f"2026-{index + 1:02d}",
            amount=Decimal("1000000"),
        )
    await db.commit()

    await handle_invoices_command(message)

    # 1 ta sarlavha + MAX ta invoys + 1 ta "yana N ta" xabari
    assert len(message.replies) == MAX_INVOICE_MESSAGES + 2
    assert str(total) in message.texts[0]
    assert "Jami qarz" in message.texts[0]
    assert f"Yana {total - MAX_INVOICE_MESSAGES} ta" in message.texts[-1]


async def test_single_invoice_gets_no_summary_header(db, tenant, child, parent_user):
    """Bitta hisob uchun sarlavha ortiqcha shovqin bo'lardi."""
    message = await linked(db, parent_user, "555001001")
    await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-08", amount=Decimal("900000")
    )
    await db.commit()

    await handle_invoices_command(message)

    assert len(message.replies) == 1
    assert "900 000" in message.texts[0]


# --- Tarbiyachi buyruqlari --------------------------------------------------


async def test_debtors_lists_group_children_with_amounts(db, tenant, group, child, teacher_user):
    message = await linked(db, teacher_user, "555000777")
    await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-08", amount=Decimal("1500000")
    )
    await db.commit()

    await handle_debtors_command(message)

    joined = message.joined()
    assert child.first_name in joined
    assert "1 500 000" in joined


async def test_debtors_reports_clean_group(db, tenant, group, child, teacher_user):
    message = await linked(db, teacher_user, "555000888")

    await handle_debtors_command(message)

    assert "qarzdorlik yo'q" in message.joined()


async def test_parent_cannot_see_debtors(db, tenant, child, parent_user):
    """Qarzdorlar ro'yxati butun guruh haqidagi ma'lumot — ota-onaga tegishli emas."""
    message = await linked(db, parent_user, "555000999")

    await handle_debtors_command(message)

    assert "mavjud emas" in message.joined()
    assert child.first_name not in message.joined()


async def test_teacher_without_group_gets_a_clear_answer(db, tenant):
    teacher = await make_user(db, tenant_id=tenant.id, role=Role.TEACHER.value)
    message = await linked(db, teacher, "555001100")

    await handle_debtors_command(message)

    assert "guruh biriktirilmagan" in message.joined()


# --- /korik: ertalabki ko'rik -----------------------------------------------


async def _check(db, child, nurse, **fields):
    from app.modules.health.repository import upsert_health_check

    await upsert_health_check(db, child_id=child.id, on_date=TODAY, fields=fields, marked_by=nurse.id)
    await db.commit()


async def test_health_command_is_nurse_only(db, tenant, child, teacher_user):
    """Ko'rik ma'lumoti tarbiyachiga botda berilmaydi.

    U ilovada o'z guruhini ko'radi, lekin botdagi bu buyruq butun bog'cha
    bo'yicha javob beradi — ya'ni boshqa guruhlarni ham ochib qo'yardi."""
    message = await linked(db, teacher_user, "666000101")

    await handle_health_command(message)

    assert "hisobingiz uchun mavjud emas" in message.joined()


async def test_health_command_lists_who_is_left(db, tenant, child, nurse_user):
    """Hamshiraga eng kerakli javob — kim qolib ketgani."""
    message = await linked(db, nurse_user, "666000102")

    await handle_health_command(message)

    joined = message.joined()
    assert "Hali ko'rilmagan" in joined
    assert child.first_name in joined
    assert "0/1" in joined


async def test_health_command_reports_the_temperature_itself(db, tenant, child, nurse_user):
    """"Harorat yuqori" o'rniga aniq son — 37.1 bilan 39.4 orasidagi farq
    hamshira uchun qaror farqi."""
    await _check(db, child, nurse_user, skin_status="clean", temperature=Decimal("38.2"), temperature_status="high")
    message = await linked(db, nurse_user, "666000103")

    await handle_health_command(message)

    joined = message.joined()
    assert "38.2" in joined
    assert "E'tibor talab qiladi" in joined


async def test_health_command_says_when_everything_is_done(db, tenant, child, nurse_user):
    await _check(
        db, child, nurse_user, skin_status="clean", temperature=Decimal("36.6"), temperature_status="normal"
    )
    message = await linked(db, nurse_user, "666000104")

    await handle_health_command(message)

    joined = message.joined()
    assert "1/1" in joined
    assert "muammo yo'q" in joined
    assert "Hali ko'rilmagan" not in joined


# --- /davomat ---------------------------------------------------------------


async def test_attendance_command_shows_the_teachers_own_group(db, tenant, group, child, teacher_user):
    message = await linked(db, teacher_user, "666000201")

    await handle_attendance_command(message)

    joined = message.joined()
    assert group.name in joined
    assert child.first_name in joined
    # Belgilanmagan bola ko'rinib turishi kerak — aynan u tarbiyachidan
    # harakat talab qiladi.
    assert "belgilanmagan" in joined


async def test_attendance_command_tells_a_teacher_without_a_group(db, tenant):
    stray = await make_user(db, tenant_id=tenant.id, role=Role.TEACHER.value, phone="998901000301")
    message = await linked(db, stray, "666000202")

    await handle_attendance_command(message)

    assert "guruh biriktirilmagan" in message.joined()


async def test_attendance_command_is_not_for_the_nurse(db, tenant, child, nurse_user):
    message = await linked(db, nurse_user, "666000203")

    await handle_attendance_command(message)

    assert "hisobingiz uchun mavjud emas" in message.joined()


# --- Kutilmagan xato --------------------------------------------------------


async def test_unexpected_error_answers_the_user_and_alerts(monkeypatch):
    """Ilgari handler qulasa bot butunlay jim qolardi: foydalanuvchi javob
    olmasdi, admin esa bilmasdi — buzilgan buyruq haftalab shunday
    turishi mumkin edi."""
    alerts: list[str] = []

    async def fake_alert(*, source, context, exc):
        alerts.append(f"{source}: {context}")

    monkeypatch.setattr(bot_module, "alert_error", fake_alert)

    @dataclass
    class FakeUpdate:
        message: Any = None
        callback_query: Any = None

    class FakeErrorEvent:
        update = FakeUpdate(message=FakeMessage(chat_id=888000111, text="/tolov"))
        exception = RuntimeError("nimadir buzildi")

    sent: list[tuple[int, str]] = []

    class ErrorBot:
        async def send_message(self, chat_id, text):
            sent.append((chat_id, text))

    handled = await bot_module.handle_bot_error(FakeErrorEvent(), ErrorBot())

    assert handled is True
    assert alerts == ["bot: /tolov"]
    assert sent and "Kutilmagan xatolik" in sent[0][1]


async def test_error_without_a_chat_still_alerts(monkeypatch):
    """Chat aniqlanmasa ham admin xabardor bo'lishi kerak."""
    alerts: list[str] = []

    async def fake_alert(*, source, context, exc):
        alerts.append(context)

    monkeypatch.setattr(bot_module, "alert_error", fake_alert)

    @dataclass
    class FakeUpdate:
        message: Any = None
        callback_query: Any = None

    class FakeErrorEvent:
        update = FakeUpdate()
        exception = RuntimeError("chatsiz xato")

    class ErrorBot:
        async def send_message(self, chat_id, text):  # pragma: no cover — chaqirilmasligi kerak
            raise AssertionError("chat yo'q, xabar yuborilmasligi kerak")

    assert await bot_module.handle_bot_error(FakeErrorEvent(), ErrorBot()) is True
    assert alerts == ["noma'lum yangilanish"]


# --- Tugma matnlari handlerlar bilan mos kelishi ----------------------------


def test_teacher_keyboard_buttons_have_handlers():
    """Tugma matni o'zgarib, handler ro'yxatida yangilanmay qolsa — tugma
    jimgina ishlamay qoladi. Ro'yxat shu yerda tekshiriladi."""
    dp = bot_module.build_dispatcher()
    registered = {handler.callback.__name__ for handler in dp.message.handlers}
    assert "handle_debtors_command" in registered
    assert "handle_help_command" in registered

    teacher_buttons = {button.text for row in bot_module.TEACHER_KEYBOARD.keyboard for button in row}
    assert BTN_DEBTORS in teacher_buttons
