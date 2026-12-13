#!/usr/bin/env bash
# Backup diário (14 cópias) e retenção de 24 meses, para cada conta.
set -euo pipefail
RETENCAO_MESES=24
for DB in /srv/whatsapp/*/messages.db; do
  [[ -f "$DB" ]] || continue
  DIR=$(dirname "$DB"); DEST="$DIR/backups"
  mkdir -p -m 700 "$DEST"
  sqlite3 -cmd ".timeout 15000" "$DB" "DELETE FROM messages WHERE timestamp < strftime('%s','now','-${RETENCAO_MESES} months');"
  sqlite3 -cmd ".timeout 15000" "$DB" "DELETE FROM chats WHERE jid NOT IN (SELECT DISTINCT chat_jid FROM messages);"
  sqlite3 -cmd ".timeout 15000" "$DB" ".backup '$DEST/messages-$(date +%F).db'"
  gzip -f "$DEST/messages-$(date +%F).db"
  find "$DEST" -name 'messages-*.db.gz' -mtime +14 -delete
done
