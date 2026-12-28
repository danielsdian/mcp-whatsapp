// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

package main

import (
	"context"
	"os"
	"path/filepath"
	"regexp"
	"time"

	"go.mau.fi/whatsmeow/proto/waE2E"
)

// Áudios (opção -audios N): a ponte baixa as mensagens de voz dos últimos N dias
// para <data>/audios/<id>.ogg, onde o MCP as lê para transcrever sob demanda.
// Baixar mídia é só leitura (o mesmo que o WhatsApp Web faz ao tocar um áudio);
// nada é enviado. Arquivos mais velhos que N dias são apagados.

const (
	maxAudioBytes   = 16 << 20 // mensagens de voz passam pouco de 1 MB por minuto
	filaAudios      = 500
	workersAudios   = 2
	limpezaAudios   = 6 * time.Hour
	timeoutDownload = 2 * time.Minute
)

var idArquivo = regexp.MustCompile(`^[A-Za-z0-9_-]{1,128}$`)

type pedidoAudio struct {
	chat  string
	id    string
	ts    time.Time
	audio *waE2E.AudioMessage
}

// audioDe devolve a mensagem de áudio, também dentro de temporárias e de visualização única.
func audioDe(msg *waE2E.Message) *waE2E.AudioMessage {
	if msg == nil {
		return nil
	}
	if e := msg.GetEphemeralMessage(); e != nil {
		return audioDe(e.GetMessage())
	}
	if v := msg.GetViewOnceMessage(); v != nil {
		return audioDe(v.GetMessage())
	}
	return msg.GetAudioMessage()
}

// caminhoAudio devolve o arquivo do áudio de uma mensagem, ou "" se o ID não servir de nome de arquivo.
func caminhoAudio(dir, id string) string {
	if !idArquivo.MatchString(id) {
		return ""
	}
	return filepath.Join(dir, id+".ogg")
}

// iniciarAudios cria a pasta, os workers de download e a limpeza periódica.
func (b *bridge) iniciarAudios(dir string, dias int) error {
	if err := os.MkdirAll(dir, 0o750); err != nil {
		return err
	}
	b.audiosDir, b.audiosDias = dir, dias
	b.filaAudios = make(chan pedidoAudio, filaAudios)
	for range workersAudios {
		go func() {
			for p := range b.filaAudios {
				b.baixarAudio(p)
			}
		}()
	}
	go func() {
		for {
			b.limparAudios(time.Now())
			time.Sleep(limpezaAudios)
		}
	}()
	return nil
}

// enfileirarAudio pede o download sem travar o recebimento de mensagens.
func (b *bridge) enfileirarAudio(msg *waE2E.Message, chat, id string, ts time.Time) {
	if b.filaAudios == nil || time.Since(ts) > time.Duration(b.audiosDias)*24*time.Hour {
		return
	}
	a := audioDe(msg)
	if a == nil || a.GetFileLength() > maxAudioBytes {
		return
	}
	select {
	case b.filaAudios <- pedidoAudio{chat: chat, id: id, ts: ts, audio: a}:
	default:
		b.log.Warnf("fila de áudios cheia; um áudio não foi baixado")
	}
}

func (b *bridge) baixarAudio(p pedidoAudio) {
	destino := caminhoAudio(b.audiosDir, p.id)
	if destino == "" {
		return
	}
	if _, err := os.Stat(destino); err == nil {
		b.enfileirarTranscricao(p, destino)
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), timeoutDownload)
	defer cancel()
	dados, err := b.cli.Download(ctx, p.audio)
	if err != nil {
		// Mídia antiga do histórico costuma ter expirado no servidor: só registra.
		b.log.Debugf("áudio não baixado: %v", err)
		return
	}
	if err := gravarArquivo(destino, dados, p.ts); err != nil {
		b.log.Warnf("gravando áudio: %v", err)
		return
	}
	b.enfileirarTranscricao(p, destino)
}

// gravarArquivo grava num temporário e renomeia, para o MCP nunca ler um arquivo pela metade.
// A data do arquivo é a da mensagem, que a limpeza usa.
func gravarArquivo(destino string, dados []byte, ts time.Time) error {
	tmp := destino + ".tmp"
	if err := os.WriteFile(tmp, dados, 0o640); err != nil {
		return err
	}
	if err := os.Chtimes(tmp, ts, ts); err != nil {
		os.Remove(tmp)
		return err
	}
	return os.Rename(tmp, destino)
}

// limparAudios apaga os áudios mais velhos que o prazo.
func (b *bridge) limparAudios(agora time.Time) {
	limparPasta(filepath.Join(b.audiosDir, "*.ogg*"), agora.Add(-time.Duration(b.audiosDias)*24*time.Hour))
}

// limparPasta apaga os arquivos do padrão com data anterior ao limite.
func limparPasta(padrao string, limite time.Time) {
	arquivos, _ := filepath.Glob(padrao)
	for _, f := range arquivos {
		if info, err := os.Stat(f); err == nil && info.ModTime().Before(limite) {
			os.Remove(f)
		}
	}
}
