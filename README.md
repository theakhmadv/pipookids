# PipooKids

Bog'chalar uchun to'lov va boshqaruv tizimi.

Har bog'cha **alohida serverda**, o'z domenida, o'z nomi va o'z Payme kassasi
bilan ishlaydi. Ota-onalarning puli to'g'ridan-to'g'ri o'sha bog'chaga tushadi.

---

## Hujjatlar

| Hujjat | Kimga |
|---|---|
| [Yangi bog'cha ochish](docs/01-yangi-bogcha-ochish.md) | Sizga — mijoz sotganda |
| [Xizmat ko'rsatish](docs/02-xizmat-korsatish.md) | Sizga — nimadir buzilganda |
| [Arxitektura](docs/03-arxitektura.md) | Sizga yoki dasturchiga |
| [Foydalanuvchi qo'llanmasi](docs/04-foydalanuvchi-qollanmasi.md) | **Mijozga bering** — bog'cha admini uchun |
| [Ota-onalar uchun](docs/05-ota-onalar-uchun.md) | **Ota-onalarga bering** — ulanish va to'lov |
| [Ota-onalarga e'lon](docs/06-ota-onalarga-elon.md) | Mijozga — nusxa olib yuboriladigan tayyor matn |
| [Video qo'llanma](docs/07-video-qollanma.md) | Mijozga — video yozib olish uchun ssenariy |

---

## Tizim nima qiladi

### Bog'cha admini

| Bo'lim | Imkoniyatlar |
|---|---|
| Bolalar | Qo'shish, tahrirlash, guruhga biriktirish, faol/nofaol qilish, ota-ona bog'lash |
| Xodimlar | Tarbiyachi va hamshira qo'shish, tarbiyachini guruhga biriktirish, o'chirish |
| Ota-onalar | Ro'yxat, tahrirlash, farzandlarini ko'rish |
| To'lovlar | Oylik hisob generatsiyasi, qo'shimcha hisob, naqd/bank qayd etish, tarbiyachi kiritganini tasdiqlash, bekor qilish, chek chiqarish |
| Davomat | Kunlik belgilash (izoh bilan), oylik jadval |
| Ko'rik | Ertalabki tibbiy ko'rik: teri va tana harorati (aniq son), kunlik holat va tuzatish (izoh bilan) |
| Xabarlar | Guruhga, bitta ota-onaga yoki butun bog'chaga Telegram orqali |
| Davlat tizimi | nodavlat-bogcha.uz dagi davomat bilan solishtirish — kim mos kelmagani ro'yxati |
| Tarix | Kim nima o'zgartirgani — o'zgarmas yozuv |

### Tarbiyachi

O'z guruhining bolalari, davomatini belgilash (**faqat bugungi kun**), guruhidagi
ota-onalarga xabar, naqd to'lovni qayd etish (admin tasdiqlaydi). Guruhining
ertalabki ko'rigini ham ko'radi — o'qish uchun, belgilash hamshiraning ishi.

Telefon raqami orqali kiradi — kod Telegram botga keladi. Bosh sahifada o'z
guruhining ko'rsatkichlari: davomat va foizi, ertalabki ko'rik, tushum —
kunlik, haftalik, oylik va yillik kesimda.

### Hamshira

Bog'chadagi **barcha** bolalar (guruhga biriktirilmaydi) va ertalabki ko'rik:
har bir bolaning **terisi** (toza / notoza) va **tana harorati** — termometr
ko'rsatgan aniq son (`36.6`). "Normal / yuqori" holati shu sondan o'zi
hisoblanadi, chegara **37.0**.

Teri kategoriya bo'lgani uchun "Hamma terisi toza" tugmasi butun ro'yxatni bir
bosishda belgilaydi. Harorat esa har bolaga qo'lda kiritiladi va ommaviy
tugmada ataylab yo'q: o'lchanmagan sonni yozib qo'yish tibbiy yozuvni buzardi.

Belgilash **faqat bugungi kun** uchun — o'tgan kunni admin izoh bilan tuzatadi.

Kirish tarbiyachiniki bilan bir xil: telefon raqami va Telegram'dagi kod.
Botda `/korik` kun o'rtasida "kim qolib ketdi, kimda muammo bor" degan
javobni beradi.

Bosh sahifada butun bog'cha bo'yicha ko'rsatkichlar: ko'rikdan o'tganlar,
qolganlar, terisi notoza va harorati yuqori bolalar — guruhlarga bo'lib,
kunlik/haftalik/oylik/yillik kesimda. To'lov va davomat unga ochiq emas.

### Ota-ona — Telegram bot orqali

Hisob chiqarilganda xabar, bir tugma bilan Payme to'lovi, **bo'lib to'lash**
(summani chatda yozadi), farzandining davomati, to'lanmagan hisob uchun kunlik
eslatma (soat 10:00).

---

## Texnologiyalar

| Qism | Nima |
|---|---|
| Backend | Python 3.12 · FastAPI 0.115 · SQLAlchemy 2.0 · Alembic |
| Baza | PostgreSQL 16 |
| Kesh, OTP, sessiya | Redis 7 |
| Frontend | Next.js 16 · React 19 · Tailwind 4 |
| Telegram bot | aiogram 3 |
| To'lov | Payme JSON-RPC (Merchant API) |
| Email | Resend |
| Joylash | Docker Compose · nginx · Let's Encrypt |

**705 ta test**, har `push` da GitHub Actions'da ishlaydi. Testlar sxemani
`alembic upgrade head` orqali quradi — ya'ni migratsiyalar ham sinaladi.

---

## Buyruqlar

### Yangi mijoz ochish

```bash
./deploy/new-customer.sh
```

Ma'lumotlarni so'raydi, sirlarni o'zi yaratadi, serverni to'liq sozlaydi.
Batafsil: [docs/01-yangi-bogcha-ochish.md](docs/01-yangi-bogcha-ochish.md)

### Yangilanish chiqarish

```bash
./deploy/push.sh quyoshcha              # bitta mijozga
./deploy/push.sh quyoshcha --dry-run    # tegmasdan ko'rish
```

### Lokal ishga tushirish

```bash
cp backend/.env.example backend/.env
echo "JWT_SECRET_KEY=$(openssl rand -base64 48)" >> backend/.env
docker compose up -d
```

> `JWT_SECRET_KEY` standart qiymatda qolsa backend **ataylab ishga tushmaydi** —
> shuning uchun uni albatta qo'shing. `.env` da bir nechta qator bo'lsa
> oxirgisi ishlaydi.

Frontend alohida terminal'da:

```bash
cd frontend && npm install && npm run dev
```

Backend: `http://localhost:8000` · Frontend: `http://localhost:3000`

### Testlar

```bash
docker compose exec -T backend pip install -r requirements-dev.txt -q
docker compose exec -T backend python -m pytest tests/ -q
```

### Hisob yaratish

Bog'cha admini (kundalik ishning hammasi shu rol ostida — `new-customer.sh`
buni o'zi bajaradi, bu yerda lokal ishga tushirish uchun):

```bash
printf '%s\n' 'Parol123' | docker compose exec -T backend \
  python -m app.create_tenant_admin --tenant-name "Bog'cha nomi" \
  --email admin@example.uz --first-name Ism --last-name Familiya
```

Super-admin faqat bog'chalar ro'yxatini boshqaradi — bolalar, to'lovlar va
davomatga kira olmaydi:

```bash
docker compose exec -T backend python -m app.create_superadmin \
  --email root@example.uz --password 'Parol123' --first-name Ism --last-name Familiya
```

---

## Loyiha tuzilishi

```
backend/
  app/
    core/                sozlama, baza, sana (Toshkent), xavfsizlik, Telegram, Redis, email
    modules/             har biri: router · service · repository · schemas · models
      users/             kirish, rollar, xodimlar, ota-onalar
      children/          bolalar, guruhlar, ota-ona bog'lanishi
      attendance/        davomat
      health/            ertalabki tibbiy ko'rik (teri, tana harorati)
      invoices/          hisoblar, to'lovlar, Payme, xabarnomalar
      messages/          Telegram xabarlari
      reports/           dashboard va oylik hisobotlar
      nodavlat/          nodavlat-bogcha.uz bilan solishtirish (faqat o'qish)
      tenants/           bog'chalar (super-admin uchun)
      audit/             o'zgarishlar tarixi
    telegram_bot.py        ota-onalar uchun bot
    models_registry.py     barcha modellarni alembic uchun ro'yxatga oladi
    create_tenant_admin.py bog'cha + uning admini (o'rnatishda ishlatiladi)
    create_superadmin.py   super-admin — faqat kerak bo'lganda
    run_migrations.py      konteyner ishga tushganda avtomatik migratsiya
    check_nodavlat.py      davlat tizimiga ulanishni tekshirish (sozlagandan keyin)
    backfill_nodavlat.py   o'tgan kunlar davomatini keyin olib kelish
  alembic/versions/      migratsiyalar
  tests/                 705 ta test

frontend/
  app/(app)/             kirish talab qiladigan sahifalar
  app/sign-in/           kirish, parol tiklash
  app/telegram-app/      bot ichidan ochiladigan kirish
  components/            umumiy komponentlar
  lib/api.ts             backend bilan aloqa
  lib/brand.ts           bog'cha nomi

deploy/
  new-customer.sh        yangi bog'cha ochish (to'liq avtomatik)
  push.sh                yangilanish chiqarish
  backup.sh              kunlik shifrlangan zaxira
  monitor.sh             sog'liq va disk kuzatuvi
  targets/               mijoz serverlari (gitignore'da)
  customers/             yaratilgan sirlar (gitignore'da)
```

---

## Xavfsizlik — qisqacha

- Har bog'cha alohida serverda va alohida bazada
- Kod ichida ham `tenant_id` ajratishi saqlanadi (11 ta kirish yo'li tekshirilgan)
- Tarbiyachi faqat o'z guruhini, ota-ona faqat o'z farzandini ko'radi; hamshira
  butun bog'chani ko'radi, lekin faqat ertalabki ko'rikni — to'lov va davomat
  unga ochiq emas
- Parol `bcrypt`; 5 noto'g'ri urinishdan keyin 15 daqiqa blok
- Kirish, kod so'rash va parol tiklash yo'llari nginx'da **IP bo'yicha** ham
  cheklanadi — ilovaning o'z cheklovi email/telefon bo'yicha sanaydi va har
  safar boshqa raqam bilan urinishni to'smasdi. Payme va Telegram webhook'lari
  bu cheklovdan tashqarida: himoya to'lov oqimini to'sib qo'ymasligi kerak
- `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`,
  `Permissions-Policy` — har javobda
- Serverda `ufw` (faqat 22, 80, 443) va SSH'ga faqat kalit bilan kirish
- Parol bilan kiradigan adminlar (super-admin va bog'cha admini) qo'shimcha
  ravishda pochtasiga kelgan kodni kiritadi
- Refresh token brauzerda **faqat httpOnly cookie** da — JavaScript uni o'qiy
  olmaydi va u javob tanasida ham qaytmaydi; access token esa faqat xotirada,
  diskda hech narsa qolmaydi
- Sessiya **bir soat tegilmagandan keyin** tugaydi — ishlab o'tirgan odam
  chiqarib yuborilmaydi, chunki har yangilashda muddat qaytadan boshlanadi
- `Content-Security-Policy` begona skriptning ishga tushishiga yo'l qo'ymaydi
- Chiqishda va parol tiklashda barcha sessiyalar bekor qilinadi
- Nofaol qilingan hisob yangi token ololmaydi
- Payme sinov kaliti production'da qabul qilinmaydi
- Zaxiralar Telegram'ga **shifrlangan** holda ketadi
- `paid_amount` har doim tasdiqlangan to'lovlar yig'indisiga teng — test bilan qo'riqlanadi

Batafsil: [docs/03-arxitektura.md](docs/03-arxitektura.md#xavfsizlik)
