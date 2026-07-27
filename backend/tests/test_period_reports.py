"""Kunlik / haftalik / oylik / yillik hisobot oraliqlari.

Bosh sahifadagi hisobot faqat bugungi kunni emas, tanlangan davrni ko'rsatadi —
oraliq chegaralari noto'g'ri hisoblansa, pul yoki davomat boshqa davrga tushib
qoladi, shuning uchun chegaralar alohida tekshiriladi.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.modules.attendance.repository import upsert_attendance
from app.modules.invoices.repository import create_invoice
from app.modules.reports.service import ReportError, get_period_summary, resolve_period
from app.modules.invoices.service import record_manual_payment


# --- Oraliq chegaralari ------------------------------------------------------


def test_day_period_is_a_single_day():
    assert resolve_period("day", date(2026, 7, 15)) == (date(2026, 7, 15), date(2026, 7, 15))


@pytest.mark.parametrize(
    "anchor",
    [date(2026, 7, 13), date(2026, 7, 15), date(2026, 7, 19)],  # dushanba, chorshanba, yakshanba
)
def test_week_runs_monday_to_sunday(anchor):
    assert resolve_period("week", anchor) == (date(2026, 7, 13), date(2026, 7, 19))


def test_month_covers_the_whole_month():
    assert resolve_period("month", date(2026, 7, 15)) == (date(2026, 7, 1), date(2026, 7, 31))


def test_february_in_a_leap_year_ends_on_the_29th():
    assert resolve_period("month", date(2028, 2, 3)) == (date(2028, 2, 1), date(2028, 2, 29))


def test_year_covers_the_whole_year():
    assert resolve_period("year", date(2026, 7, 15)) == (date(2026, 1, 1), date(2026, 12, 31))


def test_unknown_period_is_rejected():
    with pytest.raises(ReportError):
        resolve_period("decade", date(2026, 7, 15))


# --- Haqiqiy ma'lumot ustida -------------------------------------------------


async def _paid_invoice(db, tenant, child, admin_user, background_tasks, amount: str):
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-07", amount=Decimal(amount)
    )
    await db.commit()
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
        background_tasks=background_tasks,
    )
    return invoice


async def test_todays_payment_is_counted_in_every_period(
    db, tenant, child, admin_user, background_tasks
):
    """Bugun to'langan pul kunlik hisobotda ham, haftalik/oylik/yillikda ham ko'rinadi."""
    await _paid_invoice(db, tenant, child, admin_user, background_tasks, "750000")

    for period in ("day", "week", "month", "year"):
        summary = await get_period_summary(db, tenant_id=tenant.id, period=period)
        assert summary.total_payment == Decimal("750000"), f"{period} davrida summa noto'g'ri"
        assert summary.period == period


async def test_attendance_outside_the_day_only_shows_in_longer_periods(
    db, tenant, child, admin_user, teacher_user
):
    """Kecha kelgan bola bugungi hisobotda emas, haftalikda ko'rinishi kerak."""
    from app.modules.reports.service import TASHKENT_TZ
    from datetime import datetime

    today = datetime.now(TASHKENT_TZ).date()
    # Hafta boshida bo'lsak "kecha" o'tgan haftaga tushib ketadi — shunda test
    # haftaning o'zini emas, kalendarni sinagan bo'lardi.
    earlier = today - timedelta(days=1) if today.weekday() > 0 else today + timedelta(days=1)

    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=earlier,
        attendance_status="present",
        comment=None,
        marked_by=teacher_user.id,
    )
    await db.commit()

    daily = await get_period_summary(db, tenant_id=tenant.id, period="day")
    assert daily.total_present == 0

    weekly = await get_period_summary(db, tenant_id=tenant.id, period="week")
    assert weekly.total_present == 1
    assert weekly.date_from <= earlier <= weekly.date_to


async def test_summary_can_look_at_a_past_date(db, tenant, child, teacher_user):
    """Admin kechagi (yoki istalgan o'tgan) sanani tanlab ko'ra olishi kerak."""
    past = date(2026, 3, 10)
    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=past,
        attendance_status="present",
        comment=None,
        marked_by=teacher_user.id,
    )
    await db.commit()

    summary = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=past)

    assert summary.date_from == past
    assert summary.date_to == past
    assert summary.total_present == 1
