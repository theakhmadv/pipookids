# PipooKids — Tizim Arxitekturasi

**Hujjat versiyasi:** 1.3
**Sana:** 2026-07-18
**Holat:** Tasdiqlangan — implementatsiyaga tayyor (Approved for Implementation)

---

## 1. Qisqacha mazmun (Executive Summary)

Ushbu hujjat **PipooKids** — ko'p bog'cha (multi-tenant) uchun mo'ljallangan SaaS platformaning texnik arxitekturasini belgilaydi. Platforma bog'cha ma'muriyati/tarbiyachilar va ota-onalar o'rtasidagi operatsion jarayonlarni (bolalar/guruh boshqaruvi, davomat, to'lovlar, aloqa) raqamlashtiradi. Tizim bir nechta mustaqil bog'cha tashkilotlariga (tenant) xizmat ko'rsatishga mo'ljallangan bo'lib, har bir tenant o'z ma'lumotlari ustidan to'liq izolyatsiyaga ega bo'ladi.

**Asosiy arxitektura tamoyillari:**
- Modulli monolit (modular monolith) — MVP bosqichida mikroservislarga bo'lmasdan, lekin ichki chegaralari aniq modullar bilan boshlanadi.
- Shared-schema multi-tenancy — tez ishga tushirish va past operatsion xarajat uchun.
- API-first backend — frontend va Telegram bot bir xil REST API orqali ishlaydi.

## 2. Tizim kontekst diagrammasi (matn ko'rinishida)

```
[Bog'cha admin]  [Tarbiyachi]  [Ota-ona]
        \             |            /
         \            |           /
        [Web ilova: Next.js (Admin panel + Ota-ona portali)]
                       |
                  [REST API: FastAPI]
                       |
     -----------------------------------------
     |            |            |             |
[PostgreSQL]   [Redis]   [Cloudflare R2]  [Tashqi xizmatlar]
                                            - Payme
                                            - Telegram Bot API
```

Tizimga uchta tashqi aktyor kiradi (bog'cha admin, tarbiyachi, ota-ona) va ikkita tashqi integratsiya bilan aloqada bo'ladi (Payme to'lov shlyuzi, Telegram, fayl ombori).

## 3. Nofunksional talablar (NFR)

| Mezon | Maqsad |
|---|---|
| Mavjudlik (availability) | ≥ 99.5% (MVP bosqichida) |
| Javob vaqti (API) | p95 < 300ms oddiy so'rovlar uchun |
| Bir vaqtda tenantlar soni | 50+ bog'cha (MVP), arxitektura 500+ gacha masshtablanishi kerak |
| Ma'lumotlar izolyatsiyasi | Har bir so'rovda tenant darajasida 100% tekshiruv |
| Backup RPO/RTO | RPO ≤ 24 soat, RTO ≤ 4 soat |
| Til qo'llab-quvvatlash | O'zbek, rus va ingliz tili (i18n) |

## 4. Texnologik stack

| Qatlam | Texnologiya | Izoh |
|---|---|---|
| Frontend | Next.js (React, TypeScript) + Tailwind | Admin panel va ota-ona portali bitta kod bazasida, rol asosida marshrutlash |
| Backend | Python + FastAPI | Async REST API |
| ORM/migratsiya | SQLAlchemy + Alembic | |
| Validatsiya | Pydantic | |
| Asosiy baza | PostgreSQL | `tenant_id` orqali izolyatsiya |
| Kesh / navbat | Redis | Sessiya, kesh, Celery/Arq navbat backend'i |
| Fon vazifalar | Celery yoki Arq | Eslatmalar, oylik invoyslar |
| Fayl saqlash | Cloudflare R2 | S3-mos API, egress bepul (fayl yuklash moduli kerak bo'lganda ulanadi) |
| Autentifikatsiya | JWT + refresh token, RBAC | fastapi-users yoki maxsus implementatsiya |
| To'lovlar | Payme | Webhook asosida, idempotency bilan |
| Bildirishnoma | Telegram Bot API (aiogram) | Ota-ona chat_id orqali bog'lanadi |
| Monitoring | Sentry | Xatoliklarni kuzatish |
| CI/CD | GitHub Actions | Test → build → deploy |
| Hosting (MVP) | Railway (backend/DB/Redis/worker), Vercel (frontend) | Keyinchalik AWS/GCP'ga o'tish imkoniyati |

## 5. Foydalanuvchi rollari va ruxsatlar matritsasi

| Modul | Super-admin | Bog'cha admin | Tarbiyachi | Ota-ona |
|---|---|---|---|---|
| Tenant sozlamalari | To'liq | O'z tenanti | — | — |
| Xodimlar boshqaruvi | To'liq | O'z tenanti | — | — |
| Bolalar/guruhlar | To'liq | To'liq | Ko'rish + davomat | O'z farzandi (ko'rish) |
| Davomat | Ko'rish | To'liq | Belgilash | Ko'rish |
| To'lovlar/invoyslar | Ko'rish | To'liq | — | O'z to'lovi (ko'rish/to'lash) |
| Xabarlar/e'lonlar | To'liq | To'liq | Guruh doirasida | Qabul qilish |
| Hisobotlar | Barcha tenantlar | O'z tenanti | — | — |

## 6. Asosiy modullar

1. **Tenant boshqaruvi** — bog'chalarni ro'yxatga olish, sozlamalar, obuna rejasi.
2. **Foydalanuvchi va rol boshqaruvi** — auth, ruxsatlar, taklif havolalari.
3. **Bolalar va guruhlar** — bola profili, guruhga biriktirish, ota-ona bilan bog'lash.
4. **Davomat** — kunlik belgilash, tarix, statistika.
5. **To'lovlar va invoyslar** — oylik to'lov generatsiyasi, to'lov holati, kvitansiya, Payme orqali onlayn to'lov.
6. **Xabarlar va e'lonlar** — guruh/individual xabarlar, umumiy e'lonlar, Telegram bot orqali yetkazish.
7. **Hisobotlar** — admin uchun moliyaviy va davomat hisobotlari (dashboard).

Har bir modul FastAPI'da alohida router + service + repository qatlamlari bilan ajratiladi, bu kelajakda mikroservisga ajratishni osonlashtiradi.

## 7. Ma'lumotlar modeli

| Jadval | Asosiy maydonlar | Izoh |
|---|---|---|
| `tenants` | id, name, plan, status, created_at | Bog'cha tashkiloti |
| `users` | id, tenant_id, role, email, phone, password_hash | Barcha rollar |
| `children` | id, tenant_id, group_id, full_name, birth_date | Bola profili |
| `groups` | id, tenant_id, name, age_range | Guruh |
| `parent_child` | parent_id, child_id | Ko'p-ko'pga bog'lanish |
| `parent_telegram` | user_id, chat_id, linked_at | Telegram bot bog'lanishi |
| `attendance` | id, child_id, date, status, marked_by | Kunlik davomat |
| `invoices` | id, tenant_id, child_id, period, amount, status | Oylik to'lov |
| `payments` | id, invoice_id, gateway, external_id, status, idempotency_key | Payme tranzaksiyasi |
| `messages` / `announcements` | id, tenant_id, sender_id, scope, content, sent_at | Xabar/e'lon |

Barcha tenant-scoped jadvallarda `tenant_id` majburiy ustun va indekslangan bo'ladi.

## 8. Xavfsizlik arxitekturasi

- **Tenant izolyatsiyasi**: Har bir so'rovda `tenant_id` middleware/dependency orqali JWT'dan olinadi va barcha DB so'rovlariga majburiy filtr sifatida qo'shiladi.
- **RBAC**: Endpoint darajasida dependency-injection asosida ruxsat tekshiruvi (yuqoridagi 5-bo'lim matritsasi asosida).
- **Ma'lumotlar himoyasi**: Bolalar va ota-onalarning shaxsiy ma'lumotlari — kirish faqat tegishli rollarga, transportda TLS, dam holatida (at rest) shifrlash.
- **Sirlar boshqaruvi**: API kalitlar/tokenlar secrets manager (Railway/Doppler) orqali, `.env` fayllar repo'ga kirmaydi.
- **To'lov xavfsizligi**: Payme webhooklari imzo tekshiruvidan o'tadi, idempotency_key orqali takroriy hisoblash oldini olinadi.
- **Audit log**: Muhim amallar (to'lov, davomat o'zgartirish, foydalanuvchi yaratish) log qilinadi.

## 9. Deployment va muhitlar

| Muhit | Maqsad | Hosting |
|---|---|---|
| Development | Lokal ishlab chiqish | Docker Compose |
| Staging | Test/QA, mijozga demo | Railway (alohida environment) |
| Production | Jonli tizim | Railway + Vercel |

CI/CD (GitHub Actions): PR → lint + testlar → staging'ga avtomatik deploy → production'ga qo'lda tasdiqlash bilan deploy.

## 10. Kuzatuv va zaxiralash (Observability & Backup)

- **Xatoliklarni kuzatish**: Sentry — backend va frontend uchun.
- **API hujjatlari**: FastAPI avtomatik Swagger/OpenAPI generatsiyasi.
- **Loglar**: Strukturaviy JSON loglar, Railway/hosting log agregatori orqali.
- **Backup**: PostgreSQL uchun avtomatik kunlik backup, 30 kunlik saqlash muddati.
- **Monitoring**: Uptime monitoring (masalan UptimeRobot) — API va frontend uchun.

## 11. Yo'l xaritasi (Roadmap)

| Bosqich | Qamrov | Taxminiy davomiylik |
|---|---|---|
| 1. Poydevor | Auth, tenant, foydalanuvchi rollari, sign-in oqimi | 2 hafta |
| 2. Asosiy funksionallik | Bolalar/guruhlar, davomat | 2 hafta |
| 3. Aloqa | Xabarlar/e'lonlar, Telegram bot integratsiyasi | 1.5 hafta |
| 4. Moliya | To'lovlar, invoyslar, Payme integratsiyasi | 2.5 hafta |
| 5. Sayqal | Hisobotlar, monitoring, backup, xavfsizlik auditi | 1 hafta |

## 12. Risklar va yumshatish choralari

| Risk | Ta'sir | Yumshatish |
|---|---|---|
| Tenant ma'lumotlari aralashib ketishi | Yuqori | Har bir so'rovda majburiy tenant filtri + avtomatlashtirilgan testlar |
| Payme webhook xatosi | O'rta | Idempotency, qayta urinish (retry) mexanizmi, monitoring |
| Telegram bot yetkazib bermasligi | Past | Xabar holatini kuzatish, muqobil kanal sifatida in-app bildirishnoma |
| Bitta hosting provayderga bog'liqlik | O'rta | Docker asosida — kerak bo'lsa boshqa providerga ko'chirish oson |
| Bitta to'lov provayderga (Payme) bog'liqlik | O'rta | Arxitektura boshqa gateway qo'shishga moslashuvchan qilib qurilgan (payment interface abstraktsiyasi) |

## 13. Ishga tushirishdan oldingi tekshiruv ro'yxati

- [x] Yuridik shaxs (MChJ/YaTT) ro'yxatdan o'tish — Payme Biznes uchun zarur
- [x] Payme Biznes hisobini ochish
- [x] GitHub repo yaratish
- [x] Railway akkaunt ochish
- [x] Vercel akkaunt ochish
- [x] Cloudflare akkaunt va R2 bucket yaratish (fayl yuklash moduliga yaqinlashganda kerak)
- [x] Sentry akkaunt ochish
- [x] Telegram bot yaratish (@BotFather)
- [x] Domen sotib olish

## 14. Repo strukturasi

Monorepo yondashuvi tanlandi (frontend va backend bitta repo'da) — kichik jamoa uchun soddaroq boshqariladi.

```
pipookids/
├── frontend/          # Next.js (admin panel + ota-ona portali)
├── backend/           # FastAPI (API, modullar, worker)
│   ├── app/
│   │   ├── modules/   # tenants, users, children, attendance, invoices, messages
│   │   ├── core/      # config, auth, tenant middleware
│   │   └── main.py
│   ├── alembic/       # migratsiyalar
│   └── worker/        # Celery/Arq fon vazifalari
├── docker-compose.yml # lokal dev muhiti
└── docs/
    └── pipookids-arxitektura.md
```

## 15. Ko'p bog'chaga sotish (kommersializatsiya)

PipooKids boshidanoq bir nechta mustaqil bog'chaga sotilishi rejalashtirilgan. Bu quyidagilarni talab qiladi:

- **Tenant onboarding oqimi**: Yangi bog'cha egasi o'zi ro'yxatdan o'ta oladigan self-service oqim (yoki boshida qo'lda, sotuv jarayoni orqali qo'shish — MVP uchun kifoya). Ro'yxatdan o'tishda: bog'cha nomi, admin foydalanuvchi, dastlabki sozlamalar avtomatik yaratiladi.
- **Platforma obuna to'lovi**: Bu bog'cha egasining PipooKids'dan foydalanish uchun to'lovi (masalan oylik/yillik tarif) — bolalar uchun invoyslardan (Payme orqali) alohida tushuncha. `tenants.plan` va `tenants.subscription_status` maydonlari orqali kuzatiladi.
- **Tarif rejalari**: Masalan bolalar soniga yoki funksionallikka qarab bir nechta tarif (Basic/Pro) — kelajakda narxlash strategiyasi aniqlanganda qo'shiladi.
- **Demo/sinov muddati**: Yangi bog'chalarni jalb qilish uchun bepul sinov davri (masalan 14-30 kun) qo'shish tavsiya etiladi.
- **Bog'chalar orasida branding**: Har bir tenant o'z logotipi/rangini sozlashi mumkin bo'lishi (oddiy customization) — sotuvni osonlashtiradi.

Bu bo'lim arxitekturaning tenant modeliga ta'sir qilmaydi (u allaqachon multi-tenant sifatida loyihalashtirilgan), lekin roadmap'ga onboarding va billing modulini qo'shish kerak bo'ladi.

## 16. Implementatsiya ko'rsatmalari

Ushbu hujjat loyihani noldan boshlash uchun to'liq spetsifikatsiya hisoblanadi. Kod yozishni boshlashda quyidagi tartibga amal qilinsin:

1. **Repo scaffold** — 14-bo'limdagi papka strukturasi bo'yicha monorepo yaratish, `docker-compose.yml` bilan lokal dev muhitini (PostgreSQL + Redis) sozlash.
2. **Backend poydevori** — FastAPI loyihasi, SQLAlchemy modellari (7-bo'limdagi jadvallar asosida), Alembic migratsiyalari, `tenant_id` middleware (8-bo'lim).
3. **1-bosqich (Poydevor)** — 11-bo'lim roadmap tartibida: auth (JWT + refresh), tenant yaratish, foydalanuvchi rollari (5-bo'lim matritsasi), sign-in sahifasi (frontend). Marketing sayti yo'q — ilova to'g'ridan-to'g'ri sign-in'dan boshlanadi.
4. **Keyingi bosqichlar** — 11-bo'lim tartibida: bolalar/guruhlar → davomat → xabarlar/Telegram bot → to'lovlar/Payme → hisobotlar.
5. **Har bir modul** — 6-bo'limda ko'rsatilganidek router + service + repository qatlamlari bilan ajratilsin.
6. **Xavfsizlik va sifat** — har bir modulda 8-bo'lim (xavfsizlik) va 3-bo'lim (NFR) talablariga rioya qilinsin; testlar yozilsin.
7. **Deployment** — 9-bo'lim bo'yicha muhitlar (dev/staging/production), CI/CD GitHub Actions orqali sozlansin.

Loyiha nomi: **PipooKids**. Backend: Python/FastAPI. Frontend: Next.js. To'lov: Payme. Bildirishnoma: Telegram bot. Ko'p bog'chaga sotish uchun multi-tenant arxitektura (15-bo'lim) hisobga olinsin.
