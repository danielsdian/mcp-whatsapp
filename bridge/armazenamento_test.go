// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"database/sql"
	"path/filepath"
	"testing"
	"time"

	"go.mau.fi/whatsmeow/types"
	waLog "go.mau.fi/whatsmeow/util/log"
	_ "modernc.org/sqlite"
)

func novaPonte(t *testing.T) *bridge {
	t.Helper()
	db, err := sql.Open("sqlite", "file:"+filepath.Join(t.TempDir(), "messages.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { db.Close() })
	if _, err := db.Exec(schema); err != nil {
		t.Fatal(err)
	}
	return &bridge{db: db, log: waLog.Noop, ignored: map[string]bool{}, nomesGrupo: map[string]string{}}
}

func TestStoreGravaEEhIdempotente(t *testing.T) {
	b := novaPonte(t)
	chat := types.NewJID("5511900000001", types.DefaultUserServer)
	ts := time.Unix(1_700_000_000, 0)
	b.store(chat, "m1", "contato", false, ts, "texto", "olá", "Fulano")
	b.store(chat, "m1", "contato", false, ts, "texto", "olá (repetida)", "Fulano")

	var n int
	var texto string
	if err := b.db.QueryRow("SELECT COUNT(*), MIN(text) FROM messages").Scan(&n, &texto); err != nil {
		t.Fatal(err)
	}
	if n != 1 || texto != "olá" {
		t.Fatalf("mensagem repetida deveria ser ignorada: n=%d texto=%q", n, texto)
	}
}

func TestStoreNomeEUltimaMensagem(t *testing.T) {
	b := novaPonte(t)
	chat := types.NewJID("5511900000001", types.DefaultUserServer)
	b.store(chat, "m1", "contato", false, time.Unix(2000, 0), "texto", "a", "Fulano")
	// Mensagem mais antiga e sem nome: não apaga o nome nem recua a data da última mensagem.
	b.store(chat, "m0", "contato", false, time.Unix(1000, 0), "texto", "b", "")

	var nome string
	var ultima int64
	if err := b.db.QueryRow("SELECT name, last_message FROM chats WHERE jid = ?", chat.String()).Scan(&nome, &ultima); err != nil {
		t.Fatal(err)
	}
	if nome != "Fulano" || ultima != 2000 {
		t.Fatalf("nome=%q ultima=%d, quer Fulano e 2000", nome, ultima)
	}
}

func TestStoreMarcaMensagemEnviadaPorMim(t *testing.T) {
	b := novaPonte(t)
	chat := types.NewJID("5511900000001", types.DefaultUserServer)
	b.store(chat, "m1", "Imobiliaria", true, time.Unix(1, 0), "texto", "x", "")
	var deMim int
	if err := b.db.QueryRow("SELECT from_me FROM messages WHERE id = 'm1'").Scan(&deMim); err != nil {
		t.Fatal(err)
	}
	if deMim != 1 {
		t.Fatalf("from_me = %d, quer 1", deMim)
	}
}

func TestEsquemaTemColunasQueOMCPLe(t *testing.T) {
	b := novaPonte(t)
	for tabela, colunas := range map[string][]string{
		"chats":    {"jid", "name", "last_message"},
		"messages": {"id", "chat_jid", "sender", "from_me", "timestamp", "kind", "text"},
	} {
		for _, c := range colunas {
			if _, err := b.db.Exec("SELECT " + c + " FROM " + tabela + " LIMIT 1"); err != nil {
				t.Errorf("%s.%s ausente: %v", tabela, c, err)
			}
		}
	}
}
