// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

package main

import (
	"context"
	"mime"
	"os"
	"path/filepath"
	"strings"
	"time"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/proto/waE2E"
)

// Mídias (opção -midias N): a ponte baixa fotos, documentos e vídeos dos últimos N dias
// para <data>/midias/<id>.<extensão>, onde o MCP os lê para mostrar ao Claude quando pedido.
// Só entram os formatos que o MCP sabe ler; visualização única nunca é guardada.
// Como nos áudios, baixar é só leitura e nada é enviado. Arquivos mais velhos que N dias são apagados.

const (
	maxMidiaBytes = 16 << 20 // o mesmo teto que o MCP aceita ler
	filaMidias    = 2000     // o histórico chega em lotes grandes ao vincular
	workersMidias = 2
)

// extensoes são os formatos guardados; a extensão é o que diz ao MCP como ler o arquivo.
var extensoes = map[string]string{
	"image/jpeg":      ".jpg",
	"image/png":       ".png",
	"image/webp":      ".webp",
	"video/mp4":       ".mp4",
	"video/3gpp":      ".3gp",
	"application/pdf": ".pdf",
	"text/plain":      ".txt",
	"text/csv":        ".csv",
	"application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
}

type midia interface {
	whatsmeow.DownloadableMessage
	GetFileLength() uint64
	GetMimetype() string
}

type pedidoMidia struct {
	id, extensao string
	ts           time.Time
	midia        midia
}

// midiaDe devolve a foto, o vídeo ou o documento de uma mensagem já desembrulhada pelo whatsmeow.
func midiaDe(msg *waE2E.Message) midia {
	switch {
	case msg.GetImageMessage() != nil:
		return msg.GetImageMessage()
	case msg.GetVideoMessage() != nil:
		return msg.GetVideoMessage()
	case msg.GetPtvMessage() != nil:
		return msg.GetPtvMessage()
	case msg.GetDocumentMessage() != nil:
		return msg.GetDocumentMessage()
	}
	return nil
}

// extensaoDe escolhe a extensão pelo tipo MIME declarado; "" para formatos que não são guardados.
func extensaoDe(tipo string) string {
	base, _, err := mime.ParseMediaType(tipo)
	if err != nil {
		return ""
	}
	return extensoes[strings.ToLower(base)]
}

// iniciarMidias cria a pasta, os workers de download e a limpeza periódica.
func (b *bridge) iniciarMidias(dir string, dias int) error {
	if err := os.MkdirAll(dir, 0o750); err != nil {
		return err
	}
	b.midiasDir, b.midiasDias = dir, dias
	b.filaMidias = make(chan pedidoMidia, filaMidias)
	for range workersMidias {
		go func() {
			for p := range b.filaMidias {
				b.baixarMidia(p)
			}
		}()
	}
	go func() {
		for {
			b.limparMidias(time.Now())
			time.Sleep(limpezaAudios)
		}
	}()
	return nil
}

// enfileirarMidia pede o download sem travar o recebimento de mensagens.
func (b *bridge) enfileirarMidia(msg *waE2E.Message, id string, ts time.Time) {
	if b.filaMidias == nil || time.Since(ts) > time.Duration(b.midiasDias)*24*time.Hour {
		return
	}
	m := midiaDe(msg)
	if m == nil || m.GetFileLength() > maxMidiaBytes || !idArquivo.MatchString(id) {
		return
	}
	extensao := extensaoDe(m.GetMimetype())
	if extensao == "" {
		return
	}
	select {
	case b.filaMidias <- pedidoMidia{id: id, extensao: extensao, ts: ts, midia: m}:
	default:
		b.log.Warnf("fila de mídias cheia; um arquivo não foi baixado")
	}
}

func (b *bridge) baixarMidia(p pedidoMidia) {
	destino := filepath.Join(b.midiasDir, p.id+p.extensao)
	if _, err := os.Stat(destino); err == nil {
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), timeoutDownload)
	defer cancel()
	dados, err := b.cli.Download(ctx, p.midia)
	if err != nil {
		// Mídia antiga do histórico costuma ter expirado no servidor: só registra.
		b.log.Debugf("mídia não baixada: %v", err)
		return
	}
	if len(dados) > maxMidiaBytes { // o tamanho anunciado na mensagem é de quem a enviou
		return
	}
	if err := gravarArquivo(destino, dados, p.ts); err != nil {
		b.log.Warnf("gravando mídia: %v", err)
	}
}

// limparMidias apaga os arquivos mais velhos que o prazo, inclusive temporários.
func (b *bridge) limparMidias(agora time.Time) {
	limparPasta(filepath.Join(b.midiasDir, "*"), agora.Add(-time.Duration(b.midiasDias)*24*time.Hour))
}
