#!/bin/bash
# Mac'dan mijoz serveriga deploy qiladi.
#
# Har bog'cha o'z serverida, o'z domenida va o'z Payme hisobida ishlaydi.
# Har biri uchun deploy/targets/ ichida bitta sozlama fayli bo'ladi.
#
# Ishga tushirish (loyiha papkasidan):
#   ./deploy/push.sh                    — standart mijoz (pipookids)
#   ./deploy/push.sh bogcha-a           — nomlangan mijoz
#   ./deploy/push.sh bogcha-a --dry-run — tegmasdan nima o'zgarishini ko'rsatadi
#
# Server git repozitoriysi EMAS — kod shu skript orqali nusxalanadi.
# Repo yopiq bo'lgani uchun server GitHub'dan o'zi torta olmaydi.

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

TARGET="pipookids"
DRY_RUN=false
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=true ;;
    *) TARGET="$arg" ;;
  esac
done

TARGET_FILE="${PROJECT_DIR}/deploy/targets/${TARGET}.conf"
if [ ! -f "$TARGET_FILE" ]; then
  echo "🔴 Sozlama fayli topilmadi: $TARGET_FILE"
  echo
  echo "Yangi mijoz qo'shish uchun nusxa oling:"
  echo "  cp deploy/targets/example.conf deploy/targets/${TARGET}.conf"
  echo "  # so'ng SERVER, DOMAIN va SSH_KEY ni to'ldiring"
  exit 1
fi

# SERVER, DOMAIN, SSH_KEY, REMOTE_DIR shu yerdan keladi
# shellcheck source=/dev/null
source "$TARGET_FILE"

: "${SERVER:?SERVER sozlama faylida ko'rsatilmagan}"
: "${DOMAIN:?DOMAIN sozlama faylida ko'rsatilmagan}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/pipookids_hetzner}"
REMOTE_DIR="${REMOTE_DIR:-/opt/pipookids}"
HEALTH_URL="https://${DOMAIN}/api/health"
COMPOSE="docker compose -f docker-compose.prod.yml"

echo "▶ Mijoz: ${TARGET}  (${DOMAIN})"

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

# Serverdagi sirlar va zaxiralar hech qachon ustidan yozilmasligi kerak.
EXCLUDES=(
  --exclude='.git/'
  --exclude='.env'
  --exclude='backend/.env'
  --exclude='backups/'
  --exclude='node_modules/'
  --exclude='.next/'
  --exclude='__pycache__/'
  --exclude='*.pyc'
  --exclude='.venv/'
  --exclude='.pytest_cache/'
  --exclude='.DS_Store'
  --exclude='tsconfig.tsbuildinfo'
  # monitor.sh serverning oxirgi holatini shu fayllarda saqlaydi. `--delete`
  # ularni har deployda o'chirib yuborardi va keyingi tekshiruv holatni
  # "unknown → ok" o'zgarishi deb ko'rib, Telegramga har safar keraksiz
  # "✅ server tiklandi" xabarini yuborardi.
  --exclude='.monitor_state'
  --exclude='.monitor_disk_state'
  # Uchinchisi keyinroq qo'shilgan va bu ro'yxatga tushmay qolgan edi. U
  # to'lov eslatmasi qaysi OYDA yuborilganini saqlaydi, ya'ni o'chgani
  # bilinmaydi ham: keyingi tekshiruv oyni "hali yuborilmagan" deb ko'rib,
  # xuddi shu xabarni ikkinchi marta yuboradi.
  --exclude='.monitor_billing_state'
  # Lokal muharrir sozlamalari serverda hech narsaga kerak emas.
  --exclude='.claude/'
)

if [ "$DRY_RUN" = true ]; then
  echo "▶ Quruq yurish — hech narsa o'zgartirilmaydi"
  rsync -az --dry-run --delete --itemize-changes "${EXCLUDES[@]}" \
    -e "ssh -i $SSH_KEY" ./ "${SERVER}:${REMOTE_DIR}/"
  exit 0
fi

# Commit qilinmagan o'zgarishlar bilan deploy qilish — keyinchalik serverda
# nima turganini aniqlashni qiyinlashtiradi.
if [ -n "$(git status --porcelain)" ]; then
  echo "⚠️  Commit qilinmagan o'zgarishlar bor:"
  git status --short
  read -r -p "Shunday deploy qilinsinmi? [y/N] " answer
  [ "$answer" = "y" ] || { echo "Bekor qilindi."; exit 1; }
fi

echo "▶ Kod yuborilmoqda..."
rsync -az --delete "${EXCLUDES[@]}" -e "ssh -i $SSH_KEY" ./ "${SERVER}:${REMOTE_DIR}/"

echo "▶ Konteynerlar qayta qurilmoqda..."
ssh -i "$SSH_KEY" "$SERVER" "cd $REMOTE_DIR && $COMPOSE up -d --build"

# Har bir --build Docker build keshiga bir necha GB qo'shadi va u o'zi
# tozalanmaydi. Bir marta 45 GB gacha o'sib, diskni to'ldirishiga oz qolgan edi.
# Oxirgi 5 GB saqlanadi — keyingi build tezroq bo'lishi uchun.
echo "▶ Build keshi tozalanmoqda..."
ssh -i "$SSH_KEY" "$SERVER" "docker builder prune -f --keep-storage 5GB >/dev/null 2>&1 || docker builder prune -f >/dev/null; df -h / | awk 'NR==2 {print \"   Disk: \" \$3 \" band, \" \$4 \" bo\047sh (\" \$5 \")\"}'"

echo "▶ Sog'liq tekshirilmoqda..."
for _ in $(seq 1 30); do
  if response=$(curl -sf --max-time 5 "$HEALTH_URL" 2>/dev/null); then
    echo "✅ Deploy tugadi: $response"
    exit 0
  fi
  sleep 3
done

echo "🔴 Health endpoint javob bermadi. Loglar:"
ssh -i "$SSH_KEY" "$SERVER" "cd $REMOTE_DIR && $COMPOSE logs backend --tail 40"
exit 1
