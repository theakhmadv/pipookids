"""Bot webhook rejimi uchun testlar.

Webhook manzili ochiq internetda turadi, shuning uchun eng muhim savol —
begona odam botga soxta yangilanish yubora oladimi. Himoya Telegram har
so'rovda qaytaradigan maxfiy sarlavhada, va u haqiqiy HTTP so'rov bilan
tekshiriladi.

Bu yerda `set_webhook` chaqirilmaydi: u haqiqiy bot tokeni bilan ishlaydi va
Telegram'dagi manzilni o'zgartirib yuborardi — ya'ni test jonli botni buzishi
mumkin edi.
"""

from aiogram import Bot
from aiohttp.test_utils import TestClient, TestServer

from app import telegram_bot as bot_module
from app.telegram_bot import WEBHOOK_PATH, build_webhook_app

SECRET = "sinov-siri-12345"
# Tokenning formati to'g'ri bo'lishi kifoya — hech qanday so'rov yuborilmaydi.
FAKE_TOKEN = "123456789:AAFakeTokenForTestsOnly_NotARealBotToken"

UPDATE = {
    "update_id": 1,
    "message": {
        "message_id": 1,
        "date": 1735689600,
        "chat": {"id": 999, "type": "private"},
        "from": {"id": 999, "is_bot": False, "first_name": "Sinov"},
        "text": "salom",
    },
}


async def _client() -> TestClient:
    bot = Bot(token=FAKE_TOKEN)
    app = build_webhook_app(bot, bot_module.build_dispatcher(), secret=SECRET)
    client = TestClient(TestServer(app))
    await client.start_server()
    return client


async def test_healthz_reports_webhook_mode():
    """Monitoring botning tirikligini shu manzil orqali biladi — ilgari faqat
    konteyner holatiga qarash mumkin edi."""
    client = await _client()
    try:
        response = await client.get("/healthz")
        assert response.status == 200
        assert (await response.json())["mode"] == "webhook"
    finally:
        await client.close()


async def test_update_without_secret_header_is_rejected():
    """Manzil sir emas. Maxfiy sarlavhasiz kelgan so'rov qabul qilinmasligi
    kerak, aks holda har kim botga soxta xabar yubora olardi."""
    client = await _client()
    try:
        response = await client.post(WEBHOOK_PATH, json=UPDATE)
        assert response.status == 401
    finally:
        await client.close()


async def test_update_with_wrong_secret_is_rejected():
    client = await _client()
    try:
        response = await client.post(
            WEBHOOK_PATH,
            json=UPDATE,
            headers={"X-Telegram-Bot-Api-Secret-Token": "notogri-sir"},
        )
        assert response.status == 401
    finally:
        await client.close()


async def test_update_with_correct_secret_is_accepted():
    """To'g'ri sarlavha bilan so'rov qabul qilinadi. Handler ichida Telegram'ga
    javob yuborilmaydi (token soxta), lekin bu yerda muhimi — so'rov
    marshrutlash va tekshiruvdan o'tishi."""
    client = await _client()
    try:
        response = await client.post(
            WEBHOOK_PATH,
            json=UPDATE,
            headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
        )
        assert response.status == 200
    finally:
        await client.close()


def test_allowed_updates_is_limited_to_what_the_bot_handles():
    """Ro'yxat cheklanmasa Telegram keraksiz yangilanishlarni ham yuboradi."""
    assert set(bot_module.ALLOWED_UPDATES) == {"message", "callback_query"}
