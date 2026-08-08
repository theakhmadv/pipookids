# Xizmat ko'rsatish

Nimadir buzilganda nima qilish. Har bo'lim: **belgi → sabab → yechim**.

---

## Tez ma'lumotnoma

```bash
# Sog'liq
curl -s https://<domen>/api/health

# Konteynerlar
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml ps"

# Loglar (oxirgi 50 qator)
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs backend --tail 50"

# Resurslar
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "uptime; free -h | head -2; df -h /"
```

`<IP>` va `<domen>` — `deploy/targets/<mijoz>.conf` faylida.

---

## Health-check javoblari

| Javob | Ma'nosi | Nima qilish |
|---|---|---|
| `{"status":"ok","database":"ok","cache":"ok"}` | Hammasi joyida | — |
| `{"status":"error","database":"unavailable",...}` | Postgres javob bermayapti | [Postgres o'chgan](#postgres-ochgan) |
| `{"status":"error",...,"cache":"unavailable"}` | Redis javob bermayapti | [Redis o'chgan](#redis-ochgan) |
| Javob yo'q / timeout | Backend yoki nginx o'chgan | [Sayt ochilmayapti](#sayt-ochilmayapti) |

---

## Sayt ochilmayapti

**1. Konteynerlarni tekshiring:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml ps"
```

Beshtasi ham `running` bo'lishi kerak. To'xtaganini ko'taring:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml up -d"
```

**2. Diskni tekshiring** — eng ko'p uchraydigan sabab:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "df -h /"
```

90% dan oshgan bo'lsa Postgres yozishni to'xtatadi. [Disk to'ldi](#disk-toldi)
bo'limiga qarang.

**3. nginx:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "nginx -t && systemctl status nginx --no-pager | head -5"
```

**4. Loglar:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs --tail 100"
```

---

## Disk to'ldi

**Belgi:** Telegram'ga `⚠️ disk 80% to'ldi` xabari keladi, yoki sayt to'satdan
ishlamay qoladi.

**Sabab:** deyarli har doim Docker build keshi. Har `--build` bilan deploy
qilganda kesh o'sadi va o'zi tozalanmaydi.

**Tekshirish:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "docker system df"
```

`Build Cache` qatoridagi `RECLAIMABLE` ustuniga qarang.

**Yechim:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "docker builder prune -f"
```

Bu **xavfsiz** — ishlab turgan konteynerlar, image'lar va bazaga tegmaydi.

`push.sh` har deploydan keyin buni o'zi qiladi, shuning uchun bu odatda faqat
eski o'rnatmalarda uchraydi.

Kesh emas bo'lsa, nima joy egallaganini toping:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "du -sh /var/lib/docker /var/log /opt/pipookids | sort -rh"
```

Loglar katta bo'lsa:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "journalctl --vacuum-time=7d"
```

---

## Postgres o'chgan

**Belgi:** `/health` → `503`, `"database":"unavailable"`. Barcha sahifalar xato.

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs postgres --tail 30"
```

Ko'taring:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml up -d postgres"
```

> **Backend'ni restart qilish shart emas.** `pool_pre_ping` sozlangan — u o'lik
> ulanishlarni o'zi almashtiradi va baza qaytishi bilan tizim tiklanadi.

Postgres ko'tarilmasa, sabab odatda disk (yuqoriga qarang) yoki buzilgan volume.
Buzilgan bo'lsa — [zaxiradan tiklash](#zaxiradan-tiklash).

---

## Redis o'chgan

**Belgi:** `/health` → `503`, `"cache":"unavailable"`.

**Ta'siri:**

| Ishlaydi | Ishlamaydi |
|---|---|
| Email+parol bilan kirish | Telefon (OTP) orqali kirish |
| Barcha sahifalar va amallar | Kunlik eslatma takrorlanish himoyasi |
| To'lovlar, Payme | Urinishlarni cheklash (vaqtincha) |

Ya'ni **admin ishlay oladi, ota-onalar va tarbiyachilar kira olmaydi** (ularning
kirish kodlari Redis'da saqlanadi).

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml up -d redis"
```

Redis ma'lumoti vaqtinchalik — yo'qolsa muammo yo'q, faqat o'sha paytdagi OTP
kodlari bekor bo'ladi.

---

## Telegram bot javob bermayapti

> **Avval: bu xabar deploy'dan keyin keldimi?** Ilgari har deploy soxta
> ogohlantirish berishi mumkin edi — konteynerlar qayta ko'tarilayotgan
> paytda monitoring ularni "o'lgan" deb hisoblardi. Endi u xabar
> yuborishdan oldin 30 soniya kutib qayta tekshiradi, ya'ni deploy jim
> o'tishi kerak. Shunga qaramay qizil xabar kelsa — bu haqiqiy, quyidagini
> qiling.

**1. Bot konteyneri:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs bot --tail 30"
```

**2. `409 Conflict` xatosini qidiring.** Bu degani — **o'sha token boshqa joyda
ham ishlatilmoqda**. Ikki bog'chaga bitta bot tokeni berilgan bo'lsa shunday
bo'ladi. Yechim: har bog'chaga [@BotFather](https://t.me/BotFather) dan alohida
bot yaratish.

**3. Ishga tushish xabari** ko'rinishi kerak:

```
INFO:pipookids.telegram_bot:<Brend> Telegram bot ishga tushdi (polling)
INFO:aiogram.dispatcher:Start polling
```

**4. Token to'g'rimi:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "grep TELEGRAM_BOT_TOKEN /opt/pipookids/backend/.env | cut -c1-40"
```

---

## Ota-onaga xabar bormayapti

Sabablarni tartib bilan tekshiring:

**1. Ota-ona botga ulanganmi?** U `/start` bosib, telefon raqamini yuborishi
kerak. Tekshirish:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> 'cd /opt/pipookids && PGPW=$(grep -E "^POSTGRES_PASSWORD=" .env | cut -d= -f2-) && docker compose -f docker-compose.prod.yml exec -T -e PGPASSWORD="$PGPW" postgres psql -U pipookids -d pipookids -c "SELECT first_name, phone, telegram_chat_id IS NOT NULL AS botga_ulangan FROM users WHERE role='"'"'parent'"'"';"'
```

`botga_ulangan` = `f` bo'lsa — ota-ona hali ulanmagan.

**2. Bolaga bog'langanmi?** Ota-ona bolaga bog'lanmagan bo'lsa, xabar bormaydi.
Admin panelida bolani ochib, "Ota-onalar" bo'limini ko'ring.

**3. Botni bloklab qo'yganmi?** Loglarda `Forbidden: bot was blocked by the user`
chiqadi. Ota-ona botni blokdan chiqarishi kerak.

**4. Yuborish loglari:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs backend --tail 200 | grep -i telegram"
```

Ko'p xabar yuborilganda `X ta yuborildi, Y ta yuborilmadi` degan yozuv bo'ladi.

---

## Payme to'lovi o'tmayapti

**1. Webhook manzili to'g'ri kiritilganmi?** Payme kabinetida:

```
https://<domen>/api/payme/webhook
```

**2. Kalit to'g'rimi:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "grep -E '^PAYME_(MERCHANT_ID|KEY)=' /opt/pipookids/backend/.env | cut -c1-30"
```

**3. `ENVIRONMENT=production` bo'lsa sinov kaliti qabul qilinmaydi** — bu ataylab
shunday. Payme sandbox'da sinayotgan bo'lsangiz vaqtincha `development` qiling,
lekin **haqiqiy ishlatishdan oldin qaytaring**.

**4. Webhook loglari:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs backend --tail 100 | grep -i payme"
```

**Payme xato kodlari:**

| Kod | Ma'nosi |
|---|---|
| `-31001` | Summa noto'g'ri — qoldiqdan katta yoki noldan kichik |
| `-31003` | Invoys topilmadi |
| `-31008` | Amalni bajarib bo'lmadi — invoys to'langan, bekor qilingan yoki tasdiqlanish kutmoqda |
| `-32504` | Ruxsat yo'q — kalit noto'g'ri |

---

## Xato haqida Telegram xabari keldi

```
🔴 <Brend> backend xatosi
Yo'l: POST /invoices
Xato turi: IntegrityError
```

**Brend nomi** — qaysi bog'chada bo'lganini ko'rsatadi.

Bir xil xato 5 daqiqada bir marta yuboriladi (spam bo'lmasligi uchun). To'liq
tafsilotni loglardan oling:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs backend --tail 200 | grep -A 30 Traceback | tail -40"
```

---

## Admin tizimga kira olmayapti

Bog'cha admini va super-admin parolni to'g'ri kiritgach pochtasiga 6 xonali kod
oladi. Ya'ni **pochta ishlamasa, admin ham kira olmaydi**. Bu eng og'riqli
buzilish: mijozning butun ishi to'xtaydi.

Ikki xil ko'rinishi bor va ikkalasining ham yechimi bitta.

| Belgi | Nima bo'lgan |
|---|---|
| Kod ekranida sariq ogohlantirish: *"Kodni yuborib bo'lmadi"* | Resend so'rovni rad etdi — kalit, hisob yoki tarmoq |
| Kod ekrani odatdagidek, lekin **xat kelmayapti** | Resend qabul qildi, lekin yetkazmadi — domen tasdiqlanmagan yoki spamga tushgan |

Ikkinchisi xavfliroq: tizim buni sezmaydi, chunki Resend "qabul qildim" deb
javob bergan. Birinchisida esa sizga Telegram orqali ogohlantirish keladi.

### Avval manzilga qarang — `www` bilan ochilganmi?

Kod ekraniga umuman yetib bormay, login sahifasining o'zida qizil yozuv chiqsa
(*"Serverga ulanib bo'lmadi. Internetni tekshirib, qayta urinib ko'ring"*) — bu
pochta muammosi emas va parol ham to'g'ri. Manzil qatoriga qarang.

Frontend API manzili qurish paytida kanonik domenga qotiriladi
(`NEXT_PUBLIC_API_URL`), backend esa `CORS_ORIGINS` da faqat o'sha domenni
biladi. `www` dan ochilgan sahifa uchun bu boshqa origin bo'lib qoladi: so'rov
`400 Disallowed CORS origin` bilan qaytadi, brauzer esa buni oddiy tarmoq
uzilishi qilib ko'rsatadi. Ya'ni login-parol qanchalik to'g'ri bo'lmasin, xato
o'sha bo'laveradi.

Nginx `www` ni kanonik domenga yo'naltirishi kerak — tekshiruv:

```bash
curl -s -o /dev/null -w '%{http_code} -> %{redirect_url}\n' https://www.<domen>/
```

`301 -> https://<domen>/` chiqsa hammasi joyida. `200` chiqsa — yo'naltirish
yo'q, tuzatish quyida ("Eski serverni himoyaga o'tkazish" bo'limidan keyin).

> `CORS_ORIGINS` ga `www` ni qo'shish bu muammoni to'liq yopmaydi: refresh
> token cookie kanonik domenga yoziladi va `www` dan u uchinchi tomon
> cookie'siga aylanadi — iOS Safari va Chrome uni bloklaydi, ya'ni kirish o'tsa
> ham sessiya sahifa yangilanishida uzilardi. Bitta kanonik domen ikkala
> muammoni ham ildizidan yopadi.

### Darhol kirgizish — kod Redis'da turadi

Kod pochtaga ketmagan bo'lsa ham **yaratilgan va Redis'da saqlangan**. Uni
o'qib, adminga aytib qo'yasiz.

1. Admin saytda emailini va parolini kiritsin — kod ekrani ochilishi kerak.
   (Ochilmasa, parol noto'g'ri: bu boshqa muammo.)
2. Siz kodni o'qing — **darhol**, u 5 daqiqada eskiradi:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml exec -T redis \
   redis-cli --scan --pattern 'login_otp:*'"
```

Chiqqan kalitni ko'rsating:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml exec -T redis \
   redis-cli get 'login_otp:admin@bogcha.uz'"
```

3. Kodni adminga ayting. Kod bir marta ishlaydi.

> Kod eskirgan bo'lsa admin qaytadan email va parolini kiritsin — yangi kod
> yaratiladi. 10 daqiqada 5 martadan ko'p urinilsa cheklovga tushadi, 10 daqiqa
> kutish kerak.

### Sababni topish

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs backend --tail 300 | grep -i 'email yuborishda'"
```

Keyin [resend.com](https://resend.com) da tekshiring:

| Qayerda | Nima |
|---|---|
| **API Keys** | Kalit hali bormi, o'chirilmaganmi |
| **Domains** | Domen "Verified" holatidami — DNS yozuvlari o'zgarib ketgan bo'lishi mumkin |
| **Logs** | Xat ketganmi, bounce bo'lganmi |
| Hisob | To'lov yoki limit muammosi yo'qmi |

Kalitni almashtirgach `backend/.env` dagi `RESEND_API_KEY` ni yangilang va
backend'ni qayta ishga tushiring:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml restart backend"
```

### Butunlay yangi admin kerak bo'lsa

Parol ham yo'qolgan bo'lsa (parolni tiklash ham pochta orqali ishlaydi), yangi
admin yarating — mavjudlariga tegilmaydi:

```bash
printf '%s\n' 'Vaqtinchalik-Parol-123' | ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml exec -T backend \
   python -m app.create_tenant_admin --tenant-name '<Bog'\''cha nomi>' \
   --email zaxira-admin@bogcha.uz --first-name Zaxira --last-name Admin"
```

Bog'cha nomini aniq bilmasangiz:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> 'cd /opt/pipookids && PGPW=$(grep -E "^POSTGRES_PASSWORD=" .env | cut -d= -f2-) && docker compose -f docker-compose.prod.yml exec -T -e PGPASSWORD="$PGPW" postgres psql -U pipookids -d pipookids -tAc "SELECT name FROM tenants;"'
```

Bu hisob ham pochtaga kod yuboradi — ya'ni kirish uchun yuqoridagi Redis
qadamini takrorlaysiz. Muammo hal bo'lgach hisobni o'chiring.

---

## Zaxiradan tiklash

Zaxiralar har kuni 03:00 da shifrlangan holda Telegram'ga keladi va serverda
14 kun saqlanadi.

**1. Zaxirani oling** — Telegram'dan yuklab oling yoki serverdan:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "ls -lh /opt/pipookids/backups/"
```

**2. Shifrni oching:**

```bash
gpg --decrypt --batch --passphrase '<BACKUP_PASSPHRASE>' \
  pipookids_20260726_030000.sql.gz.gpg > zaxira.sql.gz
```

Parol `deploy/customers/<mijoz>/TOPSHIRISH.md` faylining pastki qismida.

**3. Tiklash** — ⚠️ hozirgi ma'lumot butunlay almashadi:

```bash
scp -i ~/.ssh/pipookids_hetzner zaxira.sql.gz root@<IP>:/tmp/

ssh -i ~/.ssh/pipookids_hetzner root@<IP> 'cd /opt/pipookids && \
  PGPW=$(grep -E "^POSTGRES_PASSWORD=" .env | cut -d= -f2-) && \
  docker compose -f docker-compose.prod.yml stop backend bot && \
  gunzip -c /tmp/zaxira.sql.gz | docker compose -f docker-compose.prod.yml exec -T \
    -e PGPASSWORD="$PGPW" postgres psql -U pipookids -d pipookids && \
  docker compose -f docker-compose.prod.yml start backend bot'
```

**4. Tekshiring:**

```bash
curl -s https://<domen>/api/health
```

---

## Zaxira kelmayapti

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "tail -20 /var/log/pipookids-backup.log"
```

Tez-tez uchraydigan sabablar:

| Xabar | Sabab |
|---|---|
| `BACKUP_PASSPHRASE sozlanmagan` | `/opt/pipookids/.env` da parol yo'q — qo'shing |
| `gpg: command not found` | `apt install -y gnupg` |
| Log bo'sh | Cron sozlanmagan — `crontab -l` bilan tekshiring |
| `Permission denied` | Skript exec bitsiz ko'chirilgan — pastdagi bo'limga qarang |
| `juda katta` | Baza 45 MB dan oshgan — serverda saqlanadi, Telegram'ga ketmaydi |

Qo'lda ishga tushirish (`bash` orqali — exec bitga qaramaydi):

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "/bin/bash /opt/pipookids/deploy/backup.sh"
```

### Telegram bot javob bermayapti

Bot ikki rejimda ishlay oladi. `backend/.env` dagi `TELEGRAM_WEBHOOK_SECRET`
to'ldirilgan bo'lsa — **webhook** (Telegram o'zi yuboradi), bo'sh bo'lsa —
**polling** (bot o'zi so'rab turadi). Production'da webhook.

```bash
# 1. Telegram nima deb o'ylayapti (xato bo'lsa shu yerda ko'rinadi)
TOKEN=$(ssh -i ~/.ssh/pipookids_hetzner root@<IP> "grep '^TELEGRAM_BOT_TOKEN=' /opt/pipookids/backend/.env | cut -d= -f2-")
curl -s "https://api.telegram.org/bot${TOKEN}/getWebhookInfo"

# 2. Botning o'zi tirikmi
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "curl -s localhost:8081/healthz"

# 3. Loglar
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml logs bot --tail 50"
```

`getWebhookInfo` dagi `last_error_message` eng foydali maydon: `Wrong response
from the webhook: 502` — bot konteyneri o'lgan; `404` — nginx'da `/tg/webhook`
yo'q; `401` — `TELEGRAM_WEBHOOK_SECRET` nginx orqali o'tayotgan qiymatga mos
kelmayapti.

**Polling'ga qaytarish** (webhook buzilsa, tezkor yechim): `backend/.env` dagi
`TELEGRAM_WEBHOOK_SECRET` ni bo'shatib, botni qayta ishga tushiring — u
o'zi `deleteWebhook` chaqirib polling'ga o'tadi.

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && sed -i 's/^TELEGRAM_WEBHOOK_SECRET=.*/TELEGRAM_WEBHOOK_SECRET=/' backend/.env && \
   docker compose -f docker-compose.prod.yml up -d --force-recreate bot"
```

---

### Zaxirani sinab ko'rish — yiliga bir marta

Sinalmagan zaxira — zaxira emas, taxmin. Bu tartib **2026-08-02 da bajarilgan
va ishlagan**; keyingi safar shu qadamlarni takrorlang.

Sinov jonli bazaga tegmaydi: zaxira alohida `restore_test` bazasiga tiklanadi.

```bash
# 1. Eng oxirgi zaxirani olish
scp -i ~/.ssh/pipookids_hetzner \
  root@<IP>:"$(ssh -i ~/.ssh/pipookids_hetzner root@<IP> 'ls -t /opt/pipookids/backups/pipookids_*.sql.gz | head -1')" \
  /tmp/zaxira.sql.gz

gzip -t /tmp/zaxira.sql.gz          # fayl butunmi

# 2. Alohida bazaga tiklash
docker compose up -d postgres
docker compose exec -T postgres psql -U pipookids -d postgres \
  -c "DROP DATABASE IF EXISTS restore_test;" -c "CREATE DATABASE restore_test;"
gunzip -c /tmp/zaxira.sql.gz | \
  docker compose exec -T postgres psql -U pipookids -d restore_test -v ON_ERROR_STOP=1

# 3. Migratsiyalarni yakunlash (zaxira eski versiyada bo'lishi mumkin)
docker compose run --rm \
  -e DATABASE_URL="postgresql+asyncpg://pipookids:pipookids@postgres:5432/restore_test" \
  --entrypoint sh backend -c "alembic upgrade head"

# 4. Qatorlar sonini production bilan solishtirish
docker compose exec -T postgres psql -U pipookids -d restore_test -tAc \
  "SELECT 'bolalar=' || (SELECT count(*) FROM children)
       || ' xodimlar=' || (SELECT count(*) FROM users)
       || ' invoyslar=' || (SELECT count(*) FROM invoices);"

# 5. TOZALASH — zaxirada bolalarning PINFIL'i va ota-onalarning pasport
#    ma'lumotlari bor, kompyuterda qoldirmang
docker compose exec -T postgres psql -U pipookids -d postgres -c "DROP DATABASE restore_test;"
rm -f /tmp/zaxira.sql.gz
```

**Shifrlangan nusxani ham sinang** — Telegramdagi zaxira aynan shu ko'rinishda:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> '
PASS=$(grep "^BACKUP_PASSPHRASE=" /opt/pipookids/.env | cut -d= -f2-)
SRC=$(ls -t /opt/pipookids/backups/pipookids_*.sql.gz | head -1)
gpg --batch --yes --symmetric --cipher-algo AES256 --passphrase "$PASS" -o /tmp/t.gpg "$SRC"
gpg --decrypt --batch --passphrase "$PASS" /tmp/t.gpg > /tmp/t.gz 2>/dev/null
cmp -s "$SRC" /tmp/t.gz && echo "OK: ochildi va asl nusxa bilan bir xil" || echo "XATO"
rm -f /tmp/t.gpg /tmp/t.gz'
```

> ⚠️ `BACKUP_PASSPHRASE` **serverning o'zida** turibdi. Server yo'qolsa,
> Telegramdagi shifrlangan zaxiralarni ochadigan kalit ham yo'qoladi — ya'ni
> off-site nusxa aynan kerak bo'lgan holatda ishlamaydi. Parolning nusxasi
> parol menejeringizda bo'lishi shart.

---

### Zaxira olinyaptimi? — eng muhim tekshiruv

Bu bir marta jimgina buzilgan: `deploy/backup.sh` va `deploy/monitor.sh` git'da
exec bitsiz saqlanib qolgan, rsync ularni serverga 644 qilib ko'chirgan va cron
`Permission denied` bergan. Natijada **13 kun davomida na zaxira olindi, na
monitoring ishladi** — va hech qanday ogohlantirish kelmadi, chunki
ogohlantirish yuboradigan narsaning o'zi o'lgan edi.

Shuning uchun oyda bir marta shuni tekshiring:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "ls -la /opt/pipookids/backups/ | tail -3"
```

Bugungi yoki kechagi sanali fayl bo'lishi shart. Bo'lmasa:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "chmod +x /opt/pipookids/deploy/*.sh"
```

Va loyihada git rejimini to'g'irlang, aks holda keyingi deploy uni yana buzadi:

```bash
git ls-files -s deploy/          # hammasi 100755 bo'lishi kerak
git update-index --chmod=+x deploy/backup.sh deploy/monitor.sh
```

---

## Deploy muvaffaqiyatsiz tugadi

`push.sh` oxirida `🔴 Health endpoint javob bermadi` chiqsa — u backend
loglarini o'zi ko'rsatadi.

Ko'p uchraydigan sabab: **migratsiya to'xtadi**. Loglarda quyidagilarni qidiring:

```
alembic.util.exc.CommandError
sqlalchemy.exc.IntegrityError
```

Migratsiya ma'lumot tufayli to'xtasa (masalan takroriy yozuv), avval bazadagi
muammoni hal qiling. Migratsiya holatini ko'rish:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml exec -T backend alembic current"
```

---

## Ma'lumot yaxlitligini tekshirish

Pul hisobida shubha bo'lsa, quyidagilar **0** qaytarishi kerak:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> 'cd /opt/pipookids && PGPW=$(grep -E "^POSTGRES_PASSWORD=" .env | cut -d= -f2-) && docker compose -f docker-compose.prod.yml exec -T -e PGPASSWORD="$PGPW" postgres psql -U pipookids -d pipookids -c "
SELECT '"'"'paid_amount to lovlarga mos emas'"'"' AS tekshiruv, count(*) FROM invoices i
  WHERE i.paid_amount <> COALESCE((SELECT sum(p.amount) FROM payments p WHERE p.invoice_id=i.id AND p.status='"'"'paid'"'"'),0)
UNION ALL SELECT '"'"'paid_amount summadan katta'"'"', count(*) FROM invoices WHERE paid_amount > amount
UNION ALL SELECT '"'"'to lov summasi manfiy'"'"', count(*) FROM payments WHERE amount <= 0
UNION ALL SELECT '"'"'yetim to lov'"'"', count(*) FROM payments p LEFT JOIN invoices i ON i.id=p.invoice_id WHERE i.id IS NULL;"'
```

Nol bo'lmasa — menga yozing, o'sha holatni tekshirish kerak.

---

## Eski serverni himoyaga o'tkazish — bir martalik

`new-customer.sh` endi nginx cheklovlarini, xavfsizlik sarlavhalarini, `ufw` va
faqat-kalitli SSH ni o'zi sozlaydi. Lekin bu **yangi** serverlarga tegishli:
allaqachon ishlab turgan serverdagi nginx fayli o'z joyida qoladi.

> **Faylni SHABLON BILAN ALMASHTIRMANG.** Ishlab turgan serverning
> konfiguratsiyasi vaqt o'tib shablondan oldinga ketgan bo'lishi mumkin —
> `pipookids.com` da aynan shunday edi: unda `www` server_name'da, kuchliroq
> HSTS va `X-Real-IP` bor edi, shablonda esa yo'q. Almashtirish ularni
> yo'qotardi va certbot'ning SSL blokini ham o'chirardi. To'g'ri yo'l —
> **yetishmayotganini qo'shish**.

**1. Devor va SSH** (nginx'ga tegmaydi, xavfsiz). Allaqachon sozlangan bo'lsa
buyruq hech narsani o'zgartirmaydi:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "
  apt-get install -y -qq ufw >/dev/null
  ufw allow OpenSSH >/dev/null && ufw allow 'Nginx Full' >/dev/null
  ufw --force enable >/dev/null && ufw status | head -3
  mkdir -p /etc/ssh/sshd_config.d
  printf 'PasswordAuthentication no\nPermitRootLogin prohibit-password\n' \
    > /etc/ssh/sshd_config.d/00-pipookids.conf
  sshd -t && systemctl reload ssh && echo 'SSH: faqat kalit bilan' \
    || rm -f /etc/ssh/sshd_config.d/00-pipookids.conf
"
```

Shundan keyin **yangi terminal ochib** serverga kira olishingizni tekshiring.
Kira olmasangiz — eski terminal hali ochiq, `rm /etc/ssh/sshd_config.d/00-pipookids.conf`
va `systemctl reload ssh` bilan orqaga qayting.

**2. Nginx — nima yetishmayotganini aniqlang.** Fayl nomi mijozga qarab farq
qiladi (`pipookids.com` da u shunchaki `pipookids`):

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "
  CONF=\$(readlink -f /etc/nginx/sites-enabled/* | head -1)
  echo \"fayl: \$CONF\"
  for d in limit_req_zone Strict-Transport-Security X-Content-Type-Options \
           Referrer-Policy Permissions-Policy X-Real-IP 'server_name.*www'; do
    printf '  %-28s %s\n' \"\$d\" \"\$(grep -cE \"\$d\" \$CONF)\"
  done
"
```

`0` chiqqanlari qo'shilishi kerak. Odatda bu faqat `limit_req_zone` bo'ladi.

**3. Yetishmayotganini qo'shing.** Faylni tahrirlashdan oldin zaxira oling:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "CONF=\$(readlink -f /etc/nginx/sites-enabled/* | head -1); cp \$CONF /root/nginx.before-hardening"
```

Keyin faylni qo'lda tahrirlang (`nano`) va `deploy/customers/<mijoz>/nginx.conf`
dan yetishmayotgan qismlarni ko'chiring:

- `limit_req_zone` va `limit_req_status` — **fayl boshiga**, `server {` dan
  tashqarida (`sites-enabled/*` nginx.conf ning `http` bloki ichiga qo'shiladi,
  ya'ni bu to'g'ri kontekst)
- `limit_req zone=pipookids_api burst=60 nodelay;` — `location /api/` ichiga
- `limit_req zone=pipookids_auth burst=20 nodelay;` — Swagger blokiga
- `location = /api/payme/webhook` va `location ~ ^/api/auth/(login|otp|password-reset)`
  bloklari — mavjud `location /api/` dan **oldin** yozing (tartib shart emas,
  lekin o'qish osonroq bo'ladi)

Payme va Telegram webhooklarini cheklovga qo'shmang — o'z himoyamiz to'lovni
yoki xabarni to'sib qo'ymasligi kerak.

**4. Tekshiring va faqat o'tgandan keyin qayta yuklang:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "nginx -t && systemctl reload nginx && echo OK"
```

**5. Ishlayotganini tasdiqlang** — beshtasi ham:

```bash
curl -s https://<domen>/api/health                                    # ok
curl -s -o /dev/null -w '%{http_code}\n' https://www.<domen>/         # 301 (kanonik domenga)
curl -sI https://<domen>/ | grep -i strict-transport                  # sarlavha bor
curl -s -o /dev/null -w '%{http_code}\n' https://<domen>/api/docs     # 401
curl -s -X POST https://<domen>/api/payme/webhook \
  -H 'Content-Type: application/json' -d '{"method":"CheckTransaction","id":1}'   # -32504
```

Cheklov haqiqatan ishlayotganini ko'rish uchun **har safar boshqa email** bilan
urinib ko'ring — ilovaning o'z cheklovi bir xil emailni sanaydi, nginx esa IP ni:

```bash
for i in $(seq 1 40); do
  curl -s -o /dev/null -w '%{http_code} ' -X POST https://<domen>/api/auth/login \
    -H 'Content-Type: application/json' -d "{\"email\":\"$i-$RANDOM@x.uz\",\"password\":\"xxxxxxxx\"}"
done; echo
```

Bir qismi `401` (ilovaga yetdi), qolgani `429` (nginx to'sdi) bo'lishi kerak.
Hammasi `401` bo'lsa — cheklov ishlamayapti, `limit_req` qayerga qo'yilganini
tekshiring. Kim to'sganini jurnal aytadi:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "grep 'limiting requests' /var/log/nginx/error.log | tail -3"
```

**Orqaga qaytarish:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "CONF=\$(readlink -f /etc/nginx/sites-enabled/* | head -1); \
   cp /root/nginx.before-hardening \$CONF && nginx -t && systemctl reload nginx"
```

---

## `www` yo'naltirishini qo'shish — bir martalik

Yuqoridagi *"Avval manzilga qarang"* tekshiruvi `301` o'rniga `200` qaytargan
serverlarda kerak. `new-customer.sh` buni endi o'zi qo'yadi, ya'ni bu faqat
shundan oldin ochilgan serverlarga tegishli.

Buyruq zaxira oladi, blokni **asosiy** `server { }` ichiga qo'yadi va `nginx -t`
o'tmasa qayta yuklamaydi. 17-qator kutilgandek bo'lmasa — hech narsa
o'zgartirmay to'xtaydi:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> 'bash -s' <<'REMOTE'
set -e
CONF=$(readlink -f /etc/nginx/sites-enabled/* | head -1)
LINE=$(grep -n '^    server_name .* www\.' "$CONF" | head -1 | cut -d: -f1)
[ -n "$LINE" ] || { echo "TO'XTATILDI: server_name qatori topilmadi"; exit 1; }
DOMAIN=$(sed -n "${LINE}p" "$CONF" | awk '{print $2}' | tr -d ';')
cp "$CONF" /root/nginx.before-www-redirect

cat > /root/www-redirect.conf <<SNIP
    # www -> kanonik domen. Frontend API manzili qurish paytida
    # https://${DOMAIN}/api deb qotirilgan: www dan ochilgan sahifa uchun bu
    # boshqa origin va backend uni "Disallowed CORS origin" bilan rad etadi.
    # Natijada login-parol to'g'ri bo'lsa ham "Serverga ulanib bo'lmadi" chiqadi.
    # Refresh token cookie ham kanonik domenga yoziladi — www dan u uchinchi
    # tomon cookie'si bo'lib qoladi va iOS uni bloklaydi. Bitta kanonik domen
    # ikkalasini ham yopadi.
    if (\$host = www.${DOMAIN}) {
        return 301 https://${DOMAIN}\$request_uri;
    }
SNIP

sed -i "${LINE}r /root/www-redirect.conf" "$CONF"
nginx -t && systemctl reload nginx && echo "BAJARILDI"
REMOTE
```

Tasdiqlash — `301 -> https://<domen>/` chiqishi kerak:

```bash
curl -s -o /dev/null -w '%{http_code} -> %{redirect_url}\n' https://www.<domen>/
```

**Orqaga qaytarish:**

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> \
  "CONF=\$(readlink -f /etc/nginx/sites-enabled/* | head -1); \
   cp /root/nginx.before-www-redirect \$CONF && nginx -t && systemctl reload nginx"
```

---

## Muntazam ishlar

| Qachon | Nima |
|---|---|
| Har oy | `df -h /` va `free -h` — resurslar |
| Har oy | Bitta zaxirani ochib ko'ring — parol ishlayaptimi |
| 3 oyda | Ubuntu yangilanishlari: `apt update && apt upgrade -y && reboot` |
| Yangilanish chiqarganda | Avval o'z bog'changizga, keyin mijozlarga |

SSL sertifikati o'zi yangilanadi (certbot cron o'rnatadi). Tekshirish:

```bash
ssh -i ~/.ssh/pipookids_hetzner root@<IP> "certbot certificates | grep -E 'Domain|Expiry'"
```
