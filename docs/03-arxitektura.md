# Arxitektura

Kod bilan tekshirilgan holat. O'zgarish kiritganda bu hujjatni ham yangilang.

---

## Umumiy tuzilish

```
                       ┌─────────────────────────┐
   Admin, tarbiyachi   │  nginx (SSL, 443)       │
   brauzer orqali  ──► │                         │
                       │  /      → :3000 Next.js │
   Ota-ona bot     ──► │  /api/  → :8000 FastAPI │
   orqali              └───────────┬─────────────┘
                                   │
                    ┌──────────────┼──────────────┐
                    │              │              │
              ┌─────▼────┐  ┌──────▼─────┐  ┌────▼─────┐
              │ backend  │  │    bot     │  │ frontend │
              │ FastAPI  │  │  aiogram   │  │  Next.js │
              └─────┬────┘  └──────┬─────┘  └──────────┘
                    │              │
              ┌─────▼──────────────▼─────┐
              │  PostgreSQL  │   Redis   │
              └──────────────────────────┘
                    │
              ┌─────▼──────────────────────┐
              │ Payme · Telegram · Resend  │
              │ nodavlat-bogcha (o'qish)   │
              └────────────────────────────┘
```

**Beshta konteyner**, hammasi bitta `docker-compose.prod.yml` da:
`postgres`, `redis`, `backend`, `bot`, `frontend`.

`backend` va `bot` bir xil image'dan quriladi, faqat buyrug'i boshqa. Ikkalasi
ham ishga tushganda `app.run_migrations` ni chaqiradi — Postgres advisory lock
bilan, shuning uchun bir vaqtda ko'tarilsalar ham bir-birining ustidan
yugurmaydi.

---

## Nega har bog'cha alohida serverda

Kodda multi-tenant ajratish bor (`tenant_id` har bir so'rovda) va u ishlaydi.
Lekin **sotishda har bog'cha o'z serveriga joylashtiriladi**:

| Sabab | Izoh |
|---|---|
| **Payme** | Har bog'cha o'z kassasiga ega bo'lishi kerak. Bitta o'rnatmada bitta `PAYME_MERCHANT_ID` bo'ladi. Aks holda hammaning puli bir hisobga tushadi — bu litsenziya talab qiladigan agregator faoliyati. |
| **Telegram** | Bitta bot tokeni bitta jarayonda ishlaydi (`409 Conflict`). Har bog'chaga alohida bot kerak, demak alohida `bot` konteyneri. |
| **To'lovni to'xtatish** | To'lamagan mijozning serverini to'xtatasiz. Boshqasiga tegmaydi. |
| **Ajratish** | Bir bog'chadagi og'ir so'rov yoki xato boshqasiga ta'sir qilmaydi. |

Ichkaridagi `tenant_id` mantiqi baribir saqlanadi — u himoyaning ikkinchi
qatlami va super-admin panelini ishlatadi.

---

## Backend modullari

Har modul bir xil tuzilishga ega:

```
router.py       HTTP marshrutlari, rol tekshiruvi, xatolarni HTTP kodiga o'girish
service.py      biznes mantiq, tranzaksiyalar, audit yozuvlari
repository.py   faqat baza so'rovlari
schemas.py      Pydantic — kirish/chiqish shakllari
models.py       SQLAlchemy jadvallar
```

| Modul | Nima uchun |
|---|---|
| `users` | Kirish (parol / OTP / Telegram), rollar, xodim va ota-ona yaratish, sessiyalarni bekor qilish |
| `children` | Bolalar, guruhlar, ota-ona bog'lanishi |
| `attendance` | Kunlik davomat |
| `health` | Ertalabki tibbiy ko'rik — teri holati va tana haroratining soni; ro'yxat o'sha kuni kelganlar bilan cheklanadi |
| `invoices` | Hisoblar, to'lovlar, Payme integratsiyasi, Telegram xabarnomalari |
| `messages` | Guruh / shaxsiy / umumiy e'lonlar |
| `reports` | Dashboard va davr bo'yicha hisobotlar (kunlik/haftalik/oylik/yillik) |
| `tenants` | Bog'chalar — faqat super-admin |
| `audit` | O'zgarishlar tarixi |
| `nodavlat` | nodavlat-bogcha.uz dagi davomatni bizniki bilan solishtirish — **faqat o'qish**. Nusxa har kecha 23:59 da olinadi |

---

## Rollar va ruxsatlar

| Rol | Kirish usuli | Ko'radi |
|---|---|---|
| `super_admin` | Email + parol + **email OTP** | Barcha bog'chalar (platforma egasi) |
| `tenant_admin` | Email + parol + **email OTP** | O'z bog'chasining hammasi |
| `teacher` | Telefon + **Telegram OTP** | Faqat o'z guruhi (ko'rikni o'qiydi, belgilamaydi) |
| `nurse` | Telefon + **Telegram OTP** | Butun bog'chaning bolalari — **faqat ertalabki ko'rik** |
| `parent` | Telefon + **Telegram OTP** yoki bot WebApp | Faqat o'z farzandi |

Hamshira guruhga biriktirilmaydi: uning ishi butun bog'cha bo'yicha, shuning
uchun cheklov guruhda emas, **bo'limlarda** — to'lovlar, davomat va xabarlar
unga umuman ochiq emas.

Ruxsat ikki qatlamda tekshiriladi:

1. **Router** — `require_roles(...)` bilan rol darajasida
2. **Service** — ma'lumot darajasida: tarbiyachi so'ragan bola uning guruhidami,
   ota-ona so'ragan invoys uning farzandinikimi

Ikkinchisi muhim: rol to'g'ri bo'lsa ham, begona ma'lumotga kira olmaydi.

---

## Kirish va sessiya

```
Login → access token (30 daqiqa)  +  refresh token (1 soat)
             ↓                              ↓
      faqat JS xotirasida          httpOnly cookie'da
      (diskda qolmaydi)            (JavaScript ko'rmaydi)
             ↓                              ↓
   Authorization: Bearer <access>   brauzer o'zi qo'shadi
             ↓                              ↓
      eskirsa → /auth/refresh ──────────────┘
```

**Tokenlar qayerda turadi.** Ikkalasi ham `localStorage` da emas. Refresh token
`httpOnly` cookie'da — sahifaga begona skript kirsa ham (XSS) uni o'qib
chiqarib bo'lmaydi. Access token esa oddiy o'zgaruvchida: u 30 daqiqada
eskiradi va sahifa yangilanishi bilan yo'qoladi, o'rniga cookie orqali yangisi
olinadi. Ya'ni diskda hech narsa qolmaydi.

**Bir soat — umr emas, kutish muddati.** `/auth/refresh` access token bilan
birga YANGI refresh token ham beradi va cookie qaytadan yoziladi, ya'ni soat
har safar noldan boshlanadi. Ishlab o'tirgan odam ish o'rtasida chiqarib
yuborilmaydi; bir soat jimlikdan keyin esa sessiya yopiladi va qaytadan kirish
kerak bo'ladi.

Ilgari bu bir kun edi va u umr sifatida ishlardi: admin brauzerni yopib, bir
necha soatdan keyin qaytsa, hech narsa so'ralmay kirib ketaverardi — kirishning
o'zi parol va pochtadagi kodni talab qilsa ham.

Kod: [`app/core/cookies.py`](../backend/app/core/cookies.py) va
[`frontend/lib/auth.ts`](../frontend/lib/auth.ts).

**Sessiyani bekor qilish.** JWT holatsiz, shuning uchun tokenning o'zini
o'chirib bo'lmaydi. Buning o'rniga Redis'da `auth:revoked_before:<user_id>`
kaliti saqlanadi — undan **oldin berilgan** refresh tokenlar rad etiladi.

Bekor qilinadigan holatlar:
- `/auth/logout` — foydalanuvchi chiqqanda
- Parol tiklanganda — o'g'irlangan parol bilan kirgan odam chiqib ketadi

Access token 30 daqiqagacha amal qiladi. Ya'ni hisobni nofaol qilganingizdan
keyin foydalanuvchi eng ko'pi 30 daqiqa ichida chiqadi (`/auth/me` esa `is_active`
ni har so'rovda tekshiradi, shuning uchun sahifalar darhol ishlamay qoladi).

**Urinishlarni cheklash.** 5 noto'g'ri urinishdan keyin 15 daqiqa blok. Bu
Redis'da saqlanadi va **Redis o'chsa cheklovsiz davom etadi** — parol va OTP
tekshiruvi baribir joyida, hamma kirishdan mahrum bo'lgandan ko'ra shu ma'qul.

---

## Pul mantiqi

Eng nozik qism. Uch tushuncha:

| | |
|---|---|
| `invoices.amount` | Hisobning to'liq summasi |
| `invoices.paid_amount` | Tasdiqlangan to'lovlar yig'indisi |
| `payments.amount` | Aynan **shu** to'lovda tushgan pul |

**Qoldiq** = `amount - paid_amount`

**Invariant:** `paid_amount` har doim `status='paid'` bo'lgan to'lovlar
yig'indisiga teng. Buni testlar qo'riqlaydi.

### Holatlar

```
pending ──────► partially_paid ──────► paid
   │                   │                 ▲
   │                   └─────────────────┘
   │
   ├──► pending_confirmation ──► paid / partially_paid   (tarbiyachi kiritgan)
   │                        └──► pending                  (admin rad etdi)
   │
   └──► cancelled   (faqat paid_amount = 0 bo'lsa)
```

Holat hech qachon qo'lda yozilmaydi — `status_for_balance()` funksiyasi
qoldiqqa qarab aniqlaydi. Pul qo'shish va ayirish faqat ikki joyda:
`apply_payment_to_invoice()` va `revert_payment_from_invoice()`.

### Invoys turlari

| `source` | Qanday yaratiladi | Cheklov |
|---|---|---|
| `bulk` | Oylik generatsiya | Bir bolaga bir davrga **bitta** — qisman unique indeks |
| `manual` | Admin qo'lda | Cheklov yo'q (ovqat, ekskursiya, to'garak) |

Indeks bekor qilinganlarni hisobga olmaydi, shuning uchun xato invoysni bekor
qilib, o'sha davrga qaytadan chiqarish mumkin.

### Payme oqimi

```
Ota-ona "To'lash" bosadi
   → checkout URL: m=<kassa>;ac.invoice_id=<id>;a=<tiyin>
   → Payme to'lov oynasi
   → Payme bizga JSON-RPC yuboradi:

CheckPerformTransaction  → to'lash mumkinmi + fiskal chek
CreateTransaction        → tranzaksiya yaratiladi (payment, state=1)
PerformTransaction       → pul o'tdi (state=2) → paid_amount += amount
CancelTransaction        → qaytarildi (state=-1/-2) → paid_amount -= amount
CheckTransaction         → holat so'rovi
GetStatement             → davr bo'yicha tranzaksiyalar
```

Muhim jihatlar:

- **Summa** `0 < summa ≤ qoldiq` — aniq mos kelishi shart emas (bo'lib to'lash)
- **Idempotentlik** — `payments.idempotency_key` = Payme tranzaksiya ID si;
  takroriy so'rov yangi to'lov yaratmaydi
- **Poyga himoyasi** — invoys `FOR UPDATE` bilan qulflanadi
- **Bitta kutilayotgan tranzaksiya** — invoysga ikkinchisi yaratilmaydi
- **`pending_confirmation` holatida onlayn to'lov to'siladi** — tarbiyachi
  kiritgan naqd tasdiqlanishini kutayotganda, bir qarz ikki marta to'lanmasligi uchun
- **Fiskal chek** to'lanayotgan summa uchun tuziladi, invoysning to'liq qiymati
  uchun emas
- **Sinov kaliti** `ENVIRONMENT=production` da qabul qilinmaydi

---

## Telegram

### Bot (alohida konteyner)

Polling rejimida ishlaydi. Ota-ona uchun: `/tolov`, `/davomat`, `/men` va shu
nomdagi tugmalar.

**Bo'lib to'lash oqimi** — inline tugma summa qabul qila olmaydi, shuning uchun:

```
"✂️ Bo'lib to'lash" bosiladi
   → callback: partial:<invoice_id>
   → bot chatda summani so'raydi
   → Redis: bot:partial_wait:<chat_id> = invoice_id  (15 daqiqa)
   → ota-ona raqam yozadi ("1 000 000", "1,000,000", "500000 so'm" — hammasi tushuniladi)
   → qoldiq qayta tekshiriladi (oradan vaqt o'tgan bo'lishi mumkin)
   → o'sha summa uchun Payme tugmasi
```

Har qadamda invoys egaligi qayta tekshiriladi — `callback_data` mijoz tomonidan
o'zgartirilishi mumkin.

### Xabar yuborish

Telegram sekundiga ~30 xabarga ruxsat beradi. Kod **25/sek** cheklagichdan
foydalanadi va bitta `Bot` sessiyasini qayta ishlatadi.

Ko'p xabar yuboriladigan joylar **fon vazifasi** sifatida ishlaydi:

| Nima | Nega fonda |
|---|---|
| Oylik generatsiya (~250 xabar) | So'rov bir necha daqiqa kutmasligi uchun |
| Umumiy e'lon (~250 xabar) | Admin timeout ko'rib, qayta bosmasligi uchun |

Kunlik eslatma har kuni 10:00 (Toshkent) da yuboriladi. Oxirgi ishga tushish
sanasi Redis'da — bot restart bo'lsa kun o'tkazib yuborilmaydi va takrorlanmaydi.

---

## Baza

12 ta jadval (`alembic_version` dan tashqari):

```
tenants ──┬── users ──┬── parent_child ── children ──┬── attendance
          │           │                              ├── health_checks
          │           └── audit_logs                 └── invoices ──┬── payments
          │                                                         │
          ├── groups ──────────────────────────────────────────────┘
          └── messages                                    invoice_reminders
```

### Muhim indekslar

| Indeks | Nima uchun |
|---|---|
| `uq_invoice_bulk_tenant_child_period` | Oylik generatsiya dublikatini to'sadi (qisman: `source='bulk' AND status<>'cancelled'`) |
| `uq_child_tenant_pinfl` | Bir xil PINFIL bilan ikkinchi bola (qisman: `pinfl IS NOT NULL`) |
| `uq_attendance_child_date` | Bir kunga ikkita davomat yozuvi |
| `uq_health_check_child_date` | Bir kunga ikkita ko'rik yozuvi — ustunlar shu cheklov ustida yangilanadi |

`health_checks.temperature` — `NUMERIC(4,1)`, `float` emas: `float` da `37.0`
ba'zan `36.99999` bo'lib saqlanadi va chegara tekshiruvi tasodifiy natija
berardi. `temperature_status` o'sha sondan **yozish paytida** hisoblanib,
alohida ustunga tushadi — chegara keyin o'zgarsa, eski yozuvlar o'sha kungi
qarorni saqlab qoladi.
| `uq_invoice_reminder_invoice_chat` | Eslatma kuzatuvi |
| `payments.idempotency_key` (unique) | Payme takroriy so'rovi |

### Migratsiyalar

Alembic. Konteyner ishga tushganda avtomatik qo'llanadi (`entrypoint.sh` →
`app.run_migrations`). Advisory lock bilan — `backend` va `bot` bir vaqtda
ko'tarilsa ham xavfsiz.

Testlar ham sxemani `alembic upgrade head` orqali quradi, `create_all` bilan
emas — ya'ni buzuq migratsiya CI'da ushlanadi.

---

## Frontend

Next.js App Router. Ikkita guruh:

```
app/(app)/          kirish talab qiladi — AuthProvider ichida
app/sign-in/        ochiq
app/telegram-app/   bot WebApp'idan kirish
```

`AuthProvider` `/auth/me` ni chaqiradi; token eskirgan bo'lsa `/auth/refresh`
bilan bir marta qayta uriniladi, u ham ishlamasa `/sign-in` ga yuboriladi.

Barcha so'rovlar `lib/api.ts` orqali — u xatolarni o'zbekcha xabarga o'giradi
va 30 sekundlik timeout qo'yadi.

**Brend nomi** `lib/brand.ts` da, build paytida `NEXT_PUBLIC_BRAND_NAME` dan
keladi. Har mijoz o'z image'ini olgani uchun bu ishlaydi.

---

## Sozlamalar

Hammasi `backend/.env` orqali. Standart qiymatlar `app/core/config.py` da.

| O'zgaruvchi | Standart | Izoh |
|---|---|---|
| `ENVIRONMENT` | `production` | `production` da Payme sinov kaliti rad etiladi. Standarti ataylab xavfsiz tomon. |
| `BRAND_NAME` | `PipooKids` | Ilova, bot, email, ogohlantirishlarda |
| `DATABASE_URL` | — | `pool_pre_ping` va `pool_recycle=1800` bilan |
| `REDIS_URL` | — | OTP, cheklovlar, sessiya bekor qilish |
| `JWT_SECRET_KEY` | — | **Standart qiymatda qolsa ilova ishga tushmaydi.** Har mijozda boshqacha |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | |
| `REFRESH_TOKEN_EXPIRE_HOURS` | `1` | Tegilmagan vaqt: har yangilashda qaytadan boshlanadi |
| `FRONTEND_BASE_URL` | — | Payme qaytish manzili, WebApp URL |
| `CORS_ORIGINS` | localhost | Vergul bilan. `FRONTEND_BASE_URL` avtomatik qo'shiladi |
| `TELEGRAM_BOT_TOKEN` | — | **Har bog'chaga alohida** |
| `PAYME_MERCHANT_ID`, `PAYME_KEY` | — | Bog'chaning o'z kassasi |
| `PAYME_TEST_KEY` | — | Faqat `ENVIRONMENT≠production` da |
| `ADMIN_ALERT_CHAT_ID` | — | Xatolar shu chatga |
| `RESEND_API_KEY`, `EMAIL_FROM_ADDRESS` | — | **Majburiy** — adminlarning kirish kodi va parol tiklash |
| `OTP_EXPIRE_MINUTES` | `5` | |
| `NODAVLAT_USERNAME`, `NODAVLAT_PASSWORD` | — | nodavlat-bogcha.uz hisobi. Ixtiyoriy: bo'sh bo'lsa solishtirish o'chadi |
| `NODAVLAT_MTT_ID` | — | Bog'chaning davlat tizimidagi raqami. Yuqoridagi ikkitasi bilan birga majburiy |
| `NODAVLAT_REGION_ID`, `NODAVLAT_DISTRICT_ID` | — | `reg` va `dist` — saytdagi manzildan ko'chiriladi |

---

## Ishonchlilik

| Xavf | Himoya |
|---|---|
| Postgres qayta ishga tushdi | `pool_pre_ping` — o'lik ulanish jimgina almashadi, backend restart shart emas |
| Postgres o'chdi | `/health` → `503`, monitoring xabar beradi, qaytganda o'zi tiklanadi |
| Redis o'chdi | `/health` → `503`; kirish (parol bilan) ishlashda davom etadi |
| Telegram 429 | Cheklagich + `retry_after` bo'yicha qayta urinish |
| Disk to'lyapti | `push.sh` keshni tozalaydi, `monitor.sh` 80% da ogohlantiradi |
| Bot restart bo'ldi | Eslatma sanasi Redis'da — kun o'tkazilmaydi, takrorlanmaydi |
| Kutilmagan xato | Telegram'ga bog'cha nomi bilan xabar (5 daqiqalik takror himoyasi) |

---

## Xavfsizlik

**Ma'lumot ajratish**

- Har bog'cha alohida serverda va bazada
- Kodda `tenant_id` har bir repository so'roviga qo'shiladi
- 11 ta kirish yo'li bo'yicha tekshirilgan: invoyslar, bolalar, davomat, audit,
  xabarlar, dashboard, bot callback

**Kirish**

- `bcrypt` parol xeshi
- 5 urinish → 15 daqiqa blok
- Nofaol hisob yangi token ololmaydi
- Chiqish va parol tiklashda sessiyalar bekor qilinadi
- Parol bilan kiradiganlar (super-admin va bog'cha admini) uchun qo'shimcha
  email OTP — kod 10 daqiqada 5 martadan ko'p so'ralmaydi

**To'lov**

- Payme `Basic` auth `hmac.compare_digest` bilan tekshiriladi
- Sinov kaliti production'da rad etiladi
- Idempotentlik kaliti takroriy hisoblanishni to'sadi
- `FOR UPDATE` qulf poyga holatini to'sadi

**Ma'lumot himoyasi**

- Zaxiralar Telegram'ga **AES256 bilan shifrlangan** holda ketadi (ichida
  bolalar PINFIL'i, guvohnoma raqamlari, ota-onalar pasporti bor)
- Parol yo'q bo'lsa zaxira **umuman yuborilmaydi**
- Telegram xabarlariga qo'yiladigan ismlar HTML'dan qochiriladi

**Ma'lum cheklovlar**

- Access token 30 daqiqa amal qiladi — nofaol qilish shu vaqtgacha to'liq
  kuchga kirmaydi
- HSTS'da `includeSubDomains` standart holda yo'q. Sertifikat `www` ni ham
  qamraydi, lekin `www` DNS yozuvi hali tarqalmagan bo'lsa certbot faqat asosiy
  domen bilan qaytadi — o'sha holatda `includeSubDomains` `www` ni butunlay
  ochilmaydigan qilib qo'yardi. `certbot certificates` ni tekshirib, keyin
  qo'lda kuchaytiriladi (`pipookids.com` da shunday qilingan)
- `tenants.status = "suspended"` saqlanadi va ko'rsatiladi, lekin kodda
  tekshirilmaydi — mijozni haqiqatda uzish yo'li `docker compose stop`

---

## Testlar

**242 ta.** Ishga tushirish:

```bash
docker compose exec -T backend python -m pytest tests/ -q
```

| Fayl | Nimani qamrab oladi |
|---|---|
| `test_payme.py` | Payme'ning oltita metodi, idempotentlik, xato kodlari |
| `test_partial_payments.py` | Bo'lib to'lash, qaytarish, `paid_amount` invarianti |
| `test_invoice_generation.py` | Dublikat himoyasi, nofaol bolalar, qo'lda invoyslar |
| `test_invoice_detail.py` | Detal javobi — maydon ro'yxatini sxemadan o'qiydi |
| `test_reports_money.py` | Dashboard `Payment.amount` bo'yicha hisoblashi |
| `test_auth_active.py`, `test_logout.py` | Nofaol hisob, sessiya bekor qilish |
| `test_bot_partial_flow.py` | Summani o'qish, invoys egaligi, kutish holatining tozalanishi |
| `test_bootstrap_tenant_admin.py` | O'rnatish yaratadigan hisob — rol, bog'cha, takroriy ishga tushirish |
| `test_rate_limit.py`, `test_password_reset.py` | Kirish himoyasi |
| `test_health.py` | Ertalabki ko'rik — hamshira faqat bugunni belgilashi, ustunlarning bir-birini o'chirmasligi |
| `test_dashboard_scoping.py` | Dashboard ko'rsatkichlari kimga qanchasini ko'rsatishi — tarbiyachi o'z guruhi bilan cheklanishi |
| `test_children.py`, `test_users.py`, `test_attendance.py`, `test_messages.py`, `test_tenants.py`, `test_invoices.py`, `test_invoice_reminders.py` | Modul mantiqi |

CI har `push` da GitHub Actions'da ishlaydi.

---

## API

56 ta endpoint. To'liq ro'yxat va shakllar ishlab turgan tizimda:

```
https://<domen>/api/docs
```

Asosiylari:

```
POST /auth/login                      email + parol
POST /auth/otp/request  /verify       telefon + Telegram OTP
POST /auth/refresh  /logout           sessiya
GET  /auth/me

GET  /children  POST /children        PATCH DELETE /children/{id}
POST /children/{id}/parents           ota-ona bog'lash
GET  POST /groups

POST /users/teachers  /users/nurses  /users/parents
GET  /users  /users/{id}              PATCH DELETE

GET  POST /invoices
POST /invoices/generate               oylik generatsiya
GET  /invoices/{id}/checkout          Payme havolasi (amount bilan — bo'lib to'lash)
POST /invoices/{id}/record-payment    naqd/bank
POST /invoices/{id}/confirm-payment   /reject-payment
POST /invoices/{id}/cancel
PATCH /invoices/{id}/amount

GET  POST /attendance
GET  /attendance/summary

GET  POST /health-checks              ertalabki ko'rik
POST /health-checks/bulk              butun ro'yxatni bir yo'la

GET  POST /messages
GET  /reports/summary                 davomat + tushum (tarbiyachi: o'z guruhi)
GET  /reports/health-summary          ertalabki ko'rik ko'rsatkichlari
GET  /reports/today  /reports/attendance  /reports/platform
GET  /audit-logs

POST /payme/webhook                   Payme JSON-RPC
GET  /health                          monitoring
```
