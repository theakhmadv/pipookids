"""Dashboard ko'rsatkichlari — kim nimani ko'radi.

Tarbiyachiga o'z guruhi, hamshira va adminga butun bog'cha. Bu chegara bitta
parametrga (`group_id`) tayanadi, ya'ni uni unutish yoki noto'g'ri uzatish
boshqa guruhning ma'lumotini jimgina ochib qo'yardi — shuning uchun alohida
tekshiriladi.
"""

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.modules.attendance.repository import upsert_attendance
from app.modules.children.repository import create_child, create_group
from app.modules.health.repository import upsert_health_check
from app.modules.reports.service import (
    TASHKENT_TZ,
    get_attendance_report,
    get_health_summary,
    get_period_summary,
)
from tests.conftest import TODAY, make_user


async def _second_group_with_child(db, tenant):
    """Tarbiyachining guruhidan tashqaridagi bola — chegarani sinash uchun."""
    other_group = await create_group(db, tenant_id=tenant.id, name="Boshqa guruh", age_range=None)
    await db.flush()
    other_child = await create_child(
        db,
        tenant_id=tenant.id,
        first_name="Begona",
        last_name="Bola",
        middle_name=None,
        birth_date=None,
        birth_certificate_number=None,
        pinfl=None,
        group_id=other_group.id,
    )
    await db.commit()
    return other_group, other_child


# --- Davomat va tushum -------------------------------------------------------


async def test_teacher_summary_covers_only_their_group(db, tenant, group, child, teacher_user, admin_user):
    _, other_child = await _second_group_with_child(db, tenant)

    for target in (child, other_child):
        await upsert_attendance(
            db,
            child_id=target.id,
            on_date=TODAY,
            attendance_status="present",
            comment=None,
            marked_by=admin_user.id,
        )
    await db.commit()

    scoped = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY, group_id=group.id)
    everything = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)

    assert scoped.total_present == 1
    assert [g.group_name for g in scoped.groups] == ["Test guruh"]
    # Cheklovsiz so'rov ikkalasini ham ko'radi — ya'ni farq aynan `group_id` dan.
    assert everything.total_present == 2


async def _extra_child(db, tenant, group, first_name="Ikkinchi"):
    child = await create_child(
        db,
        tenant_id=tenant.id,
        first_name=first_name,
        last_name="Bola",
        middle_name=None,
        birth_date=None,
        birth_certificate_number=None,
        pinfl=None,
        group_id=group.id,
    )
    await db.commit()
    return child


async def test_a_child_nobody_marked_is_absent_for_the_day(db, tenant, group, child, admin_user):
    """The day's absentees are the roster minus the arrivals.

    The attendance screen opens with the whole group reading "Kelmadi" and a tap
    moves one child over to "Keldi", leaving no row behind for the rest. So
    counting the rows that say "absent" counted something else — how many times
    somebody switched a child back — and the dashboard sat at zero absentees
    next to fifteen arrivals.
    """
    await _extra_child(db, tenant, group)

    before = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)
    assert (before.total_present, before.total_absent) == (0, 2)

    await upsert_attendance(
        db, child_id=child.id, on_date=TODAY, attendance_status="present", comment=None, marked_by=admin_user.id
    )
    await db.commit()

    # Har bir belgilangan bola "kelmaganlar" dan bittaga kamaytiradi.
    after = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)
    assert (after.total_present, after.total_absent) == (1, 1)


async def test_a_child_marked_absent_is_counted_once(db, tenant, group, child, admin_user):
    """"Kelmadi" belgisi qo'yilgan bola ham o'sha bitta kelmagan bola."""
    second = await _extra_child(db, tenant, group)

    await upsert_attendance(
        db, child_id=child.id, on_date=TODAY, attendance_status="present", comment=None, marked_by=admin_user.id
    )
    await upsert_attendance(
        db, child_id=second.id, on_date=TODAY, attendance_status="absent", comment=None, marked_by=admin_user.id
    )
    await db.commit()

    summary = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)
    assert (summary.total_present, summary.total_absent) == (1, 1)


async def test_a_teacher_sees_only_their_own_group_as_absent(db, tenant, group, child):
    """Ro'yxat ham `group_id` bilan cheklanadi — aks holda tarbiyachi o'z
    guruhining kelmaganlari qatoriga begona guruhni ham qo'shib olardi."""
    await _second_group_with_child(db, tenant)

    scoped = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY, group_id=group.id)
    everything = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)

    assert scoped.total_absent == 1
    assert everything.total_absent == 2


async def test_a_longer_period_counts_only_the_days_attendance_was_taken(
    db, tenant, group, child, admin_user
):
    """Hafta va oyda kelmaganlar bola-kunlar bilan sanaladi.

    Kalendar qaysi kun ish kuni bo'lganini ayta olmaydi — dam olish kunlari
    bog'chalarda har xil, bayramlar suriladi, va davr bugundan nariga o'tsa
    hali bo'lmagan kunlarni ham qamrab oladi. Ma'lumot aytadigan yagona narsa:
    o'sha kuni kimdir davomat belgilagan. Shu kunlar hisobga olinadi.
    """
    await _extra_child(db, tenant, group)
    await upsert_attendance(
        db, child_id=child.id, on_date=TODAY, attendance_status="present", comment=None, marked_by=admin_user.id
    )
    await db.commit()

    weekly = await get_period_summary(db, tenant_id=tenant.id, period="week", anchor=TODAY)
    # Haftaning qolgan kunlarida hech kim hech narsa belgilamagan — ular
    # hisobga olinmaydi, aks holda bitta bola bir haftada 12 ta kelmagan kun
    # to'plab olardi.
    assert (weekly.total_present, weekly.total_absent) == (1, 1)


async def test_a_child_is_not_absent_before_they_were_enrolled(db, tenant, group, child, admin_user):
    """Bugun qo'shilgan bola kechagi kunga kelmagan bo'lib yozilmaydi.

    Aks holda yangi bola o'zi bilan birga butun oylik "kelmagan kunlar" ni
    olib kirardi va guruhning foizi bola qabul qilingani uchun tushib ketardi.
    """
    yesterday = TODAY - timedelta(days=1)
    if yesterday.month != TODAY.month:
        pytest.skip("Oy boshi — kechagi kun boshqa oyga tushadi")

    # Fixture'dagi bola ancha oldin qabul qilingan, ikkinchisi esa bugun.
    child.created_at = datetime.now(TASHKENT_TZ) - timedelta(days=10)
    await db.commit()
    await _extra_child(db, tenant, group)

    await upsert_attendance(
        db, child_id=child.id, on_date=yesterday, attendance_status="absent", comment=None, marked_by=admin_user.id
    )
    await upsert_attendance(
        db, child_id=child.id, on_date=TODAY, attendance_status="present", comment=None, marked_by=admin_user.id
    )
    await db.commit()

    monthly = await get_period_summary(db, tenant_id=tenant.id, period="month", anchor=TODAY)
    # Kecha ro'yxatda bitta bola bor edi va u kelmadi; bugun ikkitasi, biri
    # keldi. Ikkinchi bolaning kechagi kuni sanalmaydi — u hali yo'q edi.
    assert (monthly.total_present, monthly.total_absent) == (1, 2)


async def test_the_monthly_report_counts_the_days_too(db, tenant, group, child, admin_user):
    """Oylik hisobotdagi foiz ham xuddi shu maxrajdan chiqadi."""
    await _extra_child(db, tenant, group)
    await upsert_attendance(
        db, child_id=child.id, on_date=TODAY, attendance_status="present", comment=None, marked_by=admin_user.id
    )
    await db.commit()

    report = await get_attendance_report(db, tenant_id=tenant.id, period=TODAY.strftime("%Y-%m"))
    [test_group] = [g for g in report.groups if g.group_name == "Test guruh"]

    assert (test_group.present_count, test_group.absent_count) == (1, 1)
    assert (test_group.total_days, test_group.present_rate) == (2, 50.0)


# --- Ertalabki ko'rik --------------------------------------------------------


async def _check(db, child, nurse, on_date, **fields):
    record = await upsert_health_check(
        db, child_id=child.id, on_date=on_date, fields=fields, marked_by=nurse.id
    )
    await db.commit()
    return record


async def test_health_summary_counts_only_complete_checks(db, tenant, child, nurse_user):
    """Yarim to'ldirilgani "o'tdi" emas.

    Bola kelgan, terisi ko'rilgan, harorati esa o'lchanmagan — bu tugallanmagan
    ish va uni bajarilgan deb sanash ko'rsatkichni yolg'on qilardi.
    """
    await _check(db, child, nurse_user, TODAY, skin_status="clean")

    summary = await get_health_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)
    assert summary.total_checked == 0

    await _check(db, child, nurse_user, TODAY, temperature=Decimal("36.6"), temperature_status="normal")
    summary = await get_health_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)
    assert summary.total_checked == 1


async def test_health_summary_counts_issues(db, tenant, group, child, nurse_user):
    second = await create_child(
        db,
        tenant_id=tenant.id,
        first_name="Ikkinchi",
        last_name="Bola",
        middle_name=None,
        birth_date=None,
        birth_certificate_number=None,
        pinfl=None,
        group_id=group.id,
    )
    await db.commit()

    await _check(
        db, child, nurse_user, TODAY, skin_status="issue", temperature=Decimal("38.2"), temperature_status="high"
    )
    await _check(
        db, second, nurse_user, TODAY, skin_status="clean", temperature=Decimal("36.6"), temperature_status="normal"
    )

    summary = await get_health_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)
    assert (summary.total_checked, summary.total_skin_issues, summary.total_fever) == (2, 1, 1)


async def test_a_group_with_no_checks_still_appears(db, tenant, group, child, nurse_user):
    """Ko'rikdan o'tmagan guruh dashboardda KO'RINISHI kerak.

    Yozuvlar jadvalida u umuman yo'q, ya'ni faqat yozuvlarga qarab qurilgan
    ro'yxat uni tushirib qoldirardi — holbuki "0/23" degan qator "qator yo'q"
    dan ancha ko'proq narsa aytadi.
    """
    await _second_group_with_child(db, tenant)
    await _check(
        db, child, nurse_user, TODAY, skin_status="clean", temperature=Decimal("36.6"), temperature_status="normal"
    )

    summary = await get_health_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)
    by_name = {g.group_name: g for g in summary.groups}

    assert by_name["Boshqa guruh"].checked == 0
    assert by_name["Boshqa guruh"].active_children == 1
    assert by_name["Test guruh"].checked == 1


async def test_teacher_health_summary_covers_only_their_group(db, tenant, group, child, nurse_user):
    _, other_child = await _second_group_with_child(db, tenant)
    for target in (child, other_child):
        await _check(
            db, target, nurse_user, TODAY, skin_status="issue", temperature=Decimal("38.2"), temperature_status="high"
        )

    scoped = await get_health_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY, group_id=group.id)
    everything = await get_health_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY)

    assert (scoped.total_fever, scoped.total_skin_issues) == (1, 1)
    assert [g.group_name for g in scoped.groups] == ["Test guruh"]
    assert everything.total_fever == 2


async def test_days_with_checks_is_not_a_sum_over_groups(db, tenant, group, child, nurse_user):
    """Kunlar guruhlar bo'yicha takrorlanadi — yig'indi bir kunni ikki marta sanardi."""
    _, other_child = await _second_group_with_child(db, tenant)
    for target in (child, other_child):
        await _check(db, target, nurse_user, TODAY, skin_status="clean")

    summary = await get_health_summary(db, tenant_id=tenant.id, period="month", anchor=TODAY)
    assert summary.days_with_checks == 1


async def test_month_period_gathers_several_days(db, tenant, child, nurse_user):
    # Oy boshidan uzoqlashmaslik uchun bugungi va kechagi kun olinadi; ikkalasi
    # ham bir oyda bo'lishi uchun oyning birinchi kunida test o'tkazilmaydi.
    yesterday = TODAY - timedelta(days=1)
    if yesterday.month != TODAY.month:
        pytest.skip("Oy boshi — kechagi kun boshqa oyga tushadi")

    for day in (yesterday, TODAY):
        await _check(
            db, child, nurse_user, day, skin_status="clean", temperature=Decimal("36.6"), temperature_status="normal"
        )

    summary = await get_health_summary(db, tenant_id=tenant.id, period="month", anchor=TODAY)
    assert summary.total_checked == 2
    assert summary.days_with_checks == 2


async def test_a_groupless_teacher_sees_nothing(db, tenant, child, admin_user, nurse_user):
    """Guruhsiz tarbiyachiga bo'sh hisobot — butun bog'cha EMAS.

    Router bunday holatda haqiqiy guruh o'rniga hech nimaga mos kelmaydigan
    id uzatadi. `None` uzatilsa cheklov butunlay yo'qolib, guruhsiz tarbiyachi
    bog'chaning hamma ma'lumotini ko'rardi.
    """
    import uuid

    await upsert_attendance(
        db, child_id=child.id, on_date=TODAY, attendance_status="present", comment=None, marked_by=admin_user.id
    )
    await _check(
        db, child, nurse_user, TODAY, skin_status="clean", temperature=Decimal("36.6"), temperature_status="normal"
    )

    nothing = uuid.UUID("00000000-0000-0000-0000-000000000000")
    summary = await get_period_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY, group_id=nothing)
    health = await get_health_summary(db, tenant_id=tenant.id, period="day", anchor=TODAY, group_id=nothing)

    assert summary.total_present == 0
    assert health.total_checked == 0
    assert health.groups == []


async def test_the_router_sentinel_matches_the_service(db, tenant, group, teacher_user):
    """Routerdagi "guruh yo'q" qiymati haqiqiy guruh id'siga to'g'ri kelib qolmasin."""
    from app.modules.reports.router import NO_GROUP

    assert NO_GROUP != group.id
    stray = await make_user(db, tenant_id=tenant.id, role="teacher", phone="998901000077")
    assert stray.id != NO_GROUP
