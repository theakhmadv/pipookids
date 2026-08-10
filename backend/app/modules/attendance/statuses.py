"""Davomat holatlarining yagona ta'rifi.

"Bola bog'chada bo'ldimi" degan savol butun ilova bo'ylab beriladi — hisobot,
ertalabki ko'rik ro'yxati, davlat tizimi bilan solishtirish — va har biri
javobni o'zicha yozib qo'ygan edi. Uchtasi uch xil bo'lib chiqdi:

    hisobot          present + late + excused   ← "sababli" ham kelgan
    ko'rik           present + late
    solishtirish     present + late

Natijada bir kun uchun bir xil savolga uch xil son chiqardi va qaysi biri
to'g'ri ekanini aytib bo'lmasdi. Endi ta'rif shu yerda, bitta joyda.

**"Sababli" — kelmagan.** Sabab bor, lekin bola bog'chada yo'q: uni ovqatga
qo'shib bo'lmaydi, ko'rikdan o'tkazib bo'lmaydi va davlat tizimidagi skaner
ham uni ko'rmaydi. Uni "kelgan" deb sanash davomat foizini ko'taradi va
ko'rsatkichni haqiqatdan uzoqlashtiradi.

**"Kech qoldi" — kelgan.** Bola binoda, faqat kech kirdi.
"""

# Belgilashda ruxsat etilgan hamma holat. Schemas'dagi tekshiruv shakli ham
# shu ro'yxatdan qurilishi kerak — ikkisi ajralib qolmasin.
ALL_STATUSES = ("present", "absent", "late", "excused")

# Bola bog'chada BO'LGAN holatlar.
CAME = frozenset({"present", "late"})

# Bola bog'chada BO'LMAGAN holatlar.
#
# Ikki to'plam birgalikda hamma holatni qoplaydi va kesishmaydi. Bu muhim:
# foizning maxraji shu ikkisining yig'indisi, ya'ni bittasidan tushib qolgan
# holat maxrajni jimgina kichraytirib, foizni ko'tarib yuborardi.
DID_NOT_COME = frozenset({"absent", "excused"})

assert CAME | DID_NOT_COME == set(ALL_STATUSES)
assert not (CAME & DID_NOT_COME)


def came(status: str | None) -> bool:
    """Belgilanmagan (`None`) — kelgan emas, lekin kelmagan ham emas.

    Chaqiruvchi buni ajratishi kerak: belgilanmagan kunni "kelmadi" deb
    sanash tarbiyachining ulgurmagani uchun bog'chani jazolagan bo'lardi.
    """
    return status in CAME
