# PipooKids

Bog'chalar uchun to'lov va boshqaruv tizimi. Har bog'cha o'z serverida, o'z
domenida, o'z nomi va o'z Payme hisobi bilan ishlaydi.

---

## Nima qiladi

**Bog'cha admini uchun**
- Bolalar, guruhlar, tarbiyachilar va ota-onalar ro'yxati
- Bir tugma bilan barcha bolalarga oylik hisob chiqarish
- Qo'shimcha xarajatlar uchun alohida hisob (ovqat, ekskursiya, to'garak)
- Kim to'ladi, kim qarzdor, qancha qoldi — bir ekranda
- Naqd va bank o'tkazmasini qayd etish, tarbiyachi kiritganini tasdiqlash
- Davomat jadvali va oylik hisobot
- Kim nima o'zgartirgani yozilib boradigan tarix

**Ota-ona uchun (Telegram orqali)**
- Hisob chiqarilganda darhol xabar keladi
- Bir tugma bilan Payme orqali to'lov
- Bo'lib to'lash — qancha imkoni bo'lsa, shuncha
- Farzandining davomatini ko'rish
- To'lanmagan hisob uchun kunlik eslatma

**Tarbiyachi uchun**
- O'z guruhining davomatini belgilash
- Guruhidagi ota-onalarga xabar yuborish
- Naqd to'lovni qayd etish (admin tasdiqlaydi)

---

## Nima bilan qurilgan

| Qism | Texnologiya |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Baza | PostgreSQL 16 |
| Kesh / sessiya | Redis 7 |
| Frontend | Next.js 16, React 19, Tailwind 4 |
| Bot | aiogram 3 |
| To'lov | Payme (JSON-RPC) |
| Email | Resend |
| Joylash | Docker Compose, nginx, Let's Encrypt |

Testlar: **165 ta**, har push'da GitHub Actions'da ishlaydi.

---

## Yangi bog'cha ochish

Bitta buyruq — ma'lumotlarni so'raydi, sirlarni o'zi yaratadi, serverni sozlaydi:

```bash
./deploy/new-customer.sh
```

Oldindan tayyorlash kerak bo'lgan 5 narsa (skript ham eslatadi):

| # | Nima | Qayerdan |
|---|---|---|
| 1 | Server — CPX22, Ubuntu 22.04, IPv4+IPv6 | [hetzner.com](https://www.hetzner.com) |
| 2 | Domen, DNS serverga yo'naltirilgan | [namecheap.com](https://www.namecheap.com) |
| 3 | Kassa ID va kaliti | [merchant.payme.uz](https://merchant.payme.uz) |
| 4 | Bot tokeni (har bog'chaga alohida) | [@BotFather](https://t.me/BotFather) |
| 5 | Domen qo'shilgan Resend hisobi | [resend.com](https://www.resend.com) |

Skript quyidagilarni o'zi bajaradi:

- `JWT_SECRET_KEY`, Postgres paroli, zaxira paroli va admin parolini **tasodifiy**
  yaratadi (har bog'chada boshqacha — bu majburiy)
- `.env` fayllarini yozadi va serverga joylaydi
- Docker, nginx, certbot o'rnatadi va SSL oladi
- Kodni yuborib, konteynerlarni ishga tushiradi (migratsiyalar o'zi qo'llanadi)
- Admin hisobini yaratadi
- Zaxira va monitoring cron'ini sozlaydi
- Mijozga beriladigan `TOPSHIRISH.md` faylini tayyorlaydi

Oxirida bitta qo'l ishi qoladi: Payme kabinetiga webhook manzilini kiritish —
`https://<domen>/api/payme/webhook`

Qo'lda bosqichma-bosqich: [docs/yangi-bogcha-ochish.md](docs/yangi-bogcha-ochish.md)

---

## Yangilanish chiqarish

```bash
./deploy/push.sh quyoshcha              # bitta mijozga
./deploy/push.sh quyoshcha --dry-run    # tegmasdan nima o'zgarishini ko'rish
```

Skript kodni yuboradi, konteynerlarni qayta quradi, Docker keshini tozalaydi va
health-check kutadi. Serverdagi `.env` fayllari va zaxiralarga **hech qachon**
tegmaydi.

Mijozlar 5 tadan oshsa, buni sikl bilan avtomatlashtiring — aks holda kimdir
eski versiyada qolib ketadi.

---

## Har bog'chada nima boshqacha

| | |
|---|---|
| Brend nomi | `BRAND_NAME` — ilovada, botda, emaillarda ko'rinadi |
| Domen | `FRONTEND_BASE_URL`, `CORS_ORIGINS` |
| Payme | `PAYME_MERCHANT_ID`, `PAYME_KEY` — pul to'g'ridan-to'g'ri bog'chaga tushadi |
| Telegram bot | `TELEGRAM_BOT_TOKEN` — **alohida bot shart**, bitta token ikki serverda ishlamaydi |
| Sirlar | `JWT_SECRET_KEY`, `POSTGRES_PASSWORD` — bir xil bo'lsa bir bog'cha tokeni boshqasida ishlaydi |

---

## Lokal ishga tushirish

```bash
cp backend/.env.example backend/.env
# JWT_SECRET_KEY ni to'ldiring: openssl rand -base64 48
docker compose up -d
```

Frontend alohida:

```bash
cd frontend && npm install && npm run dev
```

Testlar:

```bash
docker compose exec -T backend pip install -r requirements-dev.txt -q
docker compose exec -T backend python -m pytest tests/ -q
```

Migratsiyalar konteyner ishga tushganda avtomatik qo'llanadi. Testlar ham
`alembic upgrade head` orqali sxema quradi — ya'ni migratsiyalar sinaladi.

---

## Xizmat ko'rsatish

**Zaxira** — har kuni 03:00 da, shifrlangan holda Telegram'ga keladi. Ochish:

```bash
gpg --decrypt --batch --passphrase '<BACKUP_PASSPHRASE>' zaxira.sql.gz.gpg > zaxira.sql.gz
```

**Monitoring** — har 5 daqiqada. Sayt javob bermasa, konteyner to'xtasa yoki
disk 80% dan oshsa Telegram'ga xabar keladi.

**Xatolar** — backend'da kutilmagan xato bo'lsa, `ADMIN_ALERT_CHAT_ID` ga
bog'cha nomi bilan xabar keladi (5 daqiqalik takrorlanish himoyasi bilan).

**Sog'liq**:

```bash
curl -s https://<domen>/api/health
# {"status":"ok","database":"ok","cache":"ok"}
```

Baza yoki Redis javob bermasa `503` qaytadi.

---

## Loyiha tuzilishi

```
backend/
  app/core/           sozlama, baza, xavfsizlik, Telegram, Redis
  app/modules/        users, children, attendance, invoices, messages,
                      reports, tenants, audit — har biri
                      router / service / repository / schemas / models
  app/telegram_bot.py ota-onalar uchun bot
  alembic/versions/   migratsiyalar
  tests/              165 ta test
frontend/
  app/(app)/          kirish talab qiladigan sahifalar
  app/sign-in/        kirish, parol tiklash
  app/telegram-app/   bot ichidan ochiladigan kirish
  lib/api.ts          backend bilan aloqa
deploy/
  new-customer.sh     yangi bog'cha ochish
  push.sh             yangilanish chiqarish
  backup.sh           kunlik shifrlangan zaxira
  monitor.sh          sog'liq va disk kuzatuvi
docs/
```

---

## Ma'lumot va xavfsizlik

- Har bog'cha alohida serverda va alohida bazada — bir-birining ma'lumotini
  ko'rmaydi
- Kod ichida ham `tenant_id` bo'yicha ajratish saqlanadi (11 ta kirish yo'li
  bo'yicha tekshirilgan)
- Tarbiyachi faqat o'z guruhini, ota-ona faqat o'z farzandini ko'radi
- Parol `bcrypt` bilan saqlanadi; kirishda 5 urinishdan keyin 15 daqiqa blok
- Chiqishda va parol tiklashda barcha sessiyalar bekor qilinadi
- Nofaol qilingan hisob yangi token ololmaydi
- Payme sinov kaliti production'da qabul qilinmaydi
- Zaxiralar Telegram'ga shifrlangan holda ketadi (ichida bolalar PINFIL'i va
  ota-onalar pasport ma'lumotlari bor)
- Pul hisobi: `paid_amount` har doim tasdiqlangan to'lovlar yig'indisiga teng —
  bu testlar bilan qo'riqlanadi
