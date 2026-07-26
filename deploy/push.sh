#!/bin/bash
# Mac'dan production serverga deploy qiladi.
#
# Ishga tushirish (loyiha papkasidan):
#   ./deploy/push.sh              — yuboradi va qayta quradi
#   ./deploy/push.sh --dry-run    — faqat nima o'zgarishini ko'rsatadi, tegmaydi
#
# Server /opt/pipookids git repozitoriysi EMAS — kod shu skript orqali
# nusxalanadi. Repo yopiq bo'lgani uchun server GitHub'dan o'zi torta olmaydi.

set -euo pipefail

SERVER="root@167.233.208.193"
SSH_KEY="$HOME/.ssh/pipookids_hetzner"
REMOTE_DIR="/opt/pipookids"
COMPOSE="docker compose -f docker-compose.prod.yml"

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
)

if [ "${1:-}" = "--dry-run" ]; then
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
  if response=$(curl -sf --max-time 5 https://pipookids.com/api/health 2>/dev/null); then
    echo "✅ Deploy tugadi: $response"
    exit 0
  fi
  sleep 3
done

echo "🔴 Health endpoint javob bermadi. Loglar:"
ssh -i "$SSH_KEY" "$SERVER" "cd $REMOTE_DIR && $COMPOSE logs backend --tail 40"
exit 1
