#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
# Backup diário (14 cópias) e retenção de 24 meses, para cada conta.
# WA_DADOS aponta para a pasta com uma subpasta por conta (padrão /srv/whatsapp).
set -euo pipefail
RETENCAO_MESES=${RETENCAO_MESES:-24}
WA_DADOS=${WA_DADOS:-/srv/whatsapp}
for DB in "$WA_DADOS"/*/messages.db; do
  [[ -f "$DB" ]] || continue
  DIR=$(dirname "$DB"); DEST="$DIR/backups"
  mkdir -p -m 700 "$DEST"
  sqlite3 -cmd ".timeout 15000" "$DB" "DELETE FROM messages WHERE timestamp < strftime('%s','now','-${RETENCAO_MESES} months');"
  sqlite3 -cmd ".timeout 15000" "$DB" "DELETE FROM chats WHERE jid NOT IN (SELECT DISTINCT chat_jid FROM messages);"
  sqlite3 -cmd ".timeout 15000" "$DB" "DELETE FROM transcricoes WHERE NOT EXISTS (SELECT 1 FROM messages m WHERE m.chat_jid = transcricoes.chat_jid AND m.id = transcricoes.id);" 2>/dev/null || true
  sqlite3 -cmd ".timeout 15000" "$DB" ".backup '$DEST/messages-$(date +%F).db'"
  gzip -f "$DEST/messages-$(date +%F).db"
  find "$DEST" -name 'messages-*.db.gz' -mtime +14 -delete
done
