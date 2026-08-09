"""Pochta yuborish — adminning yagona kirish kanali.

Bog'cha admini kirish kodini faqat pochta orqali oladi. Ya'ni bu yerdagi
bitta muvaffaqiyatsiz urinish "kirish imkonsiz" degani bo'lishi mumkin.
2026-08-08 da aynan shunday bo'ldi: Resend bir marta javob bermadi va kod
umuman yetkazilmadi.

Shuning uchun tekshiriladigan narsa — qaysi xato qaytadan urinishga arziydi
va qaysi biri arzimaydi.
"""

import httpx
import pytest

from app.core import email as email_module
from app.core.email import send_email


@pytest.fixture(autouse=True)
def _fast_retries(monkeypatch):
    """Testda kutib o'tirishning ma'nosi yo'q."""
    monkeypatch.setattr(email_module, "EMAIL_RETRY_DELAY_SECONDS", 0)
    monkeypatch.setattr(email_module.settings, "resend_api_key", "re_test_key")


class FakeResponse:
    def __init__(self, status_code: int, text: str = ""):
        self.status_code = status_code
        self.text = text

    @property
    def is_success(self) -> bool:
        return 200 <= self.status_code < 300


def client_returning(*results):
    """Har chaqiruvda navbatdagi natijani beradigan soxta HTTP mijoz.

    Natija `FakeResponse` yoki ko'tariladigan istisno bo'lishi mumkin.
    """
    calls = {"count": 0}

    class FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, *a, **kw):
            result = results[min(calls["count"], len(results) - 1)]
            calls["count"] += 1
            if isinstance(result, Exception):
                raise result
            return result

    return FakeClient, calls


async def test_successful_send(monkeypatch):
    FakeClient, calls = client_returning(FakeResponse(200))
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    assert await send_email("a@b.uz", "mavzu", "<p>salom</p>") is True
    assert calls["count"] == 1


async def test_timeout_is_retried_and_can_succeed(monkeypatch):
    """Aynan 2026-08-08 dagi holat: birinchi urinish kutish vaqtiga tushdi.

    Qayta urinishsiz admin kirish kodini umuman olmasdi."""
    FakeClient, calls = client_returning(httpx.ReadTimeout("juda sekin"), FakeResponse(200))
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    assert await send_email("a@b.uz", "mavzu", "<p>salom</p>") is True
    assert calls["count"] == 2


async def test_gives_up_after_the_last_attempt(monkeypatch):
    FakeClient, calls = client_returning(httpx.ReadTimeout("sekin"))
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    assert await send_email("a@b.uz", "mavzu", "<p>salom</p>") is False
    assert calls["count"] == email_module.EMAIL_ATTEMPTS


async def test_server_error_is_retried(monkeypatch):
    # 5xx — Resend tomonidagi vaqtinchalik nosozlik.
    FakeClient, calls = client_returning(FakeResponse(503, "unavailable"), FakeResponse(200))
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    assert await send_email("a@b.uz", "mavzu", "<p>salom</p>") is True
    assert calls["count"] == 2


@pytest.mark.parametrize("status", [400, 401, 403, 422])
async def test_configuration_errors_are_not_retried(monkeypatch, status):
    """Yaroqsiz kalit yoki tasdiqlanmagan domen qayta urinishdan tuzalmaydi.

    Urinishni takrorlash faqat kutish vaqtini uzaytiradi — kirish formasida
    turgan odam esa buni kutib o'tiradi."""
    FakeClient, calls = client_returning(FakeResponse(status, "restricted"))
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    assert await send_email("a@b.uz", "mavzu", "<p>salom</p>") is False
    assert calls["count"] == 1


async def test_rejection_reason_is_logged(monkeypatch, caplog):
    """Resend nima uchun rad etganini logda ko'rish kerak.

    Ilgari log'da faqat iz qolardi va "kalit yaroqsiz" bilan "domen
    tasdiqlanmagan" bir xil ko'rinardi."""
    FakeClient, _ = client_returning(FakeResponse(403, "The domain is not verified"))
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    with caplog.at_level("ERROR"):
        await send_email("a@b.uz", "mavzu", "<p>salom</p>")

    assert "domain is not verified" in caplog.text
    assert "403" in caplog.text


async def test_missing_key_short_circuits(monkeypatch):
    """Kalit sozlanmagan bo'lsa — lokal ishga tushirish. So'rov yuborilmaydi."""
    monkeypatch.setattr(email_module.settings, "resend_api_key", "")
    FakeClient, calls = client_returning(FakeResponse(200))
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    assert await send_email("a@b.uz", "mavzu", "<p>salom</p>") is False
    assert calls["count"] == 0
