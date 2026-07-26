# Deploy tekshiruv ro'yxati

Bu o'zgarishlar serverga chiqarilishidan oldin va keyin bajarilishi kerak bo'lgan
qadamlar. Kod tomonidagi hamma narsa tayyor — quyidagilar faqat server sozlamalari.

## 1. Deploy oldidan — `backend/.env` ga qo'shish

```bash
ENVIRONMENT=production
```

Bu qiymatsiz ham xavfsiz (kod standart holda `production` deb hisoblaydi), lekin
aniq yozib qo'yish tushunarliroq.

**Muhim:** `ENVIRONMENT=production` bo'lganda Payme **sinov kaliti** endi qabul
qilinmaydi. Faqat `PAYME_KEY` (asosiy kalit) ishlaydi. Agar production'da hali
sandbox bilan test qilish kerak bo'lsa, vaqtincha `ENVIRONMENT=development`
qo'ying — lekin haqiqiy ishlatishdan oldin albatta `production` ga qaytaring.

## 2. Zaxira shifrlash uchun parol — `/opt/pipookids/.env` ga

```bash
BACKUP_PASSPHRASE=<uzun-tasodifiy-parol>
```

Parol yaratish:

```bash
openssl rand -base64 32
```

Bu parolni **alohida joyda** (parol menejeri) saqlang — u yo'qolsa zaxiralarni
ochib bo'lmaydi.

Parol sozlanmasa, zaxira Telegram'ga **umuman yuborilmaydi** (serverda saqlanadi) —
bolalarning PINFIL va ota-onalarning pasport ma'lumotlarini ochiq jo'natmaslik uchun
ataylab shunday qilingan.

Zaxirani ochish:

```bash
gpg --decrypt --batch --passphrase '<parol>' pipookids_20260726_030000.sql.gz.gpg > zaxira.sql.gz
```

Serverda `gpg` o'rnatilganini tekshiring:

```bash
which gpg || apt-get install -y gnupg
```

## 3. Deploy

**Muhim:** serverdagi `/opt/pipookids` git repozitoriysi **emas**. Repo yopiq
bo'lgani uchun server GitHub'dan o'zi torta olmaydi — kod Mac'dan `rsync` bilan
yuboriladi. Shuning uchun `git pull` ishlamaydi.

Loyiha papkasidan (Mac'da):

```bash
./deploy/push.sh
```

Skript kodni yuboradi, konteynerlarni qayta quradi va health-check kutadi.
Oldindan nima o'zgarishini ko'rish uchun:

```bash
./deploy/push.sh --dry-run
```

Serverdagi `.env`, `backend/.env` va `backups/` hech qachon ustidan yozilmaydi.

Migratsiya konteyner ishga tushganda avtomatik qo'llanadi. Yangi migratsiya
(`f1a2b3c4d5e6`) quyidagilarni qiladi:

- `invoices` jadvaliga `(tenant_id, child_id, period)` bo'yicha qisman unique indeks
  (bekor qilinganlardan tashqari)
- `children` jadvaliga `(tenant_id, pinfl)` bo'yicha qisman unique indeks
- Mavjud takroriy **to'lanmagan** invoyslarni avtomatik bekor qiladi va izohga sabab
  yozadi

**Diqqat:** agar bazada bitta bola va davr uchun ikkita **to'langan** invoys bo'lsa,
migratsiya to'xtaydi va konteyner ko'tarilmaydi. Bu ataylab shunday — bunday holat
qo'lda ko'rib chiqilishi kerak. Deploy oldidan tekshirish:

```sql
SELECT tenant_id, child_id, period, count(*)
FROM invoices WHERE status <> 'cancelled'
GROUP BY 1,2,3 HAVING count(*) > 1;
```

Bo'sh natija chiqsa — muammo yo'q.

## 4. Deploy keyin — tekshirish

```bash
curl -s https://pipookids.com/api/health
```

Kutilgan javob: `{"status":"ok","database":"ok"}`.
Endi bu endpoint bazani ham tekshiradi — Postgres o'lgan bo'lsa `503` qaytadi va
`monitor.sh` ogohlantirish yuboradi.

Bot loglarini ko'rish:

```bash
docker compose -f docker-compose.prod.yml logs bot --tail 50
```

Birinchi ishga tushishda `Chat menyulari sinxronlandi (N ta chat)` yoziladi.
Keyingi restartlarda `allaqachon sinxronlangan ... o'tkazib yuborildi` chiqadi —
demak Telegram API'ga ortiqcha yuk tushmayapti.

## 5. Cron sozlanganini tekshiring

```bash
crontab -l
```

Bo'lishi kerak (agar yo'q bo'lsa — `crontab -e` bilan qo'shing):

```cron
0 3 * * * /opt/pipookids/deploy/backup.sh
*/5 * * * * /opt/pipookids/deploy/monitor.sh
```

## 6. Nginx timeout

Umumiy e'lon va oylik invoys endi fon rejimida yuboriladi, shuning uchun so'rov
darhol qaytadi. Shunga qaramay nginx sozlamasida quyidagi bo'lgani ma'qul:

```nginx
proxy_read_timeout 60s;
proxy_connect_timeout 10s;
```
