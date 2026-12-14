// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"context"
	"os"
	"path/filepath"
	"testing"
	"time"

	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/proto/waHistorySync"
	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
	waLog "go.mau.fi/whatsmeow/util/log"
	"google.golang.org/protobuf/proto"
)

func TestHandleIgnoraEventosSemInteresse(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	b.handle(&events.Connected{}) // só registra no log
	b.handle(&events.Receipt{})   // tipo desconhecido: não faz nada
	if n := contar(t, b, `SELECT COUNT(*) FROM messages`); n != 0 {
		t.Fatalf("nenhuma mensagem deveria ter sido gravada, há %d", n)
	}
}

func TestEnfileirarTranscricaoSemServicoOuComFilaCheia(t *testing.T) {
	desligada := &bridge{log: waLog.Noop}
	desligada.enfileirarTranscricao(pedidoAudio{id: "A", audio: &waE2E.AudioMessage{}}, "a.ogg") // sem -transcricao: não pode travar

	b := &bridge{log: waLog.Noop, transcr: &transcritor{fila: make(chan pedidoTranscricao, 1)}}
	p := pedidoAudio{chat: "5511900000001@s.whatsapp.net", id: "A", audio: &waE2E.AudioMessage{}}
	b.enfileirarTranscricao(p, "a.ogg")
	b.enfileirarTranscricao(p, "b.ogg") // fila cheia: descarta sem bloquear
	if len(b.transcr.fila) != 1 || (<-b.transcr.fila).arquivo != "a.ogg" {
		t.Fatal("só o primeiro pedido deveria ter ficado na fila")
	}
}

func TestBaixarAudio(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu", audios: 7})
	chat := "5511900000001@s.whatsapp.net"

	b.baixarAudio(pedidoAudio{chat: chat, id: "../fora", audio: &waE2E.AudioMessage{}, ts: time.Now()}) // ID perigoso: ignorado

	// Cliente nunca conectado: o download falha, e a ponte só registra.
	b.baixarAudio(pedidoAudio{chat: chat, id: "SEM-REDE", audio: &waE2E.AudioMessage{}, ts: time.Now()})
	if _, err := os.Stat(caminhoAudio(b.audiosDir, "SEM-REDE")); err == nil {
		t.Fatal("download com erro não pode deixar arquivo")
	}

	// Arquivo já baixado: não baixa de novo e, havendo serviço de transcrição, enfileira.
	b.transcr = &transcritor{fila: make(chan pedidoTranscricao, 1)}
	destino := caminhoAudio(b.audiosDir, "JA-BAIXADO")
	if err := os.WriteFile(destino, []byte("ogg"), 0o640); err != nil {
		t.Fatal(err)
	}
	b.baixarAudio(pedidoAudio{chat: chat, id: "JA-BAIXADO", audio: &waE2E.AudioMessage{}, ts: time.Now()})
	if len(b.transcr.fila) != 1 {
		t.Fatal("áudio já baixado deveria ir para a fila de transcrição")
	}
}

func TestGravarAudioFalhaEmPastaInexistente(t *testing.T) {
	destino := filepath.Join(t.TempDir(), "nao-existe", "a.ogg")
	if err := gravarAudio(destino, []byte("x"), time.Now()); err == nil {
		t.Fatal("gravar numa pasta inexistente deveria falhar")
	}
}

func TestNomeDeGrupoUsaDicaECache(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	grupo := types.NewJID("120363000000000001", types.GroupServer)
	if got := b.groupName(grupo, "Condomínio"); got != "Condomínio" {
		t.Fatalf("a dica do histórico deveria valer, veio %q", got)
	}
	if got := b.groupName(grupo, ""); got != "Condomínio" {
		t.Fatalf("o nome deveria vir do cache, veio %q", got)
	}
	outro := types.NewJID("120363000000000002", types.GroupServer)
	if got := b.groupName(outro, ""); got != "" { // sem conexão, a consulta falha e o nome fica vazio
		t.Fatalf("sem conexão o nome deveria ficar vazio, veio %q", got)
	}
}

func TestPrepararFalhaQuandoDadosNaoEhPasta(t *testing.T) {
	arquivo := filepath.Join(t.TempDir(), "arquivo")
	if err := os.WriteFile(arquivo, []byte("x"), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, _, err := preparar(context.Background(), opcoes{dados: arquivo}, waLog.Noop); err == nil {
		t.Fatal("uma pasta de dados que é um arquivo deveria dar erro")
	}
}

func TestPrepararFalhasDeCadaEtapa(t *testing.T) {
	casos := map[string]struct {
		montar func(dados string)
		o      opcoes
	}{
		"pasta da sessão é um arquivo": {montar: func(d string) { _ = os.WriteFile(filepath.Join(d, "session"), []byte("x"), 0o600) }},
		"banco da sessão é uma pasta": {montar: func(d string) {
			_ = os.MkdirAll(filepath.Join(d, "session", "session.db"), 0o700)
		}},
		"banco de mensagens é uma pasta": {montar: func(d string) { _ = os.MkdirAll(filepath.Join(d, "messages.db"), 0o700) }},
		"pasta de áudios é um arquivo": {
			montar: func(d string) { _ = os.WriteFile(filepath.Join(d, "audios"), []byte("x"), 0o600) },
			o:      opcoes{audios: 7},
		},
		"URL de transcrição inválida": {o: opcoes{audios: 7, transcricao: "ftp://x"}},
	}
	for nome, c := range casos {
		t.Run(nome, func(t *testing.T) {
			dados := t.TempDir()
			if c.montar != nil {
				c.montar(dados)
			}
			c.o.dados = dados
			if _, _, err := preparar(context.Background(), c.o, waLog.Noop); err == nil {
				t.Fatal("deveria falhar")
			}
		})
	}
}

func TestSaveHistoryIgnoraConversaEMensagemInvalidas(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	b.saveHistory(&events.HistorySync{Data: &waHistorySync.HistorySync{
		SyncType: waHistorySync.HistorySync_RECENT.Enum(),
		Conversations: []*waHistorySync.Conversation{
			{ID: proto.String("@@@ não é JID"), Messages: []*waHistorySync.HistorySyncMsg{{}}},
			{ID: proto.String("5511900000001@s.whatsapp.net"), Messages: []*waHistorySync.HistorySyncMsg{{}}},
		},
	}})
	if n := contar(t, b, `SELECT COUNT(*) FROM messages`); n != 0 {
		t.Fatalf("nada deveria ser gravado, há %d", n)
	}
}

func TestRetomarTranscricoesEnfileiraAudiosSemTexto(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu", audios: 7})
	b.transcr = &transcritor{fila: make(chan pedidoTranscricao, 5)}
	chat := types.NewJID("5511900000001", types.DefaultUserServer)
	b.store(chat, "COMTEXTO", "contato", false, time.Now(), "áudio", "[áudio]", "Fulano")
	b.store(chat, "SEMTEXTO", "contato", false, time.Now(), "áudio", "[áudio]", "Fulano")
	b.store(chat, "SEMARQUIVO", "contato", false, time.Now(), "áudio", "[áudio]", "Fulano")
	for _, id := range []string{"COMTEXTO", "SEMTEXTO"} {
		if err := os.WriteFile(caminhoAudio(b.audiosDir, id), []byte("ogg"), 0o640); err != nil {
			t.Fatal(err)
		}
	}
	if _, err := b.db.Exec(`INSERT INTO transcricoes (chat_jid, id, texto) VALUES (?, 'COMTEXTO', 'já feito')`, chat.String()); err != nil {
		t.Fatal(err)
	}
	b.retomarTranscricoes()
	if len(b.transcr.fila) != 1 || (<-b.transcr.fila).id != "SEMTEXTO" {
		t.Fatal("só o áudio baixado e sem texto deveria voltar para a fila")
	}
}

func TestNovoClienteSoLeEReconecta(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Eu"})
	cli := novoCliente(b, b.cli.Store, waLog.Noop)
	if cli.AutomaticMessageRerequestFromPhone {
		t.Error("a ponte, que só lê, não deve pedir reenvio ao celular")
	}
	if !cli.EnableAutoReconnect || b.cli != cli {
		t.Error("o cliente deveria reconectar sozinho e ficar ligado à ponte")
	}
}
