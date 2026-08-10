import uuid
from datetime import date, datetime

from pydantic import BaseModel

# Farqning turi. Frontend shu qiymatga qarab matn tanlaydi, shuning uchun ular
# ko'rinadigan yozuv emas, kalit.
#
#   status_mismatch  ikkalasida ham belgilangan, lekin holat boshqa
#   not_marked       davlat tizimida bor, biz belgilamaganmiz
#   missing_remote   bizda bor, davlat tizimining ro'yxatida yo'q
#   unknown_child    davlat tizimida bor, bizda bunday PINFL yo'q
#   dismissed        bola davlat tizimidan chiqarilgan, bizda hali faol
#   no_pinfl         bizdagi bolaning PINFL'i yo'q — solishtirib bo'lmaydi
DiffKind = str


class AttendanceDiffRow(BaseModel):
    kind: DiffKind
    child_id: uuid.UUID | None
    pinfl: str | None
    full_name: str
    # Bizdagi holat: present / late / absent / excused, yoki belgilanmagan
    # bo'lsa None.
    local_status: str | None
    # Davlat tizimidagi holat, yoki u yerda yozuv bo'lmasa None.
    remote_status: str | None
    # Bolaning guruhi ikki tomonda. Ular boshqacha bo'lishi mumkin — bola
    # bir tizimda ko'chirilib, ikkinchisida eski guruhda qolib ketishi
    # odatiy hol, va farqning sababi ko'pincha aynan shu.
    local_group: str | None
    remote_group: str | None
    visit_time: str | None
    dismissed_at: date | None


class AttendanceDiffOut(BaseModel):
    date: date

    # Sahifaning eng yuqorisidagi ikki son: "bugun davlat tizimida shuncha
    # bola keldi, bizda shuncha".
    #
    # Ular farqlar ro'yxatidan mustaqil hisoblanadi va shunday bo'lishi ham
    # kerak: ikki son bir xil bo'lsa, pastda nima yozilganidan qat'i nazar
    # kunlik yakun to'g'ri kelgan. Farq qilsa — sababi ro'yxatda.
    # Davlat tizimining to'rt holati — o'sha yerdagi hisobot ustunlariday.
    remote_present: int   # bo'lgan
    remote_review: int    # tekshiruvda
    remote_rejected: int  # qabul qilinmagan
    remote_absent: int    # bo'lmagan
    remote_total: int
    # Bog'chada bo'lgan bolalar: "bo'lgan" + "tekshiruvda". Solishtirish ham,
    # yuqoridagi son ham shu — "rad etilgan" bu yerga kirmaydi, chunki davlat
    # tizimi o'sha tashrifni hisobga olmaydi.
    remote_came: int
    local_present: int
    local_total: int

    # Solishtirishga kirgan bolalar soni — ya'ni PINFL'i ikkala tizimda ham
    # topilganlar. Foizni shundan hisoblash kerak, umumiy bolalar sonidan emas.
    compared: int
    matched: int
    rows: list[AttendanceDiffRow]
    # Nusxa qachon olingan. None bo'lsa bu kun umuman sinxronlanmagan va
    # hisobot bo'sh ko'rinadi — buni "farq yo'q" bilan adashtirmaslik kerak.
    synced_at: datetime | None
    # `idle` | `running` | `error`. Sinxronlash fonda ketgani uchun sahifa
    # tugatganini shu maydondan biladi va shu yerdan sababini o'qiydi.
    sync_state: str
    sync_error: str | None


class SyncStartedOut(BaseModel):
    date: date
    # `False` — yurish allaqachon ketyapti va ikkinchisi boshlanmadi. Bu xato
    # emas: sahifa baribir holatni kuzatishga o'tadi.
    started: bool


class SyncResultOut(BaseModel):
    date: date
    fetched: int
