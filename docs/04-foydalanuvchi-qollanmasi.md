# Foydalanuvchi qo'llanmasi

Bog'cha admini uchun. Tizimga birinchi marta kirgandan boshlab kundalik ishgacha.

> Bu hujjat **mijozga beriladi**. Texnik atamalar ishlatilmagan.

---

## Mundarija

1. [Birinchi kirish](#1-birinchi-kirish)
2. [Boshlang'ich sozlash](#2-boshlangich-sozlash)
3. [Bolalarni kiritish](#3-bolalarni-kiritish)
4. [Xodimlar: tarbiyachi va hamshira](#4-xodimlar-tarbiyachi-va-hamshira)
5. [Ota-onalar](#5-ota-onalar)
6. [To'lovlar](#6-tolovlar)
7. [Davomat](#7-davomat)
8. [Ertalabki ko'rik](#8-ertalabki-korik)
9. [Xabarlar](#9-xabarlar)
10. [Bosh sahifa va tarix](#10-bosh-sahifa-va-tarix)
11. [Ota-ona nima ko'radi](#11-ota-ona-nima-koradi)
12. [Tez-tez so'raladigan savollar](#12-tez-tez-soraladigan-savollar)

---

## 1. Birinchi kirish

Saytga kiring (masalan `https://quyoshcha.uz`) → **"Email va parol bilan kirish"**

Emailingiz va parolingizni kiriting — ular sizga topshirilgan.

So'ng **pochtangizga 6 xonali kod keladi** — uni kiritganingizdan keyin
tizimga kirasiz. Kod 5 daqiqa amal qiladi. Kelmasa "Spam" papkasini ham
tekshiring.

> Ya'ni parolingizni kimdir bilib qolsa ham, pochtangizsiz kira olmaydi.

> **Birinchi ish:** parolni o'zgartiring. Yuqori o'ng burchakdagi ismingizni
> bosing → parolni yangilash. Agar bunday imkoniyat ko'rinmasa, kirish
> sahifasidagi **"Parolni unutdingizmi?"** orqali yangi parol o'rnating.

---

## 2. Boshlang'ich sozlash

Tartib muhim — har bir qadam oldingisiga tayanadi:

```
Guruhlar  →  Bolalar  →  Tarbiyachilar  →  Ota-onalar  →  To'lovlar
```

### Guruh yaratish

**Bolalar** bo'limi → **"+ Guruh qo'shish"**

| Maydon | Misol |
|---|---|
| Nomi | Kichik guruh, Katta guruh, "Quyoshcha" |
| Yosh oralig'i | 3-4 yosh |
| Tarbiyachilar | Bir nechtasini belgilash mumkin — ikki smena, yordamchi |

Barcha guruhlarni oldin yarating — bolani kiritganda guruh tanlash kerak bo'ladi.

Bir tarbiyachi bir vaqtda bitta guruhda bo'ladi: boshqa guruhga belgilansa,
eskisidan o'zi yechiladi. Guruhda esa nechta bo'lsa ham bo'laveradi va
har biri o'sha guruhning davomatini, xabarlarini va hisobotini ko'radi.

---

## 3. Bolalarni kiritish

**Bolalar** → **"+ Bola qo'shish"**

| Maydon | Talab |
|---|---|
| Ismi, Familyasi | **Majburiy** |
| Otasining ismi | Ixtiyoriy |
| Tug'ilgan sana | Ixtiyoriy |
| Guvohnoma seriya va raqami | Ixtiyoriy, ko'rinishi tekshirilmaydi |
| PINFIL | Ixtiyoriy, kiritilsa 14 ta raqam |
| Guruh | Ixtiyoriy — bo'sh qoldirilsa "Guruhsiz" |

> **Faqat ism va familya majburiy.** Bola bog'chaga hujjatlari to'liq bo'lmagan
> holda ham keladi: guvohnomasi qo'lda yo'q, PINFLi keyin aniqlanadi, guruhi
> hali tanlanmagan. Shunday bo'lsa bolani hozir kiritib qo'ying —
> yetishmaganini keyin **⋮** → **Ko'rish** → **Tahrirlash** dan to'ldirasiz.
> O'ylab topilgan raqam yozishdan ko'ra bo'sh qoldirgan yaxshi.

> **Guvohnoma raqamining shakli tekshirilmaydi.** Hujjatda qanday bo'lsa
> shunday yozing: `T 45689115`, `III-SR 0016862`, kirill harflari bilan
> `VII-ИК 723272` — hammasi qabul qilinadi. Seriya bilan raqam alohida
> kataklarda, `№` belgisini yozish shart emas.

> **PINFIL takrorlanmaydi.** Bir bolani ikki marta kiritmoqchi bo'lsangiz, tizim
> to'xtatadi va kim allaqachon kiritilganini aytadi. Bu 150 bolani kiritishda
> adashib ketmaslik uchun. Bo'sh qoldirilgan PINFLlar bir-biriga xalaqit
> bermaydi — PINFLsiz bolalar istagancha bo'lishi mumkin.

### Bolani tahrirlash yoki o'chirish

Bola qatoridagi **⋮** tugmasi → **Ko'rish** → ochilgan panelda **Tahrirlash**.

**Bola bog'chadan ketsa** — o'chirmang, **"Nofaol"** qiling. Shunda:
- Oylik hisob unga chiqarilmaydi
- Eski to'lovlari va davomati saqlanib qoladi
- Kerak bo'lsa qaytadan faollashtirasiz

O'chirish faqat xato kiritilgan bolaga. Agar unga hisob chiqarilgan bo'lsa,
tizim o'chirishga ruxsat bermaydi.

---

## 4. Xodimlar: tarbiyachi va hamshira

**Xodimlar** → **"+ Xodim qo'shish"** → birinchi maydonda **rolni** tanlaysiz:
**Tarbiyachi** yoki **Hamshira**.

Telefon raqami ikkalasi uchun ham majburiy — xodim **shu raqam orqali** tizimga
kiradi. Tarbiyachiga guruhni ham darhol biriktiring; hamshirada guruh maydoni
umuman yo'q, chunki u butun bog'chani ko'radi.

### Xodim qanday kiradi

1. Botga o'tadi (`@quyoshcha_bogcha_bot`)
2. **/start** bosadi
3. **"📱 Telefon raqamni yuborish"** tugmasini bosadi
4. Saytga kirib, telefon raqamini yozadi → kod botga keladi

### Tarbiyachi nima qila oladi

| Qila oladi | Qila olmaydi |
|---|---|
| O'z guruhining bolalarini ko'rish | Boshqa guruhni ko'rish |
| Davomat belgilash — **faqat bugungi kun** | O'tgan kunlarni o'zgartirish |
| Guruhining ertalabki ko'rigini **ko'rish** | Ko'rikni belgilash — bu hamshiraning ishi |
| Guruhidagi ota-onalarga xabar | Butun bog'chaga e'lon |
| Naqd to'lovni qayd etish | To'lovni yakuniy tasdiqlash |

Tarbiyachi qayd etgan to'lov **siz tasdiqlaguningizcha** hisobga olinmaydi.

### Hamshira nima qila oladi

| Qila oladi | Qila olmaydi |
|---|---|
| **Barcha** guruhdagi bolalarni ko'rish | Bolani qo'shish yoki tahrirlash |
| Ertalabki ko'rikni belgilash — **faqat bugungi kun** | O'tgan kunlarni o'zgartirish |
| — | To'lovlar, davomat, xabarlar |

Hamshiraning ishi [8-bo'limda](#8-ertalabki-korik) batafsil.

---

## 5. Ota-onalar

**Bolalar** → **"+ Ota-ona qo'shish"**

Bu yerda **hech bir maydon majburiy emas** — ismi ma'lum bo'lsa, faqat shuni
yozib qo'ysangiz ham bo'ladi. Odatda ota-onani darhol **bolaga bog'lab**
yaratasiz: farzandini tanlaysiz va munosabatini ko'rsatasiz (otasi / onasi).

Bir bolaga ikkita ota-ona bog'lash mumkin — ikkalasi ham xabar oladi.

Ikkitasini bo'sh qoldirishning oqibati bor, shuni bilib turing:

| Bo'sh qolsa | Nima bo'ladi |
|---|---|
| **Telefon** | Ota-ona tizimga kira olmaydi (kirish kodi shu raqamga bog'langan) va Telegram xabarlarini olmaydi. Raqamini keyin tahrirlashdan qo'shsangiz darhol ishlab ketadi. |
| **PINFIL** va farzandi | Ota-onani keyinroq bolaga bog'lab bo'lmaydi — quyidagi bog'lash oynasi aynan PINFIL bo'yicha qidiradi. Avval tahrirlashdan PINFLini qo'shing. |

### Mavjud ota-onani boshqa farzandga bog'lash

Bir oilada ikki bola bo'lsa, ota-onani qaytadan yaratmang.

**Bolalar** → **"Ota-onani bolaga bog'lash"** → bolani tanlang va ota-onaning
PINFIL raqamini kiriting.

### Ota-ona qanday ulanadi

Yuqoridagi tarbiyachi bilan bir xil: botga `/start`, telefon raqam yuboradi.

> **Muhim:** ota-ona botga ulanmaguncha **hech qanday xabar olmaydi**.
> Yangi ota-ona qo'shganda buni albatta tushuntiring.

---

## 6. To'lovlar

Eng ko'p ishlatiladigan bo'lim.

### Oylik hisob chiqarish

**To'lovlar** → **"+ Oylik generatsiya"**

| Maydon | Izoh |
|---|---|
| Davr | Qaysi oy uchun |
| Summa | Har bolaga bir xil summa |
| Guruh | Bo'sh qoldirsangiz — barcha bolalarga |
| Izoh | Ixtiyoriy |

Bosgandan keyin: hisoblar yaratiladi va **ota-onalarga Telegram orqali xabar
ketadi**. 150 bola bo'lsa xabarlar bir necha daqiqada yetib boradi — sahifani
kutib turish shart emas.

> **Ikki marta bossangiz xavfli emas.** Tizim allaqachon hisob chiqarilgan
> bolalarni o'tkazib yuboradi va shunday deb yozadi: *"0 ta invoys yaratildi.
> 150 ta bola o'tkazib yuborildi."*
>
> **Nofaol bolalarga** hisob chiqarilmaydi.

### Qo'shimcha hisob

Ovqat, ekskursiya, to'garak uchun — **"+ Invoys yaratish"**.

Bir oyga bitta bolaga **xohlagancha** qo'shimcha hisob chiqarish mumkin.

Jadvalda ular **"Qo'shimcha"** deb belgilanadi, oylik to'lov esa **"Oylik"**.

### Bo'limlar nimani ko'rsatadi

| Bo'lim | Nima |
|---|---|
| **Kutilmoqda** | Yig'ilishi kerak bo'lgan **qarz** — hisoblarning to'liq qiymati emas |
| **Tasdiqlanishi kutilmoqda** | Tarbiyachi qayd etgan, siz tasdiqlashingiz kerak |
| **To'langan** | Haqiqatda **tushgan pul** |
| **Bekor qilingan** | — |

> Bir hisob ikkala bo'limda ham bo'lishi mumkin. 1 000 000 lik hisobdan 400 000
> to'langan bo'lsa: "To'langan" ga 400 000, "Kutilmoqda" ga 600 000 qo'shiladi.
> Shuning uchun ikkala raqam qo'shilganda chiqarilgan hisoblarga teng bo'ladi.

**"Barcha oylar"** tugmasi — barcha davrlarni bir ro'yxatda ko'rsatadi.

### Naqd yoki bank to'lovini qayd etish

Hisob qatorida **⋮** → **"Naqd/bank qayd etish"**

Summa maydoni qolgan qarz bilan to'ldirilgan bo'ladi. **Ota-ona kamroq
keltirsa — summani o'zgartiring.** Hisob "Qisman to'langan" bo'lib qoladi va
qoldiq saqlanadi.

Bank o'tkazmasi tanlansa, kvitansiyadagi sanani ham kiriting.

### Tarbiyachi qayd etganini tasdiqlash

**"Tasdiqlanishi kutilmoqda"** bo'limi → **⋮** → **Tasdiqlash** yoki **Rad etish**.

Rad etganda sabab yozasiz — u tarbiyachiga ko'rinadi.

### Hisobni tahrirlash va bekor qilish

**Tahrirlash** — summani o'zgartirish. Allaqachon to'langan miqdordan pastga
tushirib bo'lmaydi.

**Bekor qilish** — faqat **hech narsa to'lanmagan** hisobga. Puli tushgan
hisobni bekor qilib bo'lmaydi (pul qaytarilishi kerak).

### Chek chiqarish

Hisobni oching → **"Yuklab olish"** → brauzer chop etish oynasi ochiladi.
U yerdan PDF sifatida saqlash mumkin.

---

## 7. Davomat

**Davomat** → oylik jadval. Har bola qatori, har kun ustuni.

Katakni bosib holatni belgilaysiz:

| Holat | |
|---|---|
| Bor ✅ | Keldi |
| Yo'q ❌ | Kelmadi |
| Kech qoldi ⏱️ | |
| Sababli ℹ️ | Kasal, ruxsat |

> **Siz istalgan kunni** o'zgartira olasiz, lekin **izoh yozish majburiy** —
> kim va nima uchun o'zgartirgani tarixda qoladi.
>
> **Tarbiyachi faqat bugungi kunni** belgilaydi.

Oyni almashtirish uchun yuqoridagi **← Oldingi oy** / **Keyingi oy →**.

---

## 8. Ertalabki ko'rik

**Ko'rik** → bir kunning ro'yxati: bog'chadagi **barcha faol bolalar**, har
birida ikkita ustun.

| Ustun | Nima kiritiladi |
|---|---|
| **Teri** | Tugma: Toza / Notoza |
| **Tana harorati** | Termometr ko'rsatgan **aniq son**: `36.6` |

Harorat "normal" yoki "yuqori" ekanini tizim **o'zi aniqlaydi** — alohida
tugma bosish shart emas. Chegara **37.0**: shundan boshlab katak qizarib
turadi va bola "e'tibor talab qiladi" ga tushadi.

> Vergul ham, nuqta ham bo'ladi (`36,6` va `36.6` bir xil). `34.0` dan past
> yoki `42.0` dan yuqori son qabul qilinmaydi — bu `36.6` o'rniga `366` terib
> yuborishdan saqlaydi.

Bu bo'limni **hamshira** to'ldiradi — tarbiyachi bolalarni "keldi / kelmadi"
deb belgilaganidek, hamshira ertalab har bir bolani ko'rikdan o'tkazadi.

### Kunning holati

Ro'yxatdan yuqorida uchta raqam turadi — ular birinchi ko'rinadigan narsa,
chunki 150 qatorli ro'yxatni ko'zdan kechirib javob topish kerak bo'lardi:

| Raqam | Nima |
|---|---|
| **Ko'rikdan o'tdi** | Terisi belgilangan **va** harorati o'lchangan bolalar |
| **Qolgan** | Yarim yoki umuman to'ldirilmaganlar |
| **E'tibor talab qiladi** | Terisi notoza yoki harorati 37.0 dan yuqori bo'lganlar |

> **Belgilanmagan** bola "hammasi joyida" degani **emas**. Shuning uchun
> to'ldirilmagan katak bo'sh turadi — kim o'tkazib yuborilgani ko'rinib tursin.

### Tez to'ldirish

Odatda deyarli hamma bolaning terisi toza. Shuning uchun **"Hamma terisi toza
(N ta)"** tugmasi ro'yxatning teri ustunini bir bosishda to'ldiradi — hamshira
keyin faqat istisnolarni qaytarib bosadi.

> **Harorat bu tugmaga kirmaydi va bu ataylab.** Harorat — termometr bilan
> o'lchangan son; uni butun ro'yxatga bir xil qilib qo'yish hech qachon
> o'lchanmagan raqamni yozib qo'yish bo'lardi. Uni har bolaga qo'lda kiritasiz.

Filter va qidiruv shu yerda ham ishlaydi: guruh bo'yicha filtrlab qo'yilsa,
tugma **faqat ko'rinib turgan bolalarga** tegishli bo'ladi.

### Kimga nima ruxsat

> **Hamshira faqat bugungi kunni** belgilaydi.
>
> **Siz istalgan kunni** tuzata olasiz, lekin **izoh yozish majburiy** — xuddi
> davomatdagi kabi.
>
> **Tarbiyachi o'z guruhining ko'rigini ko'radi**, lekin belgilay olmaydi.
> Bu unga kun davomida kerak: kimning terisida muammo borligi yoki kim
> harorat bilan kelgani tarbiyachiga ham ta'sir qiladi.

Kunni almashtirish uchun yuqoridagi **‹** / **›** tugmalari yoki sana maydoni.

### Botda

Hamshira kun davomida telefonda bo'ladi, kompyuter oldida emas. Botda
**/korik** (yoki **🩺 Ko'rik** tugmasi) qisqa javob beradi: nechta bola
o'tdi, kimda muammo bor va kim qolib ketdi.

---

## 9. Xabarlar

**Xabarlar** → xabar turini tanlaysiz:

| Turi | Kimga |
|---|---|
| Guruhga | Tanlangan guruh bolalarining ota-onalariga |
| Bitta ota-onaga | Telefon raqami bo'yicha |
| Umumiy e'lon | Bog'chadagi barcha ota-onalarga |

Xabar **Telegram orqali** boradi. Faqat botga ulangan ota-onalar oladi.

> Ko'p ota-onaga yuborilganda xabarlar bir necha daqiqada yetib boradi.
> "Yuborildi" degan javobni ko'rgach sahifani yopishingiz mumkin — yuborish
> orqa fonda davom etadi. **Qayta bosmang**, aks holda hamma ikki marta oladi.

---

## 10. Bosh sahifa va tarix

**Bosh sahifa** — bugungi holat:
- Bugun kelgan bolalar (guruhlar bo'yicha)
- Bugun tushgan pul

**Tarix** — kim nima o'zgartirgani. Bola qo'shildi, hisob bekor qilindi, to'lov
tasdiqlandi — hammasi ism va vaqt bilan yozilib boradi. Bu yozuvlarni
o'chirib bo'lmaydi.

---

## 11. Ota-ona nima ko'radi

Ota-ona hamma narsani **Telegram bot** orqali qiladi.

### Bot buyruqlari

| Buyruq | Nima |
|---|---|
| `/tolov` yoki **🧾 To'lov** | To'lanmagan hisoblar |
| `/davomat` yoki **📋 Davomat** | Shu oygi davomat |
| `/men` yoki **👤 Men** | Hisob ma'lumotlari |

### To'lash

Har to'lanmagan hisob ostida ikkita tugma:

**💳 To'lash** — qolgan qarzni to'liq. Payme oynasi ochiladi.

**✂️ Bo'lib to'lash** — bot chatda so'raydi:

```
✂️ Ali Valiyev — 2026-08
📌 Qolgan qarz: 2 000 000 so'm

Qancha to'lamoqchisiz? Summani raqamlarda yozib yuboring.
```

Ota-ona raqam yozadi (`1 000 000`, `1000000`, `500000 so'm` — hammasi
tushuniladi), bot o'sha summa uchun to'lov tugmasini beradi.

To'lovdan keyin hisob avtomatik yangilanadi — siz qo'lda hech narsa
qilmaysiz.

### Eslatmalar

Har kuni soat **10:00** da to'lanmagan hisoblar uchun eslatma ketadi. Chatda
faqat **oxirgi** eslatma qoladi — eskisi o'chiriladi.

### Ilova

Bot menyusidagi **"Open"** tugmasi ilovani ochadi — u yerda ota-ona to'lovlar
tarixini va davomatni batafsil ko'radi.

---

## 12. Tez-tez so'raladigan savollar

**Ota-ona xabar olmayapti.**
Botga ulanganmi? U `/start` bosib telefon raqamini yuborishi kerak. Bola bilan
bog'langanmi? Bolani ochib, "Ota-onalar" bo'limini tekshiring.

**Oylik generatsiyani ikki marta bosdim.**
Muammo yo'q — tizim dublikat yaratmaydi va nechta o'tkazib yuborilganini
aytadi.

**Ota-ona ortiqcha pul to'lab yubordi.**
Tizim qoldiqdan ko'p to'lashga ruxsat bermaydi. Payme'da ham, naqdda ham.

**Bolani noto'g'ri guruhga qo'ydim.**
Bolani oching → Tahrirlash → guruhni o'zgartiring. Hisoblari va davomati
saqlanadi.

**Bola bog'chadan ketdi.**
O'chirmang — **Nofaol** qiling. Tarixi saqlanadi, yangi hisob chiqarilmaydi.

**Tarbiyachi o'tgan kun davomatini o'zgartirmoqchi.**
U faqat bugungi kunni belgilaydi. O'tgan kunlarni siz o'zgartirasiz — izoh bilan.

**Parolni unutdim.**
Kirish sahifasida **"Parolni unutdingizmi?"** → emailingizga havola keladi.

**Hisobni bekor qila olmayapman.**
Demak unga pul tushgan. Puli tushgan hisobni bekor qilib bo'lmaydi. Summani
tahrirlashingiz mumkin (to'langan miqdordan past bo'lmasa).

**Sayt ochilmayapti.**
Bir necha daqiqa kuting va qayta urinib ko'ring. Davom etsa — bizga xabar
bering, tizim holatini tekshiramiz.
