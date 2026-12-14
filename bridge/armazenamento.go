// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"time"

	"go.mau.fi/whatsmeow/types"
)

const schema = `
CREATE TABLE IF NOT EXISTS chats (
	jid          TEXT PRIMARY KEY,
	name         TEXT,
	last_message INTEGER
);
CREATE TABLE IF NOT EXISTS messages (
	id         TEXT NOT NULL,
	chat_jid   TEXT NOT NULL,
	sender     TEXT,
	from_me    INTEGER NOT NULL,
	timestamp  INTEGER NOT NULL,
	kind       TEXT NOT NULL,
	text       TEXT,
	PRIMARY KEY (chat_jid, id)
);
CREATE INDEX IF NOT EXISTS idx_messages_chat_ts ON messages(chat_jid, timestamp);
CREATE INDEX IF NOT EXISTS idx_messages_ts ON messages(timestamp);
-- Transcrição das mensagens de voz (opção -transcricao). Tabela à parte: chats e messages não mudam.
CREATE TABLE IF NOT EXISTS transcricoes (
	chat_jid TEXT NOT NULL,
	id       TEXT NOT NULL,
	texto    TEXT NOT NULL,
	PRIMARY KEY (chat_jid, id)
);
`

func (b *bridge) store(chat types.JID, id, sender string, fromMe bool, ts time.Time, kind, text, name string) {
	_, err := b.db.Exec(`INSERT OR IGNORE INTO messages (id, chat_jid, sender, from_me, timestamp, kind, text)
		VALUES (?, ?, ?, ?, ?, ?, ?)`, id, chat.String(), sender, fromMe, ts.Unix(), kind, text)
	if err != nil {
		b.log.Warnf("gravando mensagem: %v", err)
		return
	}
	_, err = b.db.Exec(`INSERT INTO chats (jid, name, last_message) VALUES (?, ?, ?)
		ON CONFLICT(jid) DO UPDATE SET
			name = COALESCE(NULLIF(excluded.name, ''), chats.name),
			last_message = MAX(COALESCE(chats.last_message, 0), excluded.last_message)`,
		chat.String(), name, ts.Unix())
	if err != nil {
		b.log.Warnf("gravando conversa: %v", err)
	}
}
