#!/bin/bash
set -euo pipefail

PROJECT_DIR="/opt/pipookids"
STATE_FILE="${PROJECT_DIR}/.monitor_state"

# Har bog'cha o'z domenida ishlaydi, shuning uchun manzil backend/.env dagi
# FRONTEND_BASE_URL dan olinadi — skriptni har mijoz uchun tahrirlash shart emas.
BASE_URL=$(grep -E '^FRONTEND_BASE_URL=' "${PROJECT_DIR}/backend/.env" 2>/dev/null | cut -d= -f2- | tr -d '"' | sed 's:/*$::')
HEALTH_URL="${BASE_URL:-https://pipookids.com}/api/health"

BOT_TOKEN=$(grep -E '^TELEGRAM_BOT_TOKEN=' "${PROJECT_DIR}/backend/.env" | cut -d= -f2-)
CHAT_ID=$(grep -E '^ADMIN_ALERT_CHAT_ID=' "${PROJECT_DIR}/backend/.env" | cut -d= -f2-)

send_alert() {
  if [ -z "$BOT_TOKEN" ] || [ -z "$CHAT_ID" ]; then
    return
  fi
  curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${CHAT_ID}" \
    --data-urlencode "text=$1" > /dev/null
}

prev_state=$(cat "$STATE_FILE" 2>/dev/null || echo "unknown")

cd "$PROJECT_DIR"

# Uchala signalni bir yo'la o'qiydi va `current_state` ni qo'yadi.
# Funksiyaga o'ralganining sababi quyida — uni ikki marta chaqirish kerak.
run_checks() {
  health_ok=false
  if curl -sf --max-time 10 "$HEALTH_URL" > /dev/null 2>&1; then
    health_ok=true
  fi

  down_containers=$(docker compose -f docker-compose.prod.yml ps --format json 2>/dev/null | python3 -c "
import sys, json
down = []
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    c = json.loads(line)
    if c.get('State') != 'running':
        down.append(c.get('Service', c.get('Name', '?')))
print(','.join(down))
")

  # Bot webhook rejimida ishlaganda yangi jimgina buzilish yo'li paydo bo'ladi:
  # konteyner tirik, lekin Telegram yangilanishlarni yetkaza olmayapti (nginx
  # sozlamasi, sertifikat yoki mos kelmagan sir). Buni konteyner holati
  # ko'rsatmaydi — shuning uchun botning o'z sog'liq manzili tekshiriladi.
  # Polling rejimida bu manzil yo'q va tekshiruv o'tkazib yuboriladi.
  bot_ok=true
  if grep -q '^TELEGRAM_WEBHOOK_SECRET=.' "${PROJECT_DIR}/backend/.env" 2>/dev/null; then
    if ! curl -sf --max-time 5 http://127.0.0.1:8081/healthz > /dev/null 2>&1; then
      bot_ok=false
    fi
  fi

  if [ "$health_ok" = true ] && [ "$bot_ok" = true ] && [ -z "$down_containers" ]; then
    current_state="ok"
  else
    current_state="down"
  fi
}

# Yomon xabar bir marta ko'rgandan keyin YUBORILMAYDI — avval qayta tekshiriladi.
#
# Deploy paytida konteynerlar qayta ko'tariladi va bir necha soniya javob
# bermay turadi. Bu skript har 2 daqiqada yurgani uchun ertami-kechmi o'sha
# oynaga tushadi va "🔴 server muammosi" yuboradi, orqasidan esa "✅ tiklandi".
# Kod umuman o'zgarmagan bo'lsa ham, har deployda shu takrorlanardi.
#
# Zarari xabarning o'zida emas: bir necha marta yolg'on qichqirilgach, qizil
# xabarga qaralmay qo'yiladi — va haqiqiy uzilish o'sha e'tiborsizlik ichida
# ko'rinmay ketadi.
#
# Kutish ataylab qayta ishga tushish vaqtidan uzunroq. Haqiqiy uzilish bundan
# qisqa bo'lmaydi, ya'ni xabar berish kechikadi (bir marta, yarim daqiqaga),
# lekin yo'qolmaydi.
RECHECK_DELAY=30

run_checks
if [ "$current_state" = "down" ]; then
  sleep "$RECHECK_DELAY"
  run_checks
fi

if [ "$current_state" != "$prev_state" ]; then
  if [ "$current_state" = "down" ]; then
    reason=""
    if [ "$health_ok" = false ]; then
      reason="Health endpoint javob bermayapti. "
    fi
    if [ "$bot_ok" = false ]; then
      reason="${reason}Telegram bot yangilanishlarni qabul qilmayapti. "
    fi
    if [ -n "$down_containers" ]; then
      reason="${reason}To'xtagan konteynerlar: ${down_containers}."
    fi
    send_alert $'\xF0\x9F\x94\xB4 PipooKids server muammosi!\n'"$reason"
  else
    send_alert $'\xE2\x9C\x85 PipooKids server tiklandi, hammasi normal ishlamoqda.'
  fi
  echo "$current_state" > "$STATE_FILE"
fi

# --- Hetzner to'lovi haqida oylik eslatma ---------------------------------
#
# Server to'lovi jimgina o'tkazib yuboriladigan narsa: Hetzner faktura haqida
# emailga yozadi, email o'qilmasa esa server avval bloklanadi, keyin o'chiriladi.
# Bog'cha uchun bu ishning to'xtashi degani, sababi esa hech qayerda ko'rinmaydi.
#
# Shuning uchun eslatma xatolar keladigan joyga — Telegramga yuboriladi.
# Alohida cron yozuv KERAK EMAS: bu skript baribir har 2 daqiqada yuradi,
# holat fayli esa oyiga bir martadan ko'p yuborilmasligini ta'minlaydi.
#
# Vaqt Toshkent bo'yicha olinadi (server UTC da yuradi) va soat 9 dan keyin
# yuboriladi — aks holda xabar oyning 1-kuni yarim tunda kelardi.
#
# `BILLING_DAY` — eng erta qaysi kundan boshlab, aniq sana emas. Shart oyiga
# bir marta bajariladi: server 1-kuni o'chiq turgan bo'lsa, eslatma yo'qolib
# ketmaydi va keyingi yurishda keladi.
BILLING_STATE_FILE="${PROJECT_DIR}/.monitor_billing_state"
BILLING_DAY=1
BILLING_HOUR=9

local_day=$(TZ=Asia/Tashkent date +%-d)
local_hour=$(TZ=Asia/Tashkent date +%-H)
local_month=$(TZ=Asia/Tashkent date +%Y-%m)
prev_billing=$(cat "$BILLING_STATE_FILE" 2>/dev/null || echo "")

# FORCE_BILLING_REMINDER=1 — sinash uchun: sanaga qaramay bir marta yuboradi.
if [ "${FORCE_BILLING_REMINDER:-0}" = "1" ] ||
   { [ "$local_day" -ge "$BILLING_DAY" ] && [ "$local_hour" -ge "$BILLING_HOUR" ] &&
     [ "$local_month" != "$prev_billing" ]; }; then
  send_alert "💳 Hetzner server to'lovi — ${local_month}

Yangi faktura chiqqan bo'lishi kerak. Tekshiring:
accounts.hetzner.com → Billing

Kartangizning amal qilish muddati o'tmaganiga ham qarab qo'ying — eng ko'p uchraydigan sabab shu.

To'lanmasa Hetzner avval eslatma yuboradi, keyin serverni bloklaydi (sayt o'chadi, ma'lumot saqlanadi), uzoq to'lanmasa o'chiradi.

Zaxira har kuni 03:00 da shu chatga shifrlangan holda kelib turadi — eng yomon holatda ham ma'lumot sizda."
  echo "$local_month" > "$BILLING_STATE_FILE"
fi

# Disk to'lib qolsa Postgres yozishni to'xtatadi va hamma narsa qulaydi. Docker
# build keshi bir marta 45 GB gacha o'sib, shu holatga yaqinlashtirgan edi —
# shuning uchun disk alohida kuzatiladi.
DISK_STATE_FILE="${PROJECT_DIR}/.monitor_disk_state"
DISK_ALERT_PERCENT=80

disk_percent=$(df / | awk 'NR==2 {gsub("%","",$5); print $5}')
prev_disk=$(cat "$DISK_STATE_FILE" 2>/dev/null || echo "ok")

if [ "$disk_percent" -ge "$DISK_ALERT_PERCENT" ]; then
  disk_state="full"
else
  disk_state="ok"
fi

if [ "$disk_state" != "$prev_disk" ]; then
  if [ "$disk_state" = "full" ]; then
    free_space=$(df -h / | awk 'NR==2 {print $4}')
    send_alert "⚠️ PipooKids: disk ${disk_percent}% to'ldi (bo'sh: ${free_space}). Tozalash: docker builder prune -f"
  else
    send_alert "✅ PipooKids: disk bo'shatildi (${disk_percent}%)."
  fi
  echo "$disk_state" > "$DISK_STATE_FILE"
fi
