// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"testing"

	"go.mau.fi/whatsmeow/proto/waE2E"
	"google.golang.org/protobuf/proto"
)

// FuzzDescribe garante que mensagens arbitrárias vindas do WhatsApp (protobuf malformado,
// aninhamentos inesperados) nunca derrubam a ponte e sempre geram um tipo conhecido.
// Rodar: go test -run '^$' -fuzz FuzzDescribe -fuzztime 30s
func FuzzDescribe(f *testing.F) {
	seeds := []*waE2E.Message{
		{Conversation: proto.String("oi")},
		{ExtendedTextMessage: &waE2E.ExtendedTextMessage{Text: proto.String("link")}},
		{EphemeralMessage: &waE2E.FutureProofMessage{Message: &waE2E.Message{Conversation: proto.String("x")}}},
		{DocumentMessage: &waE2E.DocumentMessage{FileName: proto.String("a.pdf")}},
	}
	for _, s := range seeds {
		b, err := proto.Marshal(s)
		if err != nil {
			f.Fatal(err)
		}
		f.Add(b)
	}
	known := map[string]bool{"": true, "texto": true, "imagem": true, "vídeo": true, "áudio": true,
		"documento": true, "localização": true, "contato": true, "figurinha": true}
	f.Fuzz(func(t *testing.T, data []byte) {
		msg := &waE2E.Message{}
		if err := proto.Unmarshal(data, msg); err != nil {
			return
		}
		kind, text := describe(msg)
		if !known[kind] {
			t.Fatalf("tipo inesperado %q", kind)
		}
		if kind == "" && text != "" {
			t.Fatalf("texto sem tipo: %q", text)
		}
	})
}
