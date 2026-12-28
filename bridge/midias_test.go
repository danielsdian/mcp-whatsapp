// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

package main

import (
	"os"
	"path/filepath"
	"testing"
	"time"

	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/types"
	"google.golang.org/protobuf/proto"
)

func TestExtensaoDe(t *testing.T) {
	for tipo, quer := range map[string]string{
		"image/jpeg":                ".jpg",
		"IMAGE/PNG":                 ".png",
		"video/mp4":                 ".mp4",
		"text/plain; charset=utf-8": ".txt",
		"application/pdf":           ".pdf",
		"application/x-msdownload":  "",
		"image/svg+xml":             "",
		"":                          "",
	} {
		if got := extensaoDe(tipo); got != quer {
			t.Errorf("extensaoDe(%q) = %q, quer %q", tipo, got, quer)
		}
	}
}

func TestMidiaDe(t *testing.T) {
	for nome, msg := range map[string]*waE2E.Message{
		"imagem":        {ImageMessage: &waE2E.ImageMessage{}},
		"vídeo":         {VideoMessage: &waE2E.VideoMessage{}},
		"vídeo redondo": {PtvMessage: &waE2E.VideoMessage{}},
		"documento":     {DocumentMessage: &waE2E.DocumentMessage{}},
	} {
		if midiaDe(msg) == nil {
			t.Errorf("%s: mídia não encontrada", nome)
		}
	}
	if midiaDe(&waE2E.Message{Conversation: proto.String("oi")}) != nil || midiaDe(nil) != nil {
		t.Fatal("texto não é mídia")
	}
}

func TestEnfileirarMidiaRespeitaPrazoTamanhoEFormato(t *testing.T) {
	b := &bridge{midiasDias: 7, filaMidias: make(chan pedidoMidia, 8)}
	foto := func(tipo string, bytes uint64) *waE2E.Message {
		return &waE2E.Message{ImageMessage: &waE2E.ImageMessage{Mimetype: proto.String(tipo), FileLength: proto.Uint64(bytes)}}
	}
	agora := time.Now()
	b.enfileirarMidia(foto("image/jpeg", 1000), "OK", agora)
	b.enfileirarMidia(foto("image/jpeg", 1000), "ANTIGA", agora.Add(-8*24*time.Hour))
	b.enfileirarMidia(foto("image/jpeg", maxMidiaBytes+1), "GRANDE", agora)
	b.enfileirarMidia(foto("application/x-msdownload", 1000), "FORMATO", agora)
	b.enfileirarMidia(foto("image/jpeg", 1000), "../fora", agora)
	b.enfileirarMidia(&waE2E.Message{Conversation: proto.String("oi")}, "TEXTO", agora)
	if len(b.filaMidias) != 1 {
		t.Fatalf("fila com %d itens", len(b.filaMidias))
	}
	if p := <-b.filaMidias; p.id != "OK" || p.extensao != ".jpg" {
		t.Fatalf("pedido incorreto: %+v", p)
	}
	desligado := &bridge{}
	desligado.enfileirarMidia(foto("image/jpeg", 1000), "X", agora) // sem -midias: não pode travar
}

func TestLimparMidias(t *testing.T) {
	dir := t.TempDir()
	b := &bridge{midiasDir: dir, midiasDias: 30}
	agora := time.Now()
	velho, novo := filepath.Join(dir, "VELHO.pdf"), filepath.Join(dir, "NOVO.jpg")
	if err := gravarArquivo(velho, []byte("x"), agora.Add(-31*24*time.Hour)); err != nil {
		t.Fatal(err)
	}
	if err := gravarArquivo(novo, []byte("y"), agora.Add(-time.Hour)); err != nil {
		t.Fatal(err)
	}
	b.limparMidias(agora)
	if _, err := os.Stat(velho); err == nil {
		t.Fatal("arquivo velho não foi apagado")
	}
	if _, err := os.Stat(novo); err != nil {
		t.Fatal("arquivo novo foi apagado")
	}
}

func TestMidiaDeVisualizacaoUnicaNaoEBaixada(t *testing.T) {
	b := ponteDeTeste(t, opcoes{})
	b.midiasDias, b.filaMidias = 7, make(chan pedidoMidia, 2)
	pessoa := types.NewJID("5511900000001", types.DefaultUserServer)
	foto := &waE2E.Message{ImageMessage: &waE2E.ImageMessage{Mimetype: proto.String("image/jpeg")}}
	unica := mensagem(pessoa, "UNICA", "Cliente", false, foto)
	unica.IsViewOnce = true
	b.handle(unica)
	b.handle(mensagem(pessoa, "COMUM", "Cliente", false, foto))
	if len(b.filaMidias) != 1 || (<-b.filaMidias).id != "COMUM" {
		t.Fatal("só a foto comum deveria ser baixada")
	}
}
