"""Telegram Mini App imzosini tekshirish.

Bu funksiya bot ichidan kiradigan har bir odamni tasdiqlaydi: undan o'tgan
`initData` "bu haqiqatan Telegram yuborgan va o'zgartirilmagan" degani.
Ya'ni u ochiq qolsa yoki jimgina buzilsa, istalgan odam istalgan hisobga
kira olardi — parol ham, kod ham so'ralmaydi.

Shuning uchun bu yerda faqat "to'g'ri imzo o'tadi" emas, "noto'g'risi
o'tmaydi" ham tekshiriladi, har bir buzilish turi bo'yicha alohida.
"""

import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest

from app.core.telegram_auth import MAX_INIT_DATA_AGE_SECONDS, verify_telegram_init_data

BOT_TOKEN = "123456:TEST-TOKEN-FOR-SIGNING"
OTHER_TOKEN = "999999:BOSHQA-BOTNING-TOKENI"


def sign(fields: dict, *, token: str = BOT_TOKEN) -> str:
    """Telegram qanday imzolasa, shunday imzolaydi.

    Hujjat: https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
    """
    check_string = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    signature = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": signature})


def valid_fields(**overrides) -> dict:
    fields = {
        "auth_date": str(int(time.time())),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        "user": json.dumps({"id": 111222333, "first_name": "Dilnoza"}),
    }
    fields.update(overrides)
    return fields


# --- To'g'ri imzo -----------------------------------------------------------


def test_valid_signature_is_accepted():
    data = verify_telegram_init_data(sign(valid_fields()), bot_token=BOT_TOKEN)

    assert data is not None
    assert data["query_id"] == "AAHdF6IQAAAAAN0XohDhrOrc"


def test_user_is_returned_as_a_parsed_object():
    """`user` JSON matn bo'lib keladi. Chaqiruvchi kod undan `id` ni oladi —
    matn ko'rinishida qolsa, bog'lanish jimgina ishlamay qo'yardi."""
    data = verify_telegram_init_data(sign(valid_fields()), bot_token=BOT_TOKEN)

    assert data["user"]["id"] == 111222333
    assert data["user"]["first_name"] == "Dilnoza"


# --- Buzilgan imzo ----------------------------------------------------------


def test_tampered_field_is_rejected():
    """Imzolangandan keyin o'zgartirilgan maydon — eng muhim tekshiruv.

    Bunisiz `user` ni almashtirib, boshqa odamning hisobiga kirish mumkin
    bo'lardi."""
    init_data = sign(valid_fields())
    buzilgan = init_data.replace("111222333", "444555666")

    assert verify_telegram_init_data(buzilgan, bot_token=BOT_TOKEN) is None


def test_another_bots_signature_is_rejected():
    # Boshqa bot tokeni bilan imzolangan ma'lumot bu botga yaramaydi.
    init_data = sign(valid_fields(), token=OTHER_TOKEN)

    assert verify_telegram_init_data(init_data, bot_token=BOT_TOKEN) is None


def test_missing_hash_is_rejected():
    init_data = urlencode(valid_fields())  # imzosiz

    assert verify_telegram_init_data(init_data, bot_token=BOT_TOKEN) is None


def test_empty_input_is_rejected():
    assert verify_telegram_init_data("", bot_token=BOT_TOKEN) is None


@pytest.mark.parametrize("junk", ["shunchaki matn", "a=b&&c=d", "hash=deadbeef"])
def test_malformed_input_is_rejected(junk):
    assert verify_telegram_init_data(junk, bot_token=BOT_TOKEN) is None


# --- Muddat -----------------------------------------------------------------


def test_old_data_is_rejected():
    """Imzo to'g'ri bo'lsa ham eskirgani o'tmasligi kerak — bir marta
    o'g'irlangan `initData` abadiy kalit bo'lib qolmasin."""
    eski = str(int(time.time()) - MAX_INIT_DATA_AGE_SECONDS - 60)

    assert verify_telegram_init_data(sign(valid_fields(auth_date=eski)), bot_token=BOT_TOKEN) is None


def test_data_just_inside_the_window_is_accepted():
    yaqin = str(int(time.time()) - MAX_INIT_DATA_AGE_SECONDS + 60)

    assert verify_telegram_init_data(sign(valid_fields(auth_date=yaqin)), bot_token=BOT_TOKEN) is not None


def test_missing_auth_date_is_rejected():
    fields = valid_fields()
    del fields["auth_date"]

    assert verify_telegram_init_data(sign(fields), bot_token=BOT_TOKEN) is None


# --- Imzodan keyingi buzuq ma'lumot -----------------------------------------
#
# Bu holatlarga faqat to'g'ri imzo bilan yetib kelish mumkin, ya'ni ularni
# tashqaridagi odam yasay olmaydi. Lekin ular ushlanmasa, javob 500 bo'lardi
# va adminga bekorga ogohlantirish ketardi.


def test_non_numeric_auth_date_is_rejected_not_crashed():
    assert verify_telegram_init_data(sign(valid_fields(auth_date="kecha")), bot_token=BOT_TOKEN) is None


def test_broken_user_json_is_rejected_not_crashed():
    assert verify_telegram_init_data(sign(valid_fields(user="{buzuq")), bot_token=BOT_TOKEN) is None
