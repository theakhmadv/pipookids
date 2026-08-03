# Yangi bog'cha ochish

Har bog'cha alohida serverda ishlaydi. Bu degani: bir bog'chadagi muammo
boshqasiga tegmaydi, pul to'g'ridan-to'g'ri o'sha bog'chaga tushadi, va to'lamagan
mijozni serverini to'xtatib uzasiz.

**Umumiy vaqt:** ~40 daqiqa, shundan ~10 daqiqasi kutish (DNS, SSL, build).

---

## Umumiy ko'rinish

```
1-5 QADAM — tashqi xizmatlar (qo'lda, ~25 daqiqa)
   Hetzner → Namecheap → Payme → BotFather → Resend
                    ↓
6-QADAM — ./deploy/new-customer.sh (avtomatik, ~10 daqiqa)
                    ↓
7-QADAM — Payme webhook + mijozga topshirish
```

---

## 1-qadam. Server (Hetzner)

[console.hetzner.cloud](https://console.hetzner.cloud) → **New Server**

| Sozlama | Qiymat |
|---|---|
| Location | **Nuremberg** yoki **Falkenstein** (Germaniya — O'zbekistonga eng tez) |
| Image | **Ubuntu 22.04** |
| Type | **CPX22** (2 vCPU, 4 GB RAM, 80 GB) |
| Networking | **IPv4 and IPv6** — ikkalasi ham yoqilgan bo'lsin |
| SSH keys | `pipookids_hetzner` kalitingizni tanlang |
| Name | bog'cha nomi (masalan `quyoshcha`) |

> **IPv4 majburiy.** Faqat IPv6 bilan Let's Encrypt sertifikat bera olmaydi va
> ko'p O'zbek internet provayderlari saytga kira olmaydi.

Server yaratilgach **IP manzilini yozib oling** — 6-qadamda kerak.

SSH kalitingiz ro'yxatda yo'q bo'lsa, avval qo'shing:

```bash
cat ~/.ssh/pipookids_hetzner.pub
```

Chiqqan matnni Hetzner → **Security → SSH Keys → Add SSH Key** ga joylang.

**Narxi:** ~€8/oy.

---

## 2-qadam. Domen (Namecheap)

[namecheap.com](https://www.namecheap.com) → domenni qidiring va sotib oling.

Bog'cha brendiga mos nom tanlang: `quyoshcha.uz`, `quyoshchabog.uz` kabi.

Sotib olgach: **Domain List → Manage → Advanced DNS** → mavjud yozuvlarni
o'chirib, ikkitasini qo'shing:

| Type | Host | Value | TTL |
|---|---|---|---|
| A Record | `@` | serverning IPv4 manzili | Automatic |
| A Record | `www` | serverning IPv4 manzili | Automatic |

DNS tarqalishini kuting (5–30 daqiqa). Tekshirish:

```bash
dig +short quyoshcha.uz
```

Serverning IP manzili chiqishi kerak. Chiqmasa — hali kuting, SSL olinmaydi.

**Narxi:** `.uz` uchun yiliga ~$10–15.

---

## 3-qadam. Payme kassasi

> **Muhim:** kassa **bog'chaning o'z nomiga** ochiladi. Pul to'g'ridan-to'g'ri
> ularga tushadi. Sizning nomingizga ochsangiz, boshqa tashkilotning pulini
> yig'gan bo'lasiz — bu O'zbekistonda litsenziya talab qiladigan faoliyat.

[merchant.payme.uz](https://merchant.payme.uz) → bog'cha rahbari bilan birga:

1. Tashkilot sifatida ro'yxatdan o'ting (INN, litsenziya, bank rekvizitlari)
2. **Kassa yaratish** → nomi: bog'cha nomi
3. Kassa turi: **Merchant API** (JSON-RPC)
4. Yaratilgach ikki narsani oling:
   - **Kassa ID** (merchant id) — 24 belgili, masalan `6a5cc6a4549ad0e11291b6ad`
   - **Kalit** (key) — to'lovlarni tasdiqlash uchun

**Webhook manzilini hozir kiritmang** — domen hali ishlamaydi. 7-qadamda
qaytamiz.

---

## 4-qadam. Telegram bot

> **Har bog'chaga alohida bot kerak.** Bitta tokenni ikki serverda ishlatib
> bo'lmaydi — Telegram faqat bitta ulanishga ruxsat beradi, ikkinchisi
> `409 Conflict` xatosi bilan to'xtaydi va o'sha bog'chaning ota-onalari
> xabar olmaydi.

[@BotFather](https://t.me/BotFather) da:

```
/newbot
→ nom       : Quyoshcha bog'cha
→ username  : quyoshcha_bogcha_bot   (oxiri "bot" bo'lishi shart)
```

Bot tokenini oling — `123456789:AAH...` ko'rinishida.

Foydali qo'shimchalar (ixtiyoriy, botni chiroyliroq qiladi):

```
/setdescription  → Bog'cha to'lovlari va davomat
/setabouttext    → Quyoshcha bog'chasi rasmiy boti
/setuserpic      → bog'cha logotipi
```

---

## 5-qadam. Resend (email)

Email faqat **super-admin kirishi** va **parol tiklash** uchun ishlatiladi.
Ota-onalarga hamma narsa Telegram orqali boradi.

[resend.com](https://resend.com) → **Domains → Add Domain** → `quyoshcha.uz`

Resend beradigan DNS yozuvlarini (`MX`, `TXT`, `DKIM`) Namecheap'ning
**Advanced DNS** iga qo'shing va Resend'da **Verify** ni bosing.

**API Keys → Create API Key** → kalitni oling (`re_...`).

> Tezroq boshlash kerak bo'lsa, domenni tasdiqlashni keyinga qoldirib, o'zingizning
> mavjud Resend kalitingizni ishlatishingiz mumkin. U holda emaillar sizning
> domeningizdan ketadi — ishlaydi, lekin mijozning brendi ko'rinmaydi.

---

## 6-qadam. Avtomatik o'rnatish

Loyiha papkasidan:

```bash
./deploy/new-customer.sh
```

Skript ketma-ket so'raydi:

| So'rov | Misol | Izoh |
|---|---|---|
| Qisqa nom | `quyoshcha` | Faqat fayl nomlari uchun, lotin harflari |
| Brend nomi | `Quyoshcha` | **Ilovada, botda, emaillarda ko'rinadi** |
| Domen | `quyoshcha.uz` | `https://` siz |
| Server IP | `167.233.208.193` | 1-qadamdan |
| Admin emaili | `admin@quyoshcha.uz` | Bog'cha rahbari yoki hisobchisi |
| INN | `301234567` | **Ixtiyoriy** — 3-qadamda Payme uchun olingan |
| Litsenziya raqami | `LIC-1234` | **Ixtiyoriy** |
| Manzil | `Toshkent, Yunusobod 12` | **Ixtiyoriy** |
| Kassa ID | `6a5cc6a4...` | 3-qadamdan |
| Kassa kaliti | `...` | 3-qadamdan |
| Bot tokeni | `123456789:AAH...` | 4-qadamdan |
| Bot username | `quyoshcha_bogcha_bot` | `@` siz |
| Resend kaliti | `re_...` | 5-qadamdan |
| Telegram chat ID | `123456789` | **Sizniki** — xatolar shu yerga keladi |

> Chat ID ni bilmasangiz: [@userinfobot](https://t.me/userinfobot) ga `/start`
> yozing, u sizga ID ingizni aytadi.

> INN, litsenziya va manzilni Enter bosib o'tkazsangiz ham bo'ladi — ular faqat
> bog'cha kartochkasida ko'rinadi va keyinroq ilovadan to'ldiriladi.

### Skript nima qiladi

**O'zi yaratadigan sirlar** (qo'lda o'ylab topish shart emas va xavfli):

| Sir | Nima uchun |
|---|---|
| `JWT_SECRET_KEY` | Kirish tokenlarini imzolash |
| `POSTGRES_PASSWORD` | Baza paroli |
| `BACKUP_PASSPHRASE` | Zaxiralarni shifrlash |
| Admin paroli | Birinchi kirish |

> ⚠️ `JWT_SECRET_KEY` va `POSTGRES_PASSWORD` **har bog'chada boshqacha** bo'lishi
> shart. Bir xil bo'lsa, A bog'chada berilgan kirish tokeni B bog'chada ham
> ishlaydi. Skript buni o'zi kafolatlaydi.

**Serverda bajaradigan ishlar:**

1. Docker, nginx, certbot, gnupg, ufw o'rnatadi
2. Xavfsizlik devorini yoqadi (faqat 22, 80, 443) va SSH'da parol bilan
   kirishni o'chiradi — kalit allaqachon ishlayotgani uchun bu sizni
   tashqarida qoldirmaydi
3. `.env` fayllarini joylaydi
4. nginx sozlamasini yozadi va yoqadi — IP bo'yicha so'rov cheklovi va
   xavfsizlik sarlavhalari bilan
5. Let's Encrypt sertifikatini oladi
6. Kodni yuboradi va konteynerlarni ko'taradi (migratsiyalar o'zi qo'llanadi)
7. **Bog'cha yozuvini va uning admin hisobini** (`tenant_admin`) yaratadi
8. Zaxira (03:00) va monitoring (5 daqiqada) cron'ini sozlaydi

> Skriptni qayta ishga tushirsangiz (masalan SSL xatosidan keyin) 7-qadam
> dublikat yasamaydi: mavjud bog'cha va admin topilib, qaytadan ishlatiladi.
> Admin paroli ham o'zgarmaydi — mijoz uni allaqachon almashtirgan bo'lishi mumkin.

**Yaratadigan fayllar:**

```
deploy/customers/quyoshcha/
  backend.env       serverga joylandi
  root.env          serverga joylandi
  nginx.conf        serverga joylandi
  TOPSHIRISH.md     ← mijozga beriladigan ma'lumotlar
deploy/targets/quyoshcha.conf     keyingi deploylar uchun
```

Bu papka `.gitignore` da — sirlar repoga tushmaydi.

### SSL olinmasa

Skript oxirida shunday ogohlantirish chiqishi mumkin:

```
⚠️ SSL o'rnatilmadi — DNS hali yo'naltirilmagan bo'lishi mumkin
```

DNS tarqalishini kuting va qo'lda oling:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "certbot --nginx -d quyoshcha.uz --redirect"
```

---

## 7-qadam. Payme webhook

Payme kabinetiga qayting → kassa sozlamalari → **Webhook URL**:

```
https://quyoshcha.uz/api/payme/webhook
```

Saqlang. Payme darhol tekshiruv so'rovi yuboradi — u muvaffaqiyatli bo'lishi kerak.

Tekshirish (sizning serveringizdan):

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs backend --tail 20 | grep -i payme"
```

---

## Yakuniy tekshiruv

```bash
# 1. Sayt va servislar
curl -s https://quyoshcha.uz/api/health
# kutilgan: {"status":"ok","database":"ok","cache":"ok"}

# 2. Konteynerlar
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml ps"
# kutilgan: 5 ta konteyner — backend, bot, frontend, postgres, redis

# 3. Cron
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "crontab -l"
# kutilgan: backup.sh va monitor.sh
```

**Brauzerda:** `https://quyoshcha.uz` → kirish sahifasida **bog'cha nomi**
ko'rinishi kerak, "PipooKids" emas.

**Admin hisobi:** o'sha sahifadan admin emaili va paroli bilan kiring.
Pochtaga kod kelishi, kod kiritilgach chap tomonda **Bolalar, Guruhlar,
Xodimlar, Ota-onalar, To'lovlar, Davomat, Xabarlar, Tarix** bo'limlari
ko'rinishi kerak. Faqat "Bosh sahifa" va "Bog'chalar" ko'rinsa — hisob noto'g'ri
rol bilan yaratilgan, mijozga topshirmang.

**Telegram'da:** botga `/start` bosing, telefon raqam yuboring. "Bu raqam
bog'cha tizimida topilmadi" javobi to'g'ri — hali hech kim kiritilmagan.

---

## Mijozga topshirish

`deploy/customers/quyoshcha/TOPSHIRISH.md` faylida hamma narsa yozilgan.
Undan mijozga **faqat yuqori qismini** bering:

- Sayt manzili
- Bot username
- Admin emaili va paroli
- Ota-onalar botga qanday ulanishi

**Pastki qismidagi zaxira parolini bermang** — u sizda qoladi, parol
menejeringizga saqlang.

Birga o'tirib qiladigan ishlar:

1. Admin kirsin, parolni o'zgartirsin
2. Guruhlarni yarating
3. Bir nechta bolani birga kiriting — usulini ko'rsating
4. Bitta tarbiyachi qo'shing, u botga ulansin
5. Bitta ota-ona qo'shing, u botga ulansin
6. Sinov invoysi chiqaring — ota-ona xabar olganini tekshiring

Mijozga [foydalanuvchi qo'llanmasini](04-foydalanuvchi-qollanmasi.md) bering.

---

## Hisoblar haqida

Serverda to'rt xil rol bor, lekin o'rnatish faqat bittasini yaratadi:

| Rol | Kim | Qanday paydo bo'ladi |
|---|---|---|
| `tenant_admin` | Bog'cha admini | **O'rnatish skripti yaratadi** — mijozga shu topshiriladi |
| `teacher` | Tarbiyachi | Admin ilovadan qo'shadi |
| `parent` | Ota-ona | Admin ilovadan qo'shadi |
| `super_admin` | Siz | Yaratilmaydi — kerak bo'lganda qo'lda |

`super_admin` faqat bitta narsa uchun kerak: bog'chaning nomi, INN, litsenziya
yoki manzilini ilova ichidan tahrirlash. Kundalik ishning hech biriga kira
olmaydi. Shuning uchun u har bir serverda ochiq turmaydi — kerak bo'lganda
yaratasiz, ishingiz tugagach o'chirasiz:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml exec -T backend \
   python -m app.create_superadmin --email siz@example.uz --password 'Kuchli-Parol' \
   --first-name Ism --last-name Familiya"
```

> Bu hisobga ham pochtaga kod keladi — ya'ni ko'rsatgan emailingiz ishlashi kerak.

---

## Keyingi yangilanishlar

```bash
./deploy/push.sh quyoshcha
```

Skript kodni yuboradi, qayta quradi, Docker keshini tozalaydi va health-check
kutadi. Serverdagi `.env` va zaxiralarga tegmaydi.

Nima o'zgarishini oldindan ko'rish:

```bash
./deploy/push.sh quyoshcha --dry-run
```

---

## Mijozni uzish (to'lamasa)

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml stop"
```

Ma'lumot joyida qoladi. To'laganda:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml start"
```

Butunlay to'xtatsangiz — avval zaxira oling va mijozga bering, keyin Hetzner'dan
serverni o'chiring.

---

## Xarajat (bir mijoz uchun, oyiga)

| | |
|---|---|
| Hetzner CPX22 | ~€8 |
| Domen | ~€1 (yillikni oyga bo'lganda) |
| Telegram, Resend (kichik hajm) | 0 |
| **Jami** | **~€9** |
