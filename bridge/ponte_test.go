// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

package main

import (
	"bytes"
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/proto/waAdv"
	"go.mau.fi/whatsmeow/proto/waCommon"
	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/proto/waHistorySync"
	"go.mau.fi/whatsmeow/proto/waWeb"
	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
	waLog "go.mau.fi/whatsmeow/util/log"
	"google.golang.org/protobuf/proto"
)

// ponteDeTeste monta a ponte com bancos temporários e um cliente que nunca conecta.
func ponteDeTeste(t *testing.T, o opcoes) *bridge {
	t.Helper()
	if o.dados == "" {
		o.dados = t.TempDir()
	}
	b, device, err := preparar(context.Background(), o, waLog.Noop)
	if err != nil {
		t.Fatal(err)
	}
	eu := types.NewJID("5511900000000", types.DefaultUserServer)
	device.ID = &eu
	// Salvar o aparelho (com uma identidade fictícia) inicializa os armazenamentos de contatos e LIDs.
	device.Account = &waAdv.ADVSignedDeviceIdentity{
		Details: []byte{1}, AccountSignatureKey: make([]byte, 32),
		AccountSignature: make([]byte, 64), DeviceSignature: make([]byte, 64),
	}
	if err := device.Save(context.Background()); err != nil {
		t.Fatal(err)
	}
	b.cli = whatsmeow.NewClient(device, waLog.Noop)
	t.Cleanup(func() { b.db.Close() })
	return b
}

func contar(t *testing.T, b *bridge, consulta string, args ...any) int {
	t.Helper()
	var n int
	if err := b.db.QueryRow(consulta, args...).Scan(&n); err != nil {
		t.Fatal(err)
	}
	return n
}

func mensagem(chat types.JID, id, push string, deMim bool, m *waE2E.Message) *events.Message {
	return &events.Message{
		Info: types.MessageInfo{
			MessageSource: types.MessageSource{Chat: chat, Sender: chat, IsFromMe: deMim},
			ID:            id, PushName: push, Timestamp: time.Now(),
		},
		Message: m,
	}
}

func TestHandleGravaConversas(t *testing.T) {
	b := ponteDeTeste(t, opcoes{eu: "Imobiliaria", grupos: true, ignorar: " 5511900000009 ,"})
	pessoa := types.NewJID("5511900000001", types.DefaultUserServer)
	grupo := types.NewJID("123456789", types.GroupServer)
	oi := &waE2E.Message{Conversation: proto.String("oi")}

	b.handle(mensagem(pessoa, "A", "Cliente", false, oi))
	b.handle(mensagem(pessoa, "B", "", true, oi))
	b.handle(mensagem(grupo, "C", "Vizinho", false, oi))
	b.handle(mensagem(types.NewJID("555", types.HiddenUserServer), "D", "Oculto", false, oi))
	b.handle(mensagem(types.NewJID("5511900000009", types.DefaultUserServer), "E", "", false, oi))
	b.handle(mensagem(pessoa, "F", "", false, &waE2E.Message{}))
	b.handle(&events.Connected{})

	if n := contar(t, b, `SELECT COUNT(*) FROM messages`); n != 4 {
		t.Fatalf("mensagens gravadas = %d, quer 4", n)
	}
	if n := contar(t, b, `SELECT COUNT(*) FROM messages WHERE id = 'B' AND sender = 'Imobiliaria'`); n != 1 {
		t.Fatal("mensagem enviada deveria levar o rótulo -eu")
	}
	if n := contar(t, b, `SELECT COUNT(*) FROM chats WHERE name = 'Cliente'`); n != 1 {
		t.Fatal("conversa deveria levar o nome de perfil")
	}
}

func TestNomes(t *testing.T) {
	b := ponteDeTeste(t, opcoes{})
	jid := types.NewJID("5511900000001", types.DefaultUserServer)
	grupo := types.NewJID("123456789", types.GroupServer)
	if got := b.personName(jid, "Perfil"); got != "Perfil" {
		t.Errorf("personName = %q", got)
	}
	if got := b.personName(jid, ""); got != jid.User {
		t.Errorf("personName sem perfil = %q", got)
	}
	if got := b.contactName(jid, true, "Perfil"); got != "" {
		t.Errorf("contactName de mensagem minha = %q", got)
	}
	if got := b.groupName(grupo, ""); got != "" {
		t.Errorf("grupo sem conexão = %q", got)
	}
	if got := b.groupName(grupo, "Condomínio"); got != "Condomínio" || b.groupName(grupo, "") != "Condomínio" {
		t.Errorf("nome do grupo não ficou guardado: %q", got)
	}
}

func TestSaveHistory(t *testing.T) {
	b := ponteDeTeste(t, opcoes{grupos: true})
	b.handle(&events.HistorySync{})
	msg := func(chat, id string) *waHistorySync.HistorySyncMsg {
		return &waHistorySync.HistorySyncMsg{Message: &waWeb.WebMessageInfo{
			Key:              &waCommon.MessageKey{RemoteJID: proto.String(chat), ID: proto.String(id), FromMe: proto.Bool(true)},
			Message:          &waE2E.Message{Conversation: proto.String("antiga")},
			MessageTimestamp: proto.Uint64(uint64(time.Now().Unix())),
		}}
	}
	grupo := "123456789@g.us"
	b.handle(&events.HistorySync{Data: &waHistorySync.HistorySync{
		SyncType: waHistorySync.HistorySync_RECENT.Enum(),
		Conversations: []*waHistorySync.Conversation{
			{ID: proto.String(grupo), Name: proto.String("Condomínio"), Messages: []*waHistorySync.HistorySyncMsg{msg(grupo, "H1")}},
		},
	}})
	if b.nomesGrupo[grupo] != "Condomínio" {
		t.Error("nome do grupo do histórico não foi guardado")
	}
	if n := contar(t, b, `SELECT COUNT(*) FROM messages`); n > 1 {
		t.Fatalf("mensagens do histórico = %d", n)
	}
}

func TestPrepararRecusaOpcoesInvalidas(t *testing.T) {
	arquivo := filepath.Join(t.TempDir(), "arquivo")
	if err := os.WriteFile(arquivo, nil, 0o600); err != nil {
		t.Fatal(err)
	}
	for nome, o := range map[string]opcoes{
		"transcrição sem áudios": {dados: t.TempDir(), transcricao: "http://localhost"},
		"pasta inválida":         {dados: filepath.Join(arquivo, "x")},
		"URL inválida":           {dados: t.TempDir(), audios: 1, transcricao: "ftp://x"},
	} {
		if _, _, err := preparar(context.Background(), o, waLog.Noop); err == nil {
			t.Errorf("%s: deveria falhar", nome)
		}
	}
}

func TestAudioETranscricaoEmSegundoPlano(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		http.Error(w, "indisponível", http.StatusServiceUnavailable)
	}))
	defer srv.Close()
	b := ponteDeTeste(t, opcoes{audios: 7, transcricao: srv.URL, modelo: "whisper-1"})
	audio := &waE2E.AudioMessage{Seconds: proto.Uint32(3)}
	existente := caminhoAudio(b.audiosDir, "JA-BAIXADO")
	if err := os.WriteFile(existente, []byte("OggS"), 0o600); err != nil {
		t.Fatal(err)
	}
	b.baixarAudio(pedidoAudio{id: "../fora", audio: audio})
	b.baixarAudio(pedidoAudio{chat: "c", id: "JA-BAIXADO", ts: time.Now(), audio: audio})
	b.baixarAudio(pedidoAudio{chat: "c", id: "SEM-MIDIA", ts: time.Now(), audio: audio})
	if _, err := os.Stat(caminhoAudio(b.audiosDir, "SEM-MIDIA")); err == nil {
		t.Fatal("áudio sem mídia não deveria ser gravado")
	}
	b.transcrever(pedidoTranscricao{chat: "c", id: "JA-BAIXADO", arquivo: existente})
	if n := contar(t, b, `SELECT COUNT(*) FROM transcricoes`); n != 0 {
		t.Fatalf("serviço fora do ar não deveria gravar texto: %d", n)
	}
	b.store(types.NewJID("5511900000001", types.DefaultUserServer), "JA-BAIXADO", "x", false, time.Now(), "áudio", "0:03", "")
	b.retomarTranscricoes()
}

func TestAcompanharVinculo(t *testing.T) {
	canal := func(eventos ...string) <-chan whatsmeow.QRChannelItem {
		c := make(chan whatsmeow.QRChannelItem, len(eventos))
		for _, e := range eventos {
			c <- whatsmeow.QRChannelItem{Event: e, Code: "codigo-qr"}
		}
		close(c)
		return c
	}
	var saida bytes.Buffer
	ok, err := acompanharVinculo(canal("code", "success"), nil, &saida, waLog.Noop)
	if err != nil || !ok || !strings.Contains(saida.String(), "QR code") {
		t.Fatalf("vínculo por QR: ok=%v err=%v", ok, err)
	}
	saida.Reset()
	pedidos := 0
	parear := func() (string, error) { pedidos++; return "ABCD-EFGH", nil }
	ok, err = acompanharVinculo(canal("code", "code", "timeout"), parear, &saida, waLog.Noop)
	if err != nil || ok || pedidos != 1 || !strings.Contains(saida.String(), "ABCD-EFGH") {
		t.Fatalf("vínculo por código: ok=%v err=%v pedidos=%d", ok, err, pedidos)
	}
	falha := func() (string, error) { return "", errors.New("recusado") }
	if _, err := acompanharVinculo(canal("code"), falha, &saida, waLog.Noop); err == nil {
		t.Fatal("erro do pareamento deveria voltar")
	}
}

func TestDescribeDemaisTipos(t *testing.T) {
	texto := func(s string) *waE2E.Message { return &waE2E.Message{Conversation: proto.String(s)} }
	casos := map[string]*waE2E.Message{
		"texto":       {ViewOnceMessage: &waE2E.FutureProofMessage{Message: texto("única")}},
		"vídeo":       {VideoMessage: &waE2E.VideoMessage{}},
		"documento":   {DocumentMessage: &waE2E.DocumentMessage{FileName: proto.String("contrato.pdf")}},
		"localização": {LocationMessage: &waE2E.LocationMessage{Name: proto.String("Imóvel")}},
		"contato":     {ContactMessage: &waE2E.ContactMessage{DisplayName: proto.String("Fiador")}},
		"figurinha":   {StickerMessage: &waE2E.StickerMessage{}},
	}
	for quer, m := range casos {
		if k, _ := describe(m); k != quer {
			t.Errorf("describe = %q, quer %q", k, quer)
		}
	}
	if k, _ := describe(&waE2E.Message{PtvMessage: &waE2E.VideoMessage{}}); k != "vídeo" {
		t.Errorf("vídeo curto redondo: describe = %q, quer vídeo", k)
	}
	editada := &waE2E.Message{EditedMessage: &waE2E.FutureProofMessage{Message: texto("novo")}}
	if _, txt := describe(editada); txt != "[editada] novo" {
		t.Errorf("editada = %q", txt)
	}
	vazia := &waE2E.Message{EditedMessage: &waE2E.FutureProofMessage{}}
	if k, txt := describe(vazia); k != "" || txt != "" {
		t.Errorf("editada sem conteúdo = %q %q", k, txt)
	}
}

func TestNomesDaAgenda(t *testing.T) {
	b := ponteDeTeste(t, opcoes{})
	ctx := context.Background()
	jid := types.NewJID("5511900000001", types.DefaultUserServer)
	contatos := b.cli.Store.Contacts
	if _, _, err := contatos.PutPushName(ctx, jid, "Perfil"); err != nil {
		t.Fatal(err)
	}
	if got := b.contactName(jid, true, ""); got != "Perfil" {
		t.Errorf("nome de perfil salvo = %q", got)
	}
	if _, _, err := contatos.PutBusinessName(ctx, jid, "Empresa"); err != nil {
		t.Fatal(err)
	}
	if got := b.contactName(jid, false, ""); got != "Empresa" {
		t.Errorf("nome comercial = %q", got)
	}
	if err := contatos.PutContactName(ctx, jid, "Maria", "Maria da Agenda"); err != nil {
		t.Fatal(err)
	}
	if b.contactName(jid, false, "") != "Maria da Agenda" || b.personName(jid, "outro") != "Maria da Agenda" {
		t.Error("o nome da agenda deveria ter prioridade")
	}
}

func TestFalhasDeGravacaoNaoDerrubamAPonte(t *testing.T) {
	b := ponteDeTeste(t, opcoes{audios: 1})
	b.db.Close()
	b.store(types.NewJID("5511900000001", types.DefaultUserServer), "X", "x", false, time.Now(), "texto", "oi", "")
	if err := gravarArquivo(filepath.Join(t.TempDir(), "nao-existe", "a.ogg"), []byte("x"), time.Now()); err == nil {
		t.Fatal("gravar em pasta inexistente deveria falhar")
	}
}
