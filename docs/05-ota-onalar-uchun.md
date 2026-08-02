# Ota-onalar uchun qo'llanma

Tizim ota-ona tomondan qanday ishlaydi: ulanishdan to'lovgacha.

> Bu hujjat **ota-onalarga beriladi**. Texnik atamalar ishlatilmagan.
> Bog'cha admini uchun alohida qo'llanma bor:
> [04-foydalanuvchi-qollanmasi.md](04-foydalanuvchi-qollanmasi.md)

---

## Mundarija

1. [Qisqacha: tizim nima qiladi](#1-qisqacha-tizim-nima-qiladi)
2. [Botga ulanish](#2-botga-ulanish)
3. [To'lovni ko'rish](#3-tolovni-korish)
4. [To'lash](#4-tolash)
5. [Bo'lib to'lash](#5-bolib-tolash)
6. [Naqd to'lov](#6-naqd-tolov)
7. [Eslatmalar](#7-eslatmalar)
8. [Davomat](#8-davomat)
9. [Ilova](#9-ilova)
10. [Tez-tez so'raladigan savollar](#10-tez-tez-soraladigan-savollar)

---

## 1. Qisqacha: tizim nima qiladi

Bog'cha oylik to'lovni tizimga kiritadi. Siz o'sha zahoti Telegramda xabar
olasiz va **o'sha xabardagi tugma orqali** to'laysiz. Pul o'tgach hisob
avtomatik yopiladi — hech kimga kvitansiya ko'rsatish, qo'ng'iroq qilish yoki
"to'ladim" deb aytish shart emas.

```
Bog'cha hisob chiqaradi
        ↓
Sizga Telegramda xabar keladi  🧾
        ↓
"To'lash" tugmasini bosasiz    💳
        ↓
Karta ma'lumotini kiritasiz
        ↓
Hisob avtomatik yopiladi       ✅
```

Hammasi Telegram ichida. Alohida ilova o'rnatish shart emas.

---

## 2. Botga ulanish

Bu **bir marta** qilinadi.

1. Bog'cha bergan bot havolasiga o'ting
2. **/start** bosing
3. Pastda chiqqan **"📱 Telefon raqamni yuborish"** tugmasini bosing

Tugma bosilgach quyidagi javob kelishi kerak:

> Hisobingiz muvaffaqiyatli bog'landi! Endi pastdagi "Open" tugmasi orqali
> ilovaga to'g'ridan-to'g'ri kirishingiz mumkin.

### Agar "Bu raqam bog'cha tizimida topilmadi" desa

Demak bog'cha sizni hali tizimga kiritmagan yoki **boshqa raqam** kiritgan.
Bog'chaga murojaat qiling va qaysi raqam yozilganini aniqlang.

> **Muhim:** botga ulanmagunizcha siz **hech qanday xabar olmaysiz** — na
> hisob haqida, na eslatma. Shuning uchun bu birinchi qadam.

> Raqamni **tugma orqali** yuboring. Qo'lda yozilgan raqam qabul qilinmaydi —
> bu boshqa odamning nomidan ulanishning oldini oladi.

---

## 3. To'lovni ko'rish

Botda **🧾 To'lov** tugmasini bosing (yoki `/tolov` deb yozing).

To'lanmagan har bir hisob alohida xabar bo'lib keladi:

```
🧾 Ali Valiyev
📅 Davr: 2026-08
💰 Summa: 2 000 000 so'm
Holat: To'lanmagan
```

Agar bir qismini allaqachon to'lagan bo'lsangiz:

```
🧾 Ali Valiyev
📅 Davr: 2026-08
💰 Jami: 2 000 000 so'm
✅ To'langan: 800 000 so'm
📌 Qolgan qarz: 1 200 000 so'm
Holat: Qisman to'langan
```

Qarzingiz bo'lmasa: **"✅ Barcha to'lovlar amalga oshirilgan, qarzdorlik yo'q."**

### Holatlar nimani bildiradi

| Holat | Ma'nosi |
|---|---|
| To'lanmagan | Hali hech narsa to'lanmagan |
| Qisman to'langan | Bir qismi to'langan, qoldiq bor |
| Tasdiqlanishi kutilmoqda | Naqd to'lovingiz qayd etilgan, bog'cha admini tasdiqlashi kerak |

---

## 4. To'lash

Har bir to'lanmagan hisob ostida ikkita tugma bo'ladi:

| Tugma | Nima qiladi |
|---|---|
| **💳 To'lash** | Qolgan qarzni to'liq to'laydi |
| **✂️ Bo'lib to'lash** | Xohlagan summangizni to'laysiz |

**💳 To'lash** ni bossangiz Payme to'lov oynasi ochiladi. Karta ma'lumotini
kiritasiz va tasdiqlaysiz.

### Komissiya yo'q

Ekranda ko'rgan summa — to'laydigan summangiz. Ustiga hech narsa
qo'shilmaydi, ya'ni **komissiya 0%**. 2 000 000 so'mlik hisob uchun aynan
2 000 000 so'm yechiladi.

### To'lovdan keyin

Bir necha soniya ichida tasdiq xabari keladi:

```
✅ To'lov qabul qilindi

👶 Farzand: Ali Valiyev
📅 Davr: 2026-08
💰 To'landi: 2 000 000 so'm
💳 Usul: Onlayn (Payme)

Qarz to'liq yopildi. Rahmat!
```

Qoldiq qolgan bo'lsa, xabar oxirida shunday yoziladi:

```
📌 Qolgan qarz: 1 200 000 so'm
```

Hisob o'sha zahoti yangilanadi. Bog'chaga alohida xabar berish shart emas —
ular ham darhol ko'radi.

> Kvitansiya kerak bo'lsa Payme ilovasidagi to'lovlar tarixidan olasiz.

---

## 5. Bo'lib to'lash

Bir yo'la to'liq to'lash qiyin bo'lsa, hisobni bo'lib to'lash mumkin.

**✂️ Bo'lib to'lash** ni bosing. Bot chatning o'zida so'raydi:

```
✂️ Ali Valiyev — 2026-08
📌 Qolgan qarz: 2 000 000 so'm

Qancha to'lamoqchisiz? Summani raqamlarda yozib yuboring.
Masalan: 1000000

Bekor qilish uchun /tolov bosing.
```

Summani yozib yuboring. Qanday yozganingiz muhim emas — bularning **hammasi
bir xil** tushuniladi:

```
1000000        1 000 000        1,000,000        1000000 so'm
```

Bot o'sha summa uchun to'lov tugmasini beradi:

```
💳 To'lov: 1 000 000 so'm
To'lagandan keyin qoldiq: 1 000 000 so'm

    [ 💳 1 000 000 so'm to'lash ]
```

Qoldiqni keyinroq — xohlagan vaqtingizda, yana shu tartibda — to'laysiz.
Necha marta bo'lib to'lashingiz cheklanmagan.

> **Qoldiqdan ko'p yozib bo'lmaydi.** Yozsangiz bot ogohlantiradi va
> kichikroq summa so'raydi. Ya'ni ortiqcha pul yechilib ketmaydi.

> Fikringizdan qaytsangiz **/tolov** bosing — bot summani kutishni to'xtatadi.
> 15 daqiqa javob bermasangiz ham o'zi to'xtaydi.

---

## 6. Naqd to'lov

Naqd yoki bank orqali to'lasangiz, buni **bog'cha xodimi tizimga qayd etadi**.

Tarbiyachi qayd etsa, hisob **"Tasdiqlanishi kutilmoqda"** holatiga o'tadi —
bog'cha admini tekshirib tasdiqlaydi. Tasdiqlangach sizga odatdagi
**"✅ To'lov qabul qilindi"** xabari keladi.

> Shu payt onlayn to'lash tugmalari vaqtincha ishlamaydi. Bu ataylab qilingan:
> bitta qarz ikki marta to'lanib qolmasligi uchun.

---

## 7. Eslatmalar

Qarzingiz bo'lsa har kuni **soat 10:00** da eslatma keladi:

```
⏰ Eslatma: Ali Valiyev uchun to'lov hali amalga oshirilmagan

📅 Davr: 2026-08
💰 Summa: 2 000 000 so'm

Iltimos, imkon qadar tezroq to'lovni amalga oshiring.
```

Eslatmada ham to'lov tugmasi bo'ladi — darhol to'lashingiz mumkin.

> **Chat to'lib ketmaydi.** Yangi eslatma kelganda eskisi o'chiriladi, ya'ni
> chatda har doim faqat bitta — eng oxirgi — eslatma turadi.

Qarz yopilishi bilan eslatmalar to'xtaydi.

---

## 8. Davomat

Botda **📋 Davomat** tugmasini bosing (yoki `/davomat`).

Shu oyning boshidan bugungacha bo'lgan davomat chiqadi:

```
👶 Ali Valiyev
01.08 — Bor ✅
02.08 — Bor ✅
03.08 — Sababli ℹ️
04.08 — Yo'q ❌
```

| Belgi | Ma'nosi |
|---|---|
| Bor ✅ | Bog'chaga keldi |
| Yo'q ❌ | Kelmadi |
| Kech qoldi ⏱️ | Kechikib keldi |
| Sababli ℹ️ | Kasal yoki ruxsat bilan |

Ikkita farzandingiz bo'lsa, ikkalasi ham alohida ko'rsatiladi.

---

## 9. Ilova

Bot menyusidagi **"Open"** tugmasi ilovani ochadi. U yerda to'lovlar tarixi va
davomat batafsilroq ko'rinadi.

Saytga brauzerdan ham kirish mumkin: telefon raqamingizni yozasiz, **kirish
kodi botga keladi**. Parol esdan chiqmaydi, chunki parol umuman yo'q.

---

## 10. Tez-tez so'raladigan savollar

**Hech qanday xabar kelmayapti.**
Botga ulanmagansiz. `/start` bosib telefon raqamingizni tugma orqali yuboring.
Yordam bermasa, bog'cha sizni to'g'ri raqam bilan kiritganini tekshiring.

**To'lov tugmasi ko'rinmayapti.**
Hisob allaqachon to'langan, bekor qilingan yoki naqd to'lovingiz tasdiqlanishini
kutmoqda. **🧾 To'lov** ni bosib joriy holatni ko'ring.

**To'ladim, lekin hisob hali "To'lanmagan" turibdi.**
Bir necha daqiqa kuting va **🧾 To'lov** ni qayta bosing. O'zgarmasa —
bog'chaga murojaat qiling, ular Payme'dagi to'lovni ko'ra oladi.

**Ikki marta to'lab yubordim.**
Bunday bo'lmaydi: tizim qoldiqdan ortiq to'lashga ruxsat bermaydi. Qarz
yopilgan bo'lsa to'lov tugmasi umuman chiqmaydi.

**Ikkita farzandim bor.**
Har biriga alohida hisob keladi va alohida to'lanadi. **🧾 To'lov** hammasini
ko'rsatadi.

**Telefon raqamimni o'zgartirdim.**
Bog'chaga ayting — ular yangi raqamni kiritadi, keyin botga qaytadan `/start`
bosib ulanasiz.

**Botni tasodifan bloklab qo'ydim.**
Blokdan chiqaring va `/start` bosing. Blok davomida yuborilgan xabarlar
yetib bormaydi, lekin **🧾 To'lov** joriy qarzni har doim ko'rsatadi.

**Ota va ona — ikkalamiz ham ulansak bo'ladimi?**
Ha. Ikkalangiz ham botga ulansangiz, xabarlar ikkalangizga ham keladi.
