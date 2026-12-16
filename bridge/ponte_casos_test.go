// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"time"

	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/proto/waHistorySync"
	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
	"google.golang.org/protobuf/proto"
)

func TestStoreSegueQuandoAConversaNaoGrava(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	if _, err := b.db.Exec(`DROP TABLE chats`); err != nil {
		t.Fatal(err)
	}
	b.store(types.NewJID("5511900000001", types.DefaultUserServer), "M1", "contato", false, time.Now(), "texto", "oi", "Fulano")
	if n := contar(t, b, `SELECT COUNT(*) FROM messages`); n != 1 {
		t.Fatalf("a mensagem deveria ter sido gravada mesmo sem a conversa, há %d", n)
	}
}

func TestAudioDeVisualizacaoUnica(t *testing.T) {
	audio := &waE2E.AudioMessage{Seconds: proto.Uint32(3)}
	m := &waE2E.Message{ViewOnceMessage: &waE2E.FutureProofMessage{Message: &waE2E.Message{AudioMessage: audio}}}
	if audioDe(m) != audio {
		t.Fatal("o áudio de visualização única deveria ser encontrado")
	}
}

func TestIniciarAudiosFalhaQuandoAPastaEhArquivo(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	arquivo := filepath.Join(t.TempDir(), "arquivo")
	if err := os.WriteFile(arquivo, nil, 0o640); err != nil {
		t.Fatal(err)
	}
	if err := b.iniciarAudios(filepath.Join(arquivo, "audios"), 7); err == nil {
		t.Fatal("deveria falhar ao criar a pasta dentro de um arquivo")
	}
}

func TestEnfileirarAudioComFilaCheiaNaoTrava(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	b.audiosDias = 7
	b.filaAudios = make(chan pedidoAudio) // sem leitor: a fila está sempre cheia
	m := &waE2E.Message{AudioMessage: &waE2E.AudioMessage{FileLength: proto.Uint64(10)}}
	b.enfileirarAudio(m, "5511900000001@s.whatsapp.net", "A1", time.Now()) // não pode bloquear
}

func TestBaixarAudioQueFalhaNoDownloadNaoGrava(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	b.audiosDir = t.TempDir()
	b.baixarAudio(pedidoAudio{chat: "5511900000001@s.whatsapp.net", id: "A1", ts: time.Now(), audio: &waE2E.AudioMessage{}})
	if _, err := os.Stat(caminhoAudio(b.audiosDir, "A1")); !os.IsNotExist(err) {
		t.Fatal("nenhum arquivo deveria existir depois de um download que falhou")
	}
}

func TestMensagemDeVozVaiParaAFilaDeDownload(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	b.audiosDias = 7
	b.filaAudios = make(chan pedidoAudio, 1)
	chat := types.NewJID("5511900000001", types.DefaultUserServer)
	b.handle(mensagem(chat, "VOZ1", "Fulano", false, &waE2E.Message{AudioMessage: &waE2E.AudioMessage{Seconds: proto.Uint32(5), PTT: proto.Bool(true)}}))
	if len(b.filaAudios) != 1 || (<-b.filaAudios).id != "VOZ1" {
		t.Fatal("a mensagem de voz deveria ter ido para a fila de download")
	}
}

func TestSaveHistoryPulaConversaComIDInvalido(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	b.saveHistory(&events.HistorySync{Data: &waHistorySync.HistorySync{
		SyncType:      waHistorySync.HistorySync_RECENT.Enum(),
		Conversations: []*waHistorySync.Conversation{{ID: proto.String("a.b.c@s.whatsapp.net")}},
	}})
	if n := contar(t, b, `SELECT COUNT(*) FROM chats`); n != 0 {
		t.Fatalf("nenhuma conversa deveria ser gravada, há %d", n)
	}
}

func TestRetomarTranscricoesComBancoFechadoOuFilaCheia(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu", audios: 7})
	b.transcr = &transcritor{fila: make(chan pedidoTranscricao)} // sem leitor: fila cheia
	chat := types.NewJID("5511900000001", types.DefaultUserServer)
	b.store(chat, "SEMTEXTO", "contato", false, time.Now(), "áudio", "[áudio]", "Fulano")
	if err := os.WriteFile(caminhoAudio(b.audiosDir, "SEMTEXTO"), []byte("ogg"), 0o640); err != nil {
		t.Fatal(err)
	}
	b.retomarTranscricoes() // fila cheia: desiste sem travar

	_ = b.db.Close()
	b.retomarTranscricoes() // banco fechado: só registra o erro
}

func TestTranscreverNaoDerrubaAPonteQuandoATabelaSumiu(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu", audios: 7})
	arquivo := filepath.Join(t.TempDir(), "A1.ogg")
	if err := os.WriteFile(arquivo, []byte("ogg"), 0o640); err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte(`{"text":"olá"}`))
	}))
	defer srv.Close()
	b.transcr = &transcritor{url: srv.URL, modelo: "whisper-1", http: srv.Client()}
	if _, err := b.db.Exec(`DROP TABLE transcricoes`); err != nil {
		t.Fatal(err)
	}
	b.transcrever(pedidoTranscricao{chat: "5511900000001@s.whatsapp.net", id: "A1", arquivo: arquivo})
}
