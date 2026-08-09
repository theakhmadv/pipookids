#!/bin/bash
# Yangi bog'cha uchun barcha sozlamalarni tayyorlaydi.
#
# Sizdan bog'cha ma'lumotlarini so'raydi, sirlarni o'zi yaratadi va serverga
# joylaydi. Qo'lda .env yozish yoki parol o'ylab topish kerak emas.
#
# Oldindan tayyor bo'lishi kerak (skript boshlanishida ro'yxat ko'rsatiladi):
#   - Hetzner serveri (Ubuntu 24.04), IP manzili
#   - Domen, DNS serverning IP siga yo'naltirilgan
#   - Payme kassasi (Kassa ID + kalit)
#   - Telegram bot tokeni (@BotFather)
#   - Resend API kaliti
#
# Ishga tushirish (loyiha papkasidan):
#   ./deploy/new-customer.sh

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

bold() { printf "\033[1m%s\033[0m\n" "$1"; }
ask() {
  local prompt="$1" var="$2" value=""
  while [ -z "$value" ]; do
    read -r -p "  $prompt: " value
    [ -z "$value" ] && echo "     (bo'sh qoldirib bo'lmaydi)"
  done
  printf -v "$var" '%s' "$value"
}
# Bog'chaning rekvizitlari uchun. Ular tizim ishlashiga ta'sir qilmaydi —
# faqat bog'cha kartochkasida ko'rinadi va keyinroq UI'dan to'ldirilsa ham
# bo'ladi, shuning uchun bu yerda majburiy qilinmaydi.
ask_optional() {
  local prompt="$1" var="$2" value=""
  read -r -p "  $prompt: " value
  printf -v "$var" '%s' "$value"
}

echo
bold "═══ Yangi bog'cha ochish ═══"
echo
echo "Boshlashdan oldin quyidagilar tayyor bo'lishi kerak:"
echo "  1. Hetzner serveri (CPX22, Ubuntu 24.04) — IP manzili"
echo "  2. Domen olingan va DNS serverning IP siga yo'naltirilgan"
echo "  3. merchant.payme.uz da kassa — Kassa ID va kaliti"
echo "  4. @BotFather da yangi bot — tokeni"
echo "  5. Resend'da domen qo'shilgan"
echo
read -r -p "Hammasi tayyormi? [ha/yo'q] " ready
[ "$ready" = "ha" ] || { echo "Tayyor bo'lgach qaytadan ishga tushiring."; exit 0; }

echo
bold "── Bog'cha ma'lumotlari ──"
ask "Qisqa nom (fayl nomi uchun, masalan: quyoshcha)" SLUG
ask "Brend nomi (ilovada ko'rinadi, masalan: Quyoshcha)" BRAND
ask "Domen (masalan: quyoshcha.uz)" DOMAIN
ask "Server IP" SERVER_IP
ask "Admin emaili" ADMIN_EMAIL
echo "  (quyidagi uchtasi ixtiyoriy — Enter bosib o'tkazsangiz, keyinroq"
echo "   ilovadagi «Bog'chalar» bo'limidan to'ldirasiz)"
ask_optional "INN" INN
ask_optional "Litsenziya raqami" LICENSE
ask_optional "Manzil" ADDRESS

echo
bold "── Payme ──"
ask "Kassa ID (merchant id)" PAYME_ID
ask "Kassa kaliti" PAYME_KEY

echo
bold "── Telegram ──"
ask "Bot tokeni" BOT_TOKEN
ask "Bot username (@ siz)" BOT_USERNAME

echo
bold "── Email va ogohlantirish ──"
ask "Resend API kaliti" RESEND_KEY
ask "Sizning Telegram chat ID (xatolar shu yerga keladi)" ALERT_CHAT

# Sirlar qo'lda o'ylab topilmaydi — har mijozda boshqacha bo'lishi shart
JWT_SECRET=$(openssl rand -base64 48 | tr -d '\n')
PG_PASSWORD=$(openssl rand -base64 24 | tr -d '\n/+=')
BACKUP_PASS=$(openssl rand -base64 32 | tr -d '\n')
# Telegram webhook uchun. Faqat A-Z a-z 0-9 _ - ruxsat etiladi, shuning uchun hex.
WEBHOOK_SECRET=$(openssl rand -hex 32)
ADMIN_PASSWORD=$(openssl rand -base64 12 | tr -d '\n/+=')
# Swagger hujjati parol bilan yopiladi — u API'ning to'liq xaritasi
DOCS_PASSWORD=$(openssl rand -base64 12 | tr -d '\n/+=')

OUT_DIR="${PROJECT_DIR}/deploy/customers/${SLUG}"
mkdir -p "$OUT_DIR"

cat > "${OUT_DIR}/backend.env" <<EOF
ENVIRONMENT=production
BRAND_NAME=${BRAND}

DATABASE_URL=postgresql+asyncpg://pipookids:${PG_PASSWORD}@postgres:5432/pipookids
REDIS_URL=redis://redis:6379/0

JWT_SECRET_KEY=${JWT_SECRET}
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_HOURS=1

# Backend nginx ortida /api/ da turadi — Swagger manzillari shunga qarab quriladi
ROOT_PATH=/api

FRONTEND_BASE_URL=https://${DOMAIN}
CORS_ORIGINS=https://${DOMAIN}

TELEGRAM_BOT_TOKEN=${BOT_TOKEN}
TELEGRAM_BOT_USERNAME=${BOT_USERNAME}
TELEGRAM_WEBHOOK_SECRET=${WEBHOOK_SECRET}

PAYME_MERCHANT_ID=${PAYME_ID}
PAYME_KEY=${PAYME_KEY}
PAYME_CHECKOUT_BASE_URL=https://checkout.paycom.uz

ADMIN_ALERT_CHAT_ID=${ALERT_CHAT}
RESEND_API_KEY=${RESEND_KEY}
EMAIL_FROM_ADDRESS=${BRAND} <noreply@${DOMAIN}>

# nodavlat-bogcha.uz — davomatni davlat tizimi bilan solishtirish (faqat o'qish).
#
# Bo'sh qoldiriladi va keyin to'ldiriladi: o'rnatish paytida bog'chaning
# davlat tizimidagi hisobi hali tayyor bo'lmasligi mumkin, integratsiya esa
# ixtiyoriy — bo'sh bo'lsa tizim shusiz ham to'liq ishlaydi.
#
# NODAVLAT_MTT_ID, _REGION_ID va _DISTRICT_ID saytdagi davomat sahifasining
# manzilidan olinadi: ...?reg=NN&dist=NNNN&mtt=NNNNNNN&...
NODAVLAT_USERNAME=
NODAVLAT_PASSWORD=
NODAVLAT_MTT_ID=
NODAVLAT_REGION_ID=
NODAVLAT_DISTRICT_ID=
EOF

cat > "${OUT_DIR}/root.env" <<EOF
POSTGRES_PASSWORD=${PG_PASSWORD}
NEXT_PUBLIC_API_URL=https://${DOMAIN}/api
BRAND_NAME=${BRAND}
BACKUP_PASSPHRASE=${BACKUP_PASS}
EOF

cat > "${PROJECT_DIR}/deploy/targets/${SLUG}.conf" <<EOF
# ${BRAND} — ${DOMAIN}
SERVER="root@${SERVER_IP}"
DOMAIN="${DOMAIN}"
SSH_KEY="\$HOME/.ssh/pipookids_hetzner"
REMOTE_DIR="/opt/pipookids"
EOF

cat > "${OUT_DIR}/nginx.conf" <<EOF
# So'rovlar cheklovi IP bo'yicha. Ilova ichidagi cheklovlar (Redis'da) email,
# telefon yoki foydalanuvchi bo'yicha sanaydi — ya'ni har safar boshqa raqam
# bilan urinilsa ular umuman ishlamaydi. Aynan shu tufayli bog'chaning butun
# ota-onalar telefon ro'yxatini \`/api/auth/otp/request\` orqali sekin-asta
# aniqlab olish mumkin edi. Bu yerdagi cheklov shu yo'lni yopadi.
#
# Ikki zona, chunki ikki xil trafik:
#   auth — kirish va kod so'rash. Odam bir daqiqada 30 marta kirmaydi,
#          hujum qiluvchi esa aynan shu yerni qo'zg'aydi.
#   api  — qolgan ilova trafigi. Bu yerda maqsad faqat toshqinga qarshi:
#          bir sahifa ochilishi bir necha so'rov yuboradi va O'zbekistonda
#          ko'p foydalanuvchi umumiy NAT ortida — ya'ni bitta IP butun
#          bog'chaga tegishli bo'lishi mumkin. Shuning uchun keng qo'yilgan.
limit_req_zone \$binary_remote_addr zone=pipookids_auth:10m rate=30r/m;
limit_req_zone \$binary_remote_addr zone=pipookids_api:10m rate=30r/s;

# Cheklovga tushgan so'rov 503 emas, 429 qaytarsin — mijoz uni "server buzildi"
# emas, "sekinlashtiring" deb tushunadi.
limit_req_status 429;

server {
    # \`www\` ham shu yerda: DNS'da ikkala yozuv ham serverga qaratilgan
    # (docs/01, 2-qadam). Bunisiz www.\${DOMAIN} ga kelgan so'rov bu blokka
    # tushmay, nginx'ning standart serveriga borib qolardi. Certbot ham
    # sertifikatga qaysi nomlarni qo'shishni shu ro'yxatdan topadi.
    server_name ${DOMAIN} www.${DOMAIN};

    # Ilova faqat BITTA kanonik domenda ochiladi, www esa unga yo'naltiriladi.
    # Bunisiz www da sahifa ochilardi-yu, ichida ikki narsa jimgina buzilardi:
    #
    #   1. Frontend API manzili qurish paytida qotiriladi
    #      (NEXT_PUBLIC_API_URL=https://\${DOMAIN}/api). www dan ochilgan sahifa
    #      uchun bu BOSHQA origin — backend uni CORS_ORIGINS da topmay
    #      "Disallowed CORS origin" bilan rad etadi. Brauzer buni oddiy tarmoq
    #      uzilishi qilib ko'rsatadi: foydalanuvchi to'g'ri login-parol bilan
    #      ham "Serverga ulanib bo'lmadi" ni ko'rardi.
    #   2. Refresh token cookie kanonik domenga yoziladi. www dan u uchinchi
    #      tomon cookie'siga aylanadi — iOS Safari va Chrome uni bloklaydi,
    #      ya'ni CORS tuzatilganda ham sessiya sahifa yangilanishida uzilardi.
    #
    # Shuning uchun to'g'ri yechim CORS ro'yxatiga www ni qo'shish EMAS, balki
    # bitta kanonik domen. \`if\` bu yerda xavfsiz: server konteksti va faqat
    # \`return\` — certbot ham aynan shu ko'rinishni o'zi yozadi.
    if (\$host = www.${DOMAIN}) {
        return 301 https://${DOMAIN}\$request_uri;
    }

    # Barcha javoblarga qo'yiladi. \`always\` — xato javoblarida ham qolishi uchun.
    # Diqqat: biror \`location\` ichida \`add_header\` paydo bo'lsa, shu joyda
    # quyidagilar MEROS BO'LMAY QOLADI va ularni o'sha yerda takrorlash kerak.
    #
    # includeSubDomains ATAYLAB yo'q. Certbot quyida www bilan birga sertifikat
    # olishga urinadi, lekin www yozuvi hali tarqalmagan bo'lsa faqat asosiy
    # domen bilan qaytadi. O'sha holatda includeSubDomains www ni butunlay
    # ochilmaydigan qilib qo'yardi — brauzer HTTPS talab qiladi, sertifikat esa
    # yo'q. Sertifikat www ni qamraganiga ishonch hosil qilgach
    # (\`certbot certificates\`) uni qo'lda kuchaytirish mumkin:
    #     add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    # Swagger hujjati — parol bilan yopiq. 58 ta endpointning to'liq xaritasi
    # ochiq turishi hujum qilmoqchi bo'lganga tayyor yo'riqnoma berardi.
    # Ma'lumot chiqmaydi (hammasi autentifikatsiya ortida), lekin API
    # yuzasini bepul ko'rsatishning hojati yo'q.
    location ~ ^/api/(docs|redoc|openapi\.json) {
        auth_basic "PipooKids API hujjati";
        auth_basic_user_file /etc/nginx/.htpasswd-pipookids;
        # nginx'ning basic auth'ida urinishlar cheklovi yo'q — parolni cheksiz
        # terib ko'rsa bo'lardi.
        limit_req zone=pipookids_auth burst=20 nodelay;

        rewrite ^/api/(.*)\$ /\$1 break;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    # Payme webhook cheklovdan ATAYLAB tashqarida — aniq mos kelish (\`=\`) shu
    # sababli, u pastdagi umumiy /api/ blokidan ustun turadi.
    #
    # Bu yo'lni odam emas, Payme serveri chaqiradi va bitta to'lov uchun bir
    # necha so'rov ketma-ket keladi (CheckPerformTransaction → CreateTransaction
    # → PerformTransaction). Eslatmalar yuborilgan kuni o'nlab ota-ona bir
    # vaqtda to'lasa, cheklov ularni 429 bilan rad etib, pul o'tgan-o'tmagani
    # noaniq holatga tushardi. Himoya bu yerda kerak ham emas: har bir so'rov
    # Basic auth kaliti bilan tekshiriladi.
    location = /api/payme/webhook {
        proxy_pass http://127.0.0.1:8000/payme/webhook;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 60s;
    }

    # Kirish, kod so'rash va parol tiklash — hujum aynan shu yerga qaratiladi.
    #
    # /auth/refresh, /auth/me, /auth/logout va /auth/telegram-webapp ATAYLAB bu
    # ro'yxatda yo'q: ular har sahifa ochilganda chaqiriladi va bu yerga tushsa
    # ilova oddiy ishlashda ham cheklovga urilib qolardi.
    location ~ ^/api/auth/(login|otp|password-reset) {
        limit_req zone=pipookids_auth burst=20 nodelay;

        rewrite ^/api/(.*)\$ /\$1 break;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location /api/ {
        # Keng cheklov: maqsad faqat toshqinni to'sish. Odam sekundiga 30 ta
        # so'rov yubormaydi, bir sahifa ochilishi esa burst ichiga sig'adi.
        limit_req zone=pipookids_api burst=60 nodelay;

        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 60s;
    }

    # Telegram webhook. Manzil sir emas — himoya botga o'tadigan
    # X-Telegram-Bot-Api-Secret-Token sarlavhasida, uni bot tekshiradi.
    #
    # Bu ham cheklovdan tashqarida: yangilanishlarni Telegram yuboradi va
    # e'lon tarqatilgandan keyin ular to'p-to'p keladi. Cheklansa, javob
    # olmagan Telegram qayta yuborishga o'tadi va ota-onalar xabarni ikki
    # marta oladi yoki umuman olmaydi.
    location /tg/webhook {
        proxy_pass http://127.0.0.1:8081/tg/webhook;
        proxy_set_header Host \$host;
        proxy_set_header X-Telegram-Bot-Api-Secret-Token \$http_x_telegram_bot_api_secret_token;
    }
}
EOF

cat > "${OUT_DIR}/TOPSHIRISH.md" <<EOF
# ${BRAND} — kirish ma'lumotlari

Domen: https://${DOMAIN}
Telegram bot: @${BOT_USERNAME}

## Admin hisobi

Email : ${ADMIN_EMAIL}
Parol : ${ADMIN_PASSWORD}

Bu — bog'cha admini: bolalar, xodimlar, ota-onalar, to'lovlar, davomat va
xabarlar shu hisob ostida boshqariladi.

Kirishda parol yetarli emas — pochtaga 6 xonali kod keladi, uni ham kiritish
kerak. Ya'ni ${ADMIN_EMAIL} pochtasi ishlayotgan bo'lishi shart.

Birinchi kirishdan keyin parolni o'zgartirishni tavsiya qiling.

## Payme webhook

Payme kabinetiga quyidagi manzilni kiriting:

    https://${DOMAIN}/api/payme/webhook

## Ota-onalar uchun

Ota-ona botga o'tadi (@${BOT_USERNAME}), /start bosadi va telefon raqamini
yuboradi. Shundan keyin to'lov xabarlari va kirish kodlari shu yerga keladi.

---
⚠️ SIZ UCHUN — mijozga bermang:

Zaxira paroli: ${BACKUP_PASS}
(kechasi Telegram'ga keladigan shifrlangan zaxiralarni ochish uchun)

API hujjati: https://${DOMAIN}/api/docs
  login: admin
  parol: ${DOCS_PASSWORD}
EOF

chmod 600 "${OUT_DIR}"/*.env "${OUT_DIR}/TOPSHIRISH.md"

echo
bold "── Sozlamalar tayyorlandi ──"
echo "  ${OUT_DIR}/"
echo "    backend.env      → serverdagi /opt/pipookids/backend/.env"
echo "    root.env         → serverdagi /opt/pipookids/.env"
echo "    nginx.conf       → serverdagi /etc/nginx/sites-available/${DOMAIN}"
echo "    TOPSHIRISH.md    → mijozga beriladigan ma'lumotlar"
echo "  deploy/targets/${SLUG}.conf"
echo
read -r -p "Serverni hozir sozlaymizmi? [ha/yo'q] " do_setup
[ "$do_setup" = "ha" ] || {
  echo
  echo "Keyinroq: ./deploy/new-customer.sh o'rniga qo'lda —"
  echo "  docs/yangi-bogcha-ochish.md ga qarang"
  exit 0
}

SSH_KEY="$HOME/.ssh/pipookids_hetzner"
SERVER="root@${SERVER_IP}"

echo
bold "── Serverda dasturlar o'rnatilmoqda ──"
ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new "$SERVER" \
  "apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
   docker.io docker-compose-plugin nginx certbot python3-certbot-nginx gnupg ufw >/dev/null && \
   mkdir -p /opt/pipookids/backend"

bold "── Xavfsizlik devori ──"
# SSH ga ruxsat AVVAL beriladi, devor keyin yoqiladi. Aksincha qilinsa, shu
# skriptning o'zi serverdan uzilib qoladi va davom eta olmaydi.
#
# "Nginx Full" — 80 va 443. 80 ochiq qolishi shart: Let's Encrypt sertifikatni
# aynan shu port orqali tekshiradi.
#
# DIQQAT: Docker o'z iptables qoidalarini ufw'dan CHETLAB yozadi. Hozir bu
# muammo emas — docker-compose.prod.yml portlarni faqat 127.0.0.1 ga chiqaradi,
# postgres va redis esa umuman chiqarmaydi. Lekin kelajakda biror `ports:` ga
# tashqi manzil qo'shilsa, ufw uni TO'SMAYDI.
ssh -i "$SSH_KEY" "$SERVER" \
  "ufw allow OpenSSH >/dev/null && ufw allow 'Nginx Full' >/dev/null && \
   ufw --force enable >/dev/null && echo '  Ochiq portlar: 22 (SSH), 80 va 443 (sayt)'"

bold "── SSH: faqat kalit bilan ──"
# Kalit allaqachon ishlayapti — shu buyruqning o'zi o'sha kalit orqali ketyapti,
# ya'ni parolni o'chirish sizni tashqarida qoldirmaydi.
#
# Sozlama drop-in faylga yoziladi va nomi ATAYLAB `00-` bilan boshlanadi:
# sshd_config.d ichidagi fayllar alifbo tartibida o'qiladi va sshd'da BIRINCHI
# uchragan qiymat kuchda qoladi. Hetzner obrazidagi `50-cloud-init.conf` da
# `PasswordAuthentication yes` turishi mumkin — `00-` uni bekor qiladi.
#
# `sshd -t` — reload'dan oldingi tekshiruv. Xato sozlama bilan reload qilinsa,
# SSH xizmati ko'tarilmay qolishi va serverga kirish yo'li yopilishi mumkin.
# Shuning uchun tekshiruv yiqilsa fayl o'chiriladi va hammasi joyida qoladi.
ssh -i "$SSH_KEY" "$SERVER" \
  "mkdir -p /etc/ssh/sshd_config.d && \
   printf 'PasswordAuthentication no\nPermitRootLogin prohibit-password\n' \
     > /etc/ssh/sshd_config.d/00-pipookids.conf && \
   { sshd -t && systemctl reload ssh && echo '  Parol bilan kirish o'\''chirildi'; } || \
   { rm -f /etc/ssh/sshd_config.d/00-pipookids.conf; \
     echo '  ⚠️ SSH sozlamasi qabul qilinmadi — o'\''zgarishsiz qoldirildi'; }"

bold "── Sozlamalar joylanmoqda ──"
scp -i "$SSH_KEY" -q "${OUT_DIR}/backend.env" "${SERVER}:/opt/pipookids/backend/.env"
scp -i "$SSH_KEY" -q "${OUT_DIR}/root.env" "${SERVER}:/opt/pipookids/.env"
scp -i "$SSH_KEY" -q "${OUT_DIR}/nginx.conf" "${SERVER}:/etc/nginx/sites-available/${DOMAIN}"
# Swagger hujjati uchun parol. Hash serverda yaratiladi — parolning o'zi
# faylga yozilmaydi va buyruq tarixida qolmaydi.
ssh -i "$SSH_KEY" "$SERVER" \
  "printf 'admin:%s\\n' \"\$(openssl passwd -apr1 '${DOCS_PASSWORD}')\" \
     > /etc/nginx/.htpasswd-pipookids && chmod 640 /etc/nginx/.htpasswd-pipookids"

ssh -i "$SSH_KEY" "$SERVER" \
  "ln -sf /etc/nginx/sites-available/${DOMAIN} /etc/nginx/sites-enabled/${DOMAIN} && \
   rm -f /etc/nginx/sites-enabled/default && nginx -t -q && systemctl reload nginx"

bold "── SSL sertifikati ──"
# Sertifikat `www` ni ham qamraydi: docs/01 ikkala A yozuvini ham serverga
# qaratishni aytadi va nginx bloki ikkalasini ham tinglaydi. Bunisiz
# www.${DOMAIN} da brauzer sertifikat xatosini ko'rsatardi.
#
# Certbot BARCHA domenlarni birdan tekshiradi — www yozuvi hali tarqalmagan
# bo'lsa butun sertifikat berilmaydi. Shuning uchun muvaffaqiyatsiz bo'lsa
# faqat asosiy domen bilan qayta urinamiz: sayt umuman SSL siz qolgandan ko'ra
# `www` siz sertifikat ma'qul. www keyinroq qo'shiladi (buyruq quyida).
if ssh -i "$SSH_KEY" "$SERVER" \
  "certbot --nginx -d ${DOMAIN} -d www.${DOMAIN} --non-interactive --agree-tos -m ${ADMIN_EMAIL} --redirect"; then
  echo "  Sertifikat ${DOMAIN} va www.${DOMAIN} uchun olindi"
elif ssh -i "$SSH_KEY" "$SERVER" \
  "certbot --nginx -d ${DOMAIN} --non-interactive --agree-tos -m ${ADMIN_EMAIL} --redirect"; then
  echo "  ⚠️ Sertifikat faqat ${DOMAIN} uchun olindi — www yozuvi hali tarqalmagan."
  echo "     DNS tarqalgach: certbot --nginx -d ${DOMAIN} -d www.${DOMAIN} --expand"
else
  echo "  ⚠️ SSL o'rnatilmadi — DNS hali yo'naltirilmagan bo'lishi mumkin."
  echo "     Keyinroq qo'lda: certbot --nginx -d ${DOMAIN} -d www.${DOMAIN}"
fi

bold "── Kod yuborilmoqda va ishga tushirilmoqda ──"
"${PROJECT_DIR}/deploy/push.sh" "$SLUG"

bold "── Bog'cha va admin hisobi yaratilmoqda ──"
# Ilgari bu yerda `create_superadmin` turardi va mijozga `tenant_id` siz
# super-admin hisobi topshirilardi. Bunday hisob kundalik ishning hech biriga
# kira olmaydi — guruh, bola, xodim, invoys, davomat, xabar: hammasi 403.
# Ya'ni o'rnatish "tayyor" deb tugardi, lekin bog'chada ishlaydigan hisob
# qolmasdi va buni faqat mijoz kirishga urinib ko'rgach bilinardi.
#
# Parol ATAYLAB stdin orqali beriladi: buyruq qatorida bo'lsa, u serverning
# jarayonlar ro'yxatida (`ps aux`) ko'rinib turardi.
printf '%s\n' "$ADMIN_PASSWORD" | ssh -i "$SSH_KEY" "$SERVER" \
  "cd /opt/pipookids && docker compose -f docker-compose.prod.yml exec -T backend \
   python -m app.create_tenant_admin --tenant-name '${BRAND}' --email '${ADMIN_EMAIL}' \
   --first-name Admin --last-name '${BRAND}' \
   --inn '${INN}' --license-number '${LICENSE}' --address '${ADDRESS}'"

bold "── Cron sozlanmoqda ──"
# Skriptlar ATAYLAB `/bin/bash` orqali chaqiriladi, to'g'ridan-to'g'ri yo'l bilan emas.
#
# Ilgari bu yerda to'g'ridan-to'g'ri yo'l turardi. backup.sh va monitor.sh git'da
# exec bitsiz saqlanib qolgan edi, rsync ularni serverga 644 qilib ko'chirdi va
# cron "Permission denied" berdi — natijada pipookids.com da 13 kun davomida na
# zaxira olindi, na monitoring ishladi. Buni hech kim sezmadi, chunki
# ogohlantirish yuboradigan narsaning o'zi o'lgan edi.
#
# `bash <yo'l>` exec bitga umuman qaramaydi: bit yana yo'qolsa ham ikkalasi
# ishlayveradi.
ssh -i "$SSH_KEY" "$SERVER" \
  "(crontab -l 2>/dev/null | grep -v pipookids; \
    echo '0 3 * * * /bin/bash /opt/pipookids/deploy/backup.sh >> /var/log/pipookids-backup.log 2>&1'; \
    echo '*/5 * * * * /bin/bash /opt/pipookids/deploy/monitor.sh >> /var/log/pipookids-monitor.log 2>&1') | crontab -"

echo
bold "═══ Tayyor ═══"
echo
echo "  Sayt   : https://${DOMAIN}"
echo "  Bot    : @${BOT_USERNAME}"
echo "  Holat  : \$(curl -s https://${DOMAIN}/api/health 2>/dev/null || echo 'tekshirib ko'\''ring')"
echo
echo "  Mijozga beriladigan ma'lumotlar: ${OUT_DIR}/TOPSHIRISH.md"
echo
echo "  Qolgan bitta ish — Payme kabinetiga webhook manzilini kiriting:"
echo "    https://${DOMAIN}/api/payme/webhook"
echo
