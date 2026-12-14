// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"os"
	"path/filepath"
	"testing"
	"time"

	"go.mau.fi/whatsmeow/proto/waE2E"
	"google.golang.org/protobuf/proto"
)

func TestAudioDe(t *testing.T) {
	a := &waE2E.AudioMessage{Seconds: proto.Uint32(5)}
	if audioDe(&waE2E.Message{AudioMessage: a}) != a {
		t.Fatal("áudio direto não encontrado")
	}
	temp := &waE2E.Message{EphemeralMessage: &waE2E.FutureProofMessage{Message: &waE2E.Message{AudioMessage: a}}}
	if audioDe(temp) != a {
		t.Fatal("áudio de mensagem temporária não encontrado")
	}
	if audioDe(&waE2E.Message{Conversation: proto.String("oi")}) != nil || audioDe(nil) != nil {
		t.Fatal("texto não é áudio")
	}
}

func TestCaminhoAudioRecusaIDsPerigosos(t *testing.T) {
	if got := caminhoAudio("/d", "3EB0ABC123"); got != filepath.Join("/d", "3EB0ABC123.ogg") {
		t.Fatalf("caminho = %q", got)
	}
	for _, id := range []string{"", "../x", "a/b", "a.b", "a b"} {
		if caminhoAudio("/d", id) != "" {
			t.Errorf("ID %q deveria ser recusado", id)
		}
	}
}

func TestGravarELimparAudios(t *testing.T) {
	dir := t.TempDir()
	b := &bridge{audiosDir: dir, audiosDias: 30}
	agora := time.Now()
	velho, novo := filepath.Join(dir, "VELHO.ogg"), filepath.Join(dir, "NOVO.ogg")
	if err := gravarAudio(velho, []byte("x"), agora.Add(-31*24*time.Hour)); err != nil {
		t.Fatal(err)
	}
	if err := gravarAudio(novo, []byte("y"), agora.Add(-time.Hour)); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(novo + ".tmp"); err == nil {
		t.Fatal("temporário ficou para trás")
	}
	b.limparAudios(agora)
	if _, err := os.Stat(velho); err == nil {
		t.Fatal("áudio velho não foi apagado")
	}
	if _, err := os.Stat(novo); err != nil {
		t.Fatal("áudio novo foi apagado")
	}
}

func TestEnfileirarAudioRespeitaPrazoETamanho(t *testing.T) {
	b := &bridge{audiosDias: 7, filaAudios: make(chan pedidoAudio, 3)}
	msg := func(bytes uint64) *waE2E.Message {
		return &waE2E.Message{AudioMessage: &waE2E.AudioMessage{FileLength: proto.Uint64(bytes)}}
	}
	b.enfileirarAudio(msg(1000), "5511900000001@s.whatsapp.net", "OK", time.Now())
	b.enfileirarAudio(msg(1000), "5511900000001@s.whatsapp.net", "ANTIGO", time.Now().Add(-8*24*time.Hour))
	b.enfileirarAudio(msg(maxAudioBytes+1), "5511900000001@s.whatsapp.net", "GRANDE", time.Now())
	b.enfileirarAudio(&waE2E.Message{Conversation: proto.String("oi")}, "5511900000001@s.whatsapp.net", "TEXTO", time.Now())
	if len(b.filaAudios) != 1 || (<-b.filaAudios).id != "OK" {
		t.Fatal("só o áudio recente e pequeno deveria entrar na fila")
	}
	desligado := &bridge{}
	desligado.enfileirarAudio(msg(1000), "5511900000001@s.whatsapp.net", "X", time.Now()) // sem -audios: não pode travar nem entrar em pânico
}
