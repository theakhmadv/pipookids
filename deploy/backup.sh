#!/bin/bash
set -euo pipefail

PROJECT_DIR="/opt/pipookids"
BACKUP_DIR="${PROJECT_DIR}/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/pipookids_${TIMESTAMP}.sql.gz"
RETENTION_DAYS=14
MAX_TELEGRAM_BYTES=45000000

BOT_TOKEN=$(grep -E '^TELEGRAM_BOT_TOKEN=' "${PROJECT_DIR}/backend/.env" | cut -d= -f2-)
CHAT_ID=$(grep -E '^ADMIN_ALERT_CHAT_ID=' "${PROJECT_DIR}/backend/.env" | cut -d= -f2-)
POSTGRES_PASSWORD=$(grep -E '^POSTGRES_PASSWORD=' "${PROJECT_DIR}/.env" | cut -d= -f2-)

send_alert() {
  if [ -z "$BOT_TOKEN" ] || [ -z "$CHAT_ID" ]; then
    return
  fi
  curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${CHAT_ID}" \
    --data-urlencode "text=$1" > /dev/null
}

send_document() {
  if [ -z "$BOT_TOKEN" ] || [ -z "$CHAT_ID" ]; then
    return
  fi
  curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendDocument" \
    -F "chat_id=${CHAT_ID}" \
    -F "document=@${1}" \
    -F "caption=${2}" > /dev/null
}

mkdir -p "$BACKUP_DIR"
cd "$PROJECT_DIR"

if docker compose -f docker-compose.prod.yml exec -T -e PGPASSWORD="$POSTGRES_PASSWORD" postgres \
    pg_dump -U pipookids -d pipookids | gzip > "$BACKUP_FILE"; then

  size_human=$(du -h "$BACKUP_FILE" | cut -f1)
  size_bytes=$(stat -c%s "$BACKUP_FILE")

  if [ "$size_bytes" -lt "$MAX_TELEGRAM_BYTES" ]; then
    send_document "$BACKUP_FILE" "📦 PipooKids DB zaxirasi — ${TIMESTAMP} (${size_human})"
  else
    send_alert "⚠️ PipooKids zaxirasi juda katta (${size_human}), Telegram orqali yuborilmadi. Serverda saqlanmoqda: ${BACKUP_FILE}"
  fi

  find "$BACKUP_DIR" -name 'pipookids_*.sql.gz' -mtime +${RETENTION_DAYS} -delete
else
  send_alert "🔴 PipooKids bazasini zaxiralashda XATOLIK — ${TIMESTAMP}"
  exit 1
fi
