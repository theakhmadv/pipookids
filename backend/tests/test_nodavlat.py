"""Davlat tizimi bilan solishtirishning testlari.

Bu yerdagi PINFL va ismlar — o'ylab topilgan. Javob SHAKLI haqiqiy tizimdan
olingan (`bf1` 1 yoki null bo'lishi, `visit_time` ichidagi `<br>`, chiqarilgan
bolaning ro'yxatda qolishi), lekin haqiqiy bolalarning ma'lumotini omborga
yozib qo'yish mumkin emas.
"""

from datetime import date

import pytest

from app.core.redis import redis_client
from app.modules.attendance.repository import upsert_attendance
from app.modules.children.models import Child
from app.modules.nodavlat import repository, service
from app.modules.nodavlat.client import (
    ABSENT,
    PRESENT,
    REJECTED,
    REVIEW,
    NodavlatError,
    RemoteGroup,
    _parse_visit,
    _parse_visit_time,
    _results,
)

ON_DATE = date(2026, 8, 7)
GROUP = RemoteGroup(external_id=7647750, name="O'rta guruh", children_count=30)


def _row(**overrides) -> dict:
    """Haqiqiy javobdagi qatorning shakli — kelgan bola."""
    row = {
        "id": 1000000001,
        "name": "TESTOV TEST TESTOVICH",
        "pinfl": "11111111111111",
        "bf1": 1,
        "spoofing": 0,
        "spoofed": 0,
        "bf2": None,
        "visit_time": "07.08.2026<br>10:16:13",
        "dismissed_at": None,
    }
    row.update(overrides)
    return row


# --- javobni o'qish ---------------------------------------------------------


def test_visit_time_strips_html_and_date():
    assert _parse_visit_time("07.08.2026<br>10:16:13") == "10:16:13"


def test_visit_time_is_none_when_absent():
    assert _parse_visit_time(None) is None
    assert _parse_visit_time("--:--") is None


def test_present_when_bf1_is_one():
    visit = _parse_visit(_row(), group=GROUP)
    assert visit.status == PRESENT
    assert visit.visit_time == "10:16:13"


def test_absent_when_bf1_is_null():
    # Haqiqiy javobda kelmagan bolada `bf1` 0 emas, NULL bo'ladi va `bf2` 1.
    visit = _parse_visit(
        _row(bf1=None, bf2=1, spoofing=None, spoofed=None, visit_time=None),
        group=GROUP,
    )
    assert visit.status == ABSENT
    assert visit.visit_time is None


def test_dismissed_date_is_parsed():
    visit = _parse_visit(
        _row(bf1=None, bf2=1, dismissed_at="07.08.2026 10:51:08"),
        group=GROUP,
    )
    assert visit.dismissed_at == date(2026, 8, 7)


def test_row_without_id_is_skipped():
    assert _parse_visit(_row(id=None), group=GROUP) is None


def test_results_accepts_both_envelopes():
    assert _results({"data": {"total": 1, "results": [{"id": 1}]}}) == [{"id": 1}]
    assert _results({"data": [{"id": 2}]}) == [{"id": 2}]


def test_results_rejects_unexpected_shape():
    with pytest.raises(NodavlatError):
        _results({"payload": []})


# --- solishtirish -----------------------------------------------------------


async def _save_remote(db, tenant, **overrides):
    row = {
        "external_child_id": 1000000001,
        "external_group_id": GROUP.external_id,
        "external_group_name": GROUP.name,
        "pinfl": "11111111111111",
        "full_name": "TESTOV TEST TESTOVICH",
        "status": PRESENT,
        "visit_time": "10:16:13",
        "spoofing": False,
        "spoofed": False,
        "dismissed_at": None,
    }
    row.update(overrides)
    await repository.upsert_visits(db, tenant_id=tenant.id, on_date=ON_DATE, rows=[row])
    await db.commit()


async def _make_child(db, tenant, group, *, pinfl: str | None) -> Child:
    child = Child(
        tenant_id=tenant.id, group_id=group.id, first_name="Test", last_name="Bola", pinfl=pinfl
    )
    db.add(child)
    await db.commit()
    return child


async def test_matching_statuses_produce_no_rows(db, tenant, group, admin_user):
    child = await _make_child(db, tenant, group, pinfl="11111111111111")
    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=ON_DATE,
        attendance_status="present",
        comment=None,
        marked_by=admin_user.id,
    )
    await db.commit()
    await _save_remote(db, tenant)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert diff.rows == []
    assert diff.compared == 1
    assert diff.matched == 1


async def test_late_counts_as_present(db, tenant, group, admin_user):
    # Davlat tizimida "kech qoldi" degan holat yo'q — skaner bolani ko'rgan,
    # ya'ni kelgan. Bu farq sifatida chiqmasligi kerak.
    child = await _make_child(db, tenant, group, pinfl="11111111111111")
    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=ON_DATE,
        attendance_status="late",
        comment=None,
        marked_by=admin_user.id,
    )
    await db.commit()
    await _save_remote(db, tenant)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert diff.rows == []


async def test_status_mismatch_is_reported(db, tenant, group, admin_user):
    child = await _make_child(db, tenant, group, pinfl="11111111111111")
    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=ON_DATE,
        attendance_status="absent",
        comment=None,
        marked_by=admin_user.id,
    )
    await db.commit()
    await _save_remote(db, tenant, status=PRESENT)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert [row.kind for row in diff.rows] == ["status_mismatch"]
    assert diff.rows[0].local_status == "absent"
    assert diff.rows[0].remote_status == PRESENT
    assert diff.matched == 0


async def test_not_marked_locally_is_reported(db, tenant, group):
    await _make_child(db, tenant, group, pinfl="11111111111111")
    await _save_remote(db, tenant)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert [row.kind for row in diff.rows] == ["not_marked"]


async def test_dismissed_child_is_not_a_status_mismatch(db, tenant, group, admin_user):
    # Chiqarilgan bola davlat tizimida har kuni "kelmagan" bo'lib turadi.
    # Uni holat farqi deb ko'rsatish har kuni takrorlanadigan soxta farq
    # berardi — sabab davomatda emas, ro'yxatdan chiqarilganida.
    child = await _make_child(db, tenant, group, pinfl="11111111111111")
    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=ON_DATE,
        attendance_status="present",
        comment=None,
        marked_by=admin_user.id,
    )
    await db.commit()
    await _save_remote(db, tenant, status=ABSENT, dismissed_at=ON_DATE)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert [row.kind for row in diff.rows] == ["dismissed"]
    assert diff.rows[0].dismissed_at == ON_DATE


async def test_child_missing_in_state_system(db, tenant, group):
    await _make_child(db, tenant, group, pinfl="22222222222222")
    await _save_remote(db, tenant, pinfl="11111111111111")

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    kinds = sorted(row.kind for row in diff.rows)
    assert kinds == ["missing_remote", "unknown_child"]
    assert diff.compared == 0


async def test_child_without_pinfl_cannot_be_compared(db, tenant, group):
    await _make_child(db, tenant, group, pinfl=None)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert [row.kind for row in diff.rows] == ["no_pinfl"]
    assert diff.compared == 0


async def test_inactive_child_is_ignored(db, tenant, group):
    child = await _make_child(db, tenant, group, pinfl="11111111111111")
    child.is_active = False
    await db.commit()

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert diff.rows == []


async def test_second_sync_overwrites_instead_of_duplicating(db, tenant, group):
    await _make_child(db, tenant, group, pinfl="11111111111111")
    await _save_remote(db, tenant, status=ABSENT, visit_time=None)
    # Ertalab hech kim skanerdan o'tmagan bo'ladi, kechqurun ro'yxat to'la —
    # ikkinchi yurish birinchisining ustiga tushishi kerak.
    await _save_remote(db, tenant, status=PRESENT, visit_time="10:16:13")

    visits = await repository.list_visits(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert len(visits) == 1
    assert visits[0].status == PRESENT
    assert visits[0].visit_time == "10:16:13"


def test_review_is_read_from_the_spoofing_flag():
    # "Tekshiruvda" qatorda `bf1` NOL bo'ladi (null emas) va `spoofing` 1.
    visit = _parse_visit(
        _row(bf1=0, spoofing=1, spoofed=0, visit_time="10.08.2026<br>12:21:38"),
        group=GROUP,
    )
    assert visit.status == REVIEW
    assert visit.visit_time == "12:21:38"


def test_rejected_is_read_from_the_spoofed_flag():
    visit = _parse_visit(_row(bf1=0, spoofing=0, spoofed=1), group=GROUP)
    assert visit.status == REJECTED


def test_confirmed_wins_over_the_other_flags():
    # Ikkitasi bir vaqtda qo'yilgan bo'lsa, tasdiqlangani ustun.
    visit = _parse_visit(_row(bf1=1, spoofing=1), group=GROUP)
    assert visit.status == PRESENT


# --- kunlik yakun ------------------------------------------------------------


async def test_daily_totals_are_counted_on_both_sides(db, tenant, group, admin_user):
    # Sahifaning eng yuqorisidagi ikki son. Ular farqlar ro'yxatidan alohida
    # sanaladi va ro'yxat bo'sh bo'lganda ham to'g'ri bo'lishi kerak.
    came = await _make_child(db, tenant, group, pinfl="11111111111111")
    late = await _make_child(db, tenant, group, pinfl="22222222222222")
    away = await _make_child(db, tenant, group, pinfl="33333333333333")

    for child, status in ((came, "present"), (late, "late"), (away, "absent")):
        await upsert_attendance(
            db,
            child_id=child.id,
            on_date=ON_DATE,
            attendance_status=status,
            comment=None,
            marked_by=admin_user.id,
        )
    await db.commit()

    await _save_remote(db, tenant, external_child_id=1, pinfl="11111111111111", status=PRESENT)
    await _save_remote(db, tenant, external_child_id=2, pinfl="22222222222222", status=PRESENT)
    await _save_remote(db, tenant, external_child_id=3, pinfl="33333333333333", status=ABSENT)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert diff.remote_present == 2
    assert diff.remote_total == 3
    # "Kech qoldi" ham kelgan — bola bog'chada.
    assert diff.local_present == 2
    assert diff.local_total == 3


async def test_review_counts_as_present_but_rejected_does_not(db, tenant, group, admin_user):
    # Tekshiruvdagi bola bog'chada: xodim FaceID ro'yxatini telefonda
    # bittalab o'tkazadi, davlat esa suratni hali tasdiqlamagan. Rad etilgani
    # esa rasmiy yozuvda kelmagan bo'lib qoladi.
    reviewed = await _make_child(db, tenant, group, pinfl="11111111111111")
    rejected = await _make_child(db, tenant, group, pinfl="22222222222222")

    for child in (reviewed, rejected):
        await upsert_attendance(
            db,
            child_id=child.id,
            on_date=ON_DATE,
            attendance_status="present",
            comment=None,
            marked_by=admin_user.id,
        )
    await db.commit()

    await _save_remote(db, tenant, external_child_id=1, pinfl="11111111111111", status=REVIEW)
    await _save_remote(db, tenant, external_child_id=2, pinfl="22222222222222", status=REJECTED)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert diff.remote_review == 1
    assert diff.remote_rejected == 1
    assert diff.remote_came == 1
    # Tekshiruvdagi bola farq bermaydi, rad etilgani beradi.
    assert [row.kind for row in diff.rows] == ["status_mismatch"]
    assert diff.rows[0].remote_status == REJECTED


async def test_breakdown_covers_every_state(db, tenant, group):
    await _save_remote(db, tenant, external_child_id=1, pinfl="11111111111111", status=PRESENT)
    await _save_remote(db, tenant, external_child_id=2, pinfl="22222222222222", status=REVIEW)
    await _save_remote(db, tenant, external_child_id=3, pinfl="33333333333333", status=REJECTED)
    await _save_remote(db, tenant, external_child_id=4, pinfl="44444444444444", status=ABSENT)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert (diff.remote_present, diff.remote_review, diff.remote_rejected, diff.remote_absent) == (
        1,
        1,
        1,
        1,
    )
    assert diff.remote_total == 4
    assert diff.remote_came == 2


async def test_local_total_counts_children_not_attendance_rows(db, tenant, group):
    # Hech kim belgilanmagan kunda ham "nechta boladan" soni to'g'ri
    # bo'lishi kerak, aks holda yakun 0/0 bo'lib ko'rinardi.
    await _make_child(db, tenant, group, pinfl="11111111111111")
    await _make_child(db, tenant, group, pinfl="22222222222222")

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert diff.local_present == 0
    assert diff.local_total == 2


# --- fon vazifasining holati ------------------------------------------------


async def test_second_start_is_refused_while_running(db, tenant):
    # Tugma ikki marta bosilsa, davlat tizimiga ikkita bir xil yurish
    # ketmasligi kerak.
    assert await service.start_sync(tenant_id=tenant.id, on_date=ON_DATE) is True
    assert await service.start_sync(tenant_id=tenant.id, on_date=ON_DATE) is False

    state, error = await service.get_sync_state(tenant_id=tenant.id, on_date=ON_DATE)
    assert state == service.SYNC_RUNNING
    assert error is None


async def test_failed_job_leaves_the_reason_and_frees_the_lock(db, tenant, monkeypatch):
    # Xato fon vazifasida yuz beradi — so'rov allaqachon javob berib bo'lgan.
    # Sababi saqlanmasa, admin ekranda "nusxa yo'q" ni ko'rib, nima uchun
    # ekanini hech qayerdan bilmasdi.
    async def _fail(on_date):
        raise NodavlatError("Login yoki parol noto'g'ri")

    monkeypatch.setattr(service, "fetch_day", _fail)

    await service.start_sync(tenant_id=tenant.id, on_date=ON_DATE)
    await service.run_sync_job(tenant.id, ON_DATE)

    state, error = await service.get_sync_state(tenant_id=tenant.id, on_date=ON_DATE)
    assert state == service.SYNC_ERROR
    assert "parol" in error
    # Qulf bo'shatilgan bo'lishi shart, aks holda keyingi urinish 15 daqiqa
    # kutib qolardi.
    assert await service.start_sync(tenant_id=tenant.id, on_date=ON_DATE) is True


async def test_successful_job_clears_an_earlier_error(db, tenant, monkeypatch):
    async def _ok(on_date):
        return []

    monkeypatch.setattr(service, "fetch_day", _ok)

    await redis_client.set(service._error_key(tenant.id, ON_DATE), "eski xato")
    await service.run_sync_job(tenant.id, ON_DATE)

    state, error = await service.get_sync_state(tenant_id=tenant.id, on_date=ON_DATE)
    assert state == service.SYNC_IDLE
    assert error is None


async def test_diff_is_scoped_to_tenant(db, tenant, group):
    from app.modules.tenants.models import Tenant

    other = Tenant(name="Boshqa bog'cha")
    db.add(other)
    await db.commit()

    await _make_child(db, tenant, group, pinfl="11111111111111")
    # Nusxa BOSHQA bog'chaga yozildi — bu bog'chaning hisobotiga tushmasligi kerak.
    await repository.upsert_visits(
        db,
        tenant_id=other.id,
        on_date=ON_DATE,
        rows=[
            {
                "external_child_id": 1000000001,
                "external_group_id": GROUP.external_id,
                "pinfl": "11111111111111",
                "full_name": "TESTOV TEST TESTOVICH",
                "status": PRESENT,
                "visit_time": "10:16:13",
                "spoofing": False,
                "spoofed": False,
                "dismissed_at": None,
            }
        ],
    )
    await db.commit()

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert [row.kind for row in diff.rows] == ["missing_remote"]


async def test_diff_row_carries_both_group_names(db, tenant, group, admin_user):
    # Bolaning guruhi ikki tizimda boshqacha bo'lishi mumkin va farqning
    # sababi ko'pincha aynan shu — ro'yxatda ikkalasi ham ko'rinishi kerak.
    child = await _make_child(db, tenant, group, pinfl="11111111111111")
    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=ON_DATE,
        attendance_status="absent",
        comment=None,
        marked_by=admin_user.id,
    )
    await db.commit()
    await _save_remote(db, tenant, status=PRESENT, external_group_name="Katta guruh")

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert [row.kind for row in diff.rows] == ["status_mismatch"]
    assert diff.rows[0].local_group == group.name
    assert diff.rows[0].remote_group == "Katta guruh"


async def test_group_name_is_none_for_older_snapshots(db, tenant, group):
    # Ustun paydo bo'lishidan oldin olingan nusxalarda nom yo'q — sahifa
    # buni bo'sh ko'rsatishi kerak, qulamasligi emas.
    await _make_child(db, tenant, group, pinfl="11111111111111")
    await _save_remote(db, tenant, external_group_name=None)

    diff = await service.compare_day(db, tenant_id=tenant.id, on_date=ON_DATE)

    assert diff.rows[0].remote_group is None
    assert diff.rows[0].local_group == group.name
