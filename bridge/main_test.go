// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"os"
	"path/filepath"
	"regexp"
	"testing"

	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/types"
	"google.golang.org/protobuf/proto"
)

func TestDescribe(t *testing.T) {
	cases := []struct {
		name       string
		msg        *waE2E.Message
		kind, text string
	}{
		{"nil", nil, "", ""},
		{"texto", &waE2E.Message{Conversation: proto.String("oi")}, "texto", "oi"},
		{"estendido", &waE2E.Message{ExtendedTextMessage: &waE2E.ExtendedTextMessage{Text: proto.String("link")}}, "texto", "link"},
		{"imagem", &waE2E.Message{ImageMessage: &waE2E.ImageMessage{Caption: proto.String("foto")}}, "imagem", "foto"},
		{"audio", &waE2E.Message{AudioMessage: &waE2E.AudioMessage{}}, "áudio", "[mensagem de voz, não transcrita]"},
		{"temporaria", &waE2E.Message{EphemeralMessage: &waE2E.FutureProofMessage{Message: &waE2E.Message{Conversation: proto.String("x")}}}, "texto", "x"},
	}
	for _, c := range cases {
		k, txt := describe(c.msg)
		if k != c.kind || txt != c.text {
			t.Errorf("%s: describe = (%q, %q), quer (%q, %q)", c.name, k, txt, c.kind, c.text)
		}
	}
}

func TestChatAllowed(t *testing.T) {
	b := &bridge{ignored: map[string]bool{"5511900000009": true}}
	pessoa := types.NewJID("5511900000001", types.DefaultUserServer)
	ignorado := types.NewJID("5511900000009", types.DefaultUserServer)
	grupo := types.NewJID("123456789", types.GroupServer)
	canal := types.NewJID("123", types.NewsletterServer)
	if !b.chatAllowed(pessoa) || b.chatAllowed(ignorado) || b.chatAllowed(grupo) || b.chatAllowed(canal) {
		t.Fatal("filtro de conversas incorreto sem -grupos")
	}
	b.grupos = true
	if !b.chatAllowed(grupo) || b.chatAllowed(types.StatusBroadcastJID) {
		t.Fatal("filtro de conversas incorreto com -grupos")
	}
}

// A ponte é somente leitura: nenhum arquivo Go pode chamar envio, leitura confirmada ou presença.
func TestSemChamadasDeEnvio(t *testing.T) {
	proibido := regexp.MustCompile(`\.(SendMessage|MarkRead|SendPresence|SendChatPresence|RevokeMessage|SendReaction)\(`)
	arquivos, _ := filepath.Glob("*.go")
	for _, f := range arquivos {
		if f == "main_test.go" {
			continue
		}
		fonte, err := os.ReadFile(f)
		if err != nil {
			t.Fatal(err)
		}
		if loc := proibido.FindIndex(fonte); loc != nil {
			t.Errorf("%s contém chamada proibida: %s", f, fonte[loc[0]:loc[1]])
		}
	}
}
