# Yangi bog'cha ochish

Har bog'cha o'z serverida, o'z domenida, o'z Payme hisobida va o'z Telegram
botida ishlaydi. Bir bog'chadagi muammo boshqasiga tegmaydi, va to'lamagan
mijozni serverini o'chirib qo'yish orqali uzasiz.

Bir marta o'rnatish: **~40 daqiqa.**

---

## 1. Server

Hetzner CPX21 (2 vCPU, 4 GB RAM, 80 GB) yetarli — 150 bolali bog'cha uchun bu
80% bo'sh turadi. Kichikroq bog'chaga (50 gacha) CPX11 ham bo'ladi.

```bash
apt update && apt install -y docker.io docker-compose-plugin nginx certbot python3-certbot-nginx gnupg
```

## 2. Domen

Bog'chaning domenini serverning IP maniziga yo'naltiring (A yozuvi), so'ng:

```bash
certbot --nginx -d bogcha.uz
```

Nginx sozlamasi (`/etc/nginx/sites-available/bogcha.uz`):

```nginx
location / {
    proxy_pass http://127.0.0.1:3000;
    proxy_set_header Host $host;
}
location /api/ {
    proxy_pass http://127.0.0.1:8000/;
    proxy_set_header Host $host;
    proxy_read_timeout 60s;
}
```

## 3. Telegram bot

**Har bog'chaga alohida bot kerak.** Bitta bot tokenini ikki serverda
ishlatib bo'lmaydi — Telegram faqat bitta ulanishga ruxsat beradi, ikkinchisi
`409 Conflict` xatosi bilan to'xtaydi.

[@BotFather](https://t.me/BotFather) da `/newbot` → nom va username bering →
token oling.

## 4. Payme

Bog'cha o'z nomiga Payme biznes hisobini ochadi (bu **muhim** — pul
to'g'ridan-to'g'ri ularga tushadi, sizga emas). Kabinetdan:

- `PAYME_MERCHANT_ID`
- `PAYME_KEY` (asosiy kalit)

Webhook manzili sifatida kabinetga yozing:

```
https://bogcha.uz/api/payme/webhook
```

## 5. Sozlamalar

Serverda `/opt/pipookids/backend/.env`:

```bash
ENVIRONMENT=production
DATABASE_URL=postgresql+asyncpg://pipookids:<PAROL>@postgres:5432/pipookids
REDIS_URL=redis://redis:6379/0

# Har bog'cha uchun ALOHIDA yarating: openssl rand -base64 48
JWT_SECRET_KEY=<TASODIFIY>

FRONTEND_BASE_URL=https://bogcha.uz
CORS_ORIGINS=https://bogcha.uz

TELEGRAM_BOT_TOKEN=<BOTFATHER_TOKENI>
TELEGRAM_BOT_USERNAME=<bot_username>

PAYME_MERCHANT_ID=<BOG'CHANIKI>
PAYME_KEY=<BOG'CHANIKI>
PAYME_CHECKOUT_BASE_URL=https://checkout.paycom.uz

ADMIN_ALERT_CHAT_ID=<SIZNING_CHAT_ID>
RESEND_API_KEY=<KALIT>
EMAIL_FROM_ADDRESS=PipooKids <noreply@bogcha.uz>
```

Va `/opt/pipookids/.env`:

```bash
POSTGRES_PASSWORD=<TASODIFIY>
NEXT_PUBLIC_API_URL=https://bogcha.uz/api
BACKUP_PASSPHRASE=<TASODIFIY — parol menejeriga saqlang>
```

> ⚠️ `JWT_SECRET_KEY` va `POSTGRES_PASSWORD` har bog'cha uchun **boshqacha**
> bo'lishi shart. Bir xil bo'lsa, bir bog'chaning tokeni boshqasida ham
> ishlaydi.

## 6. Deploy

Mac'da mijoz sozlamasini yarating:

```bash
cp deploy/targets/example.conf deploy/targets/bogcha-a.conf
```

Ichida `SERVER` va `DOMAIN` ni to'ldiring, so'ng:

```bash
./deploy/push.sh bogcha-a
```

Migratsiyalar konteyner ishga tushganda o'zi qo'llanadi.

## 7. Admin hisobi

```bash
docker compose -f docker-compose.prod.yml exec -T backend \
  python -m app.create_superadmin --email admin@bogcha.uz --password '<PAROL>' \
  --first-name Ism --last-name Familiya
```

Super-admin bilan kirib, bog'chani va uning adminini yarating.

## 8. Cron

```cron
0 3 * * * /opt/pipookids/deploy/backup.sh >> /var/log/pipookids-backup.log 2>&1
*/5 * * * * /opt/pipookids/deploy/monitor.sh >> /var/log/pipookids-monitor.log 2>&1
```

`monitor.sh` domenni `backend/.env` dan o'zi oladi — tahrirlash shart emas.

---

## Tekshiruv ro'yxati

```bash
curl -s https://bogcha.uz/api/health          # {"status":"ok","database":"ok"}
docker compose -f docker-compose.prod.yml ps  # 5 ta konteyner running
crontab -l                                    # backup + monitor
```

Telegram botga `/start` bosib, telefon raqam yuborib, ulanishni tekshiring.

---

## Yangilanish chiqarish

Har bir mijozga alohida:

```bash
./deploy/push.sh bogcha-a
./deploy/push.sh bogcha-b
```

Mijozlar soni 5 tadan oshsa, buni sikl bilan avtomatlashtiring — aks holda
kimdir eski versiyada qolib ketadi va nosozlikni tekshirish qiyinlashadi.
