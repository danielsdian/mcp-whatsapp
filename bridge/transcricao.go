// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"mime/multipart"
	"net/http"
	"net/textproto"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// Transcrição em segundo plano (opção -transcricao URL): cada áudio baixado vai,
// um de cada vez, a um serviço compatível com /v1/audio/transcriptions (de
// preferência local, como o whisper.cpp), e o texto fica na tabela transcricoes.
// Assim, áudios longos (dezenas de minutos) ficam prontos antes de o Claude
// pedir, sem depender do tempo limite de uma chamada de ferramenta.

const (
	filaTranscricoes = 1000
	// CPU sem GPU: o modelo small fica perto de 1x o tempo real.
	segundosPorSegundo = 3
	esperaMinima       = 2 * time.Minute
	bytesPorSegundo    = 2000 // Opus de voz (~16 kbit/s), se a duração não vier na mensagem
)

type transcritor struct {
	url, token, modelo string
	http               *http.Client
	fila               chan pedidoTranscricao
}

type pedidoTranscricao struct {
	chat, id, arquivo string
	segundos          uint32
}

func (b *bridge) iniciarTranscricao(url, token, modelo string) error {
	if !strings.HasPrefix(url, "http://") && !strings.HasPrefix(url, "https://") {
		return errors.New("a URL precisa começar com http:// ou https://")
	}
	b.transcr = &transcritor{url: url, token: token, modelo: modelo, http: &http.Client{}, fila: make(chan pedidoTranscricao, filaTranscricoes)}
	go func() {
		for p := range b.transcr.fila {
			b.transcrever(p)
		}
	}()
	go b.retomarTranscricoes()
	return nil
}

func (b *bridge) enfileirarTranscricao(p pedidoAudio, arquivo string) {
	if b.transcr == nil {
		return
	}
	select {
	case b.transcr.fila <- pedidoTranscricao{chat: p.chat, id: p.id, arquivo: arquivo, segundos: p.audio.GetSeconds()}:
	default:
		b.log.Warnf("fila de transcrição cheia; um áudio ficou sem texto")
	}
}

// retomarTranscricoes enfileira, ao iniciar, os áudios já baixados que ainda não têm texto.
func (b *bridge) retomarTranscricoes() {
	rows, err := b.db.Query(`SELECT m.chat_jid, m.id FROM messages m
		LEFT JOIN transcricoes t ON t.chat_jid = m.chat_jid AND t.id = m.id
		WHERE m.kind = 'áudio' AND t.id IS NULL AND m.timestamp >= ? ORDER BY m.timestamp DESC`,
		time.Now().Add(-time.Duration(b.audiosDias)*24*time.Hour).Unix())
	if err != nil {
		b.log.Warnf("procurando áudios sem texto: %v", err)
		return
	}
	var pendentes []pedidoTranscricao
	for rows.Next() {
		var p pedidoTranscricao
		if rows.Scan(&p.chat, &p.id) == nil {
			if p.arquivo = caminhoAudio(b.audiosDir, p.id); p.arquivo != "" {
				pendentes = append(pendentes, p)
			}
		}
	}
	rows.Close()
	for _, p := range pendentes {
		if _, err := os.Stat(p.arquivo); err == nil {
			select {
			case b.transcr.fila <- p:
			default:
				return
			}
		}
	}
}

func (b *bridge) transcrever(p pedidoTranscricao) {
	var existe int
	if b.db.QueryRow(`SELECT COUNT(*) FROM transcricoes WHERE chat_jid = ? AND id = ?`, p.chat, p.id).Scan(&existe) == nil && existe > 0 {
		return
	}
	texto, err := b.transcr.pedir(context.Background(), p)
	if err != nil {
		b.log.Warnf("transcrição falhou: %v", err) // só o erro, nunca o conteúdo
		return
	}
	if _, err := b.db.Exec(`INSERT OR REPLACE INTO transcricoes (chat_jid, id, texto) VALUES (?, ?, ?)`, p.chat, p.id, texto); err != nil {
		b.log.Warnf("gravando transcrição: %v", err)
	}
}

// esperaPara dá ao serviço 3 s por segundo de áudio, com no mínimo 2 minutos.
func esperaPara(segundos uint32, tamanho int64) time.Duration {
	if segundos == 0 {
		segundos = uint32(tamanho / bytesPorSegundo)
	}
	return max(esperaMinima, time.Duration(segundos)*segundosPorSegundo*time.Second+time.Minute)
}

func (t *transcritor) pedir(ctx context.Context, p pedidoTranscricao) (string, error) {
	dados, err := os.ReadFile(p.arquivo)
	if err != nil {
		return "", err
	}
	var corpo bytes.Buffer
	w := multipart.NewWriter(&corpo)
	for campo, valor := range map[string]string{"model": t.modelo, "language": "pt", "response_format": "json"} {
		if err := w.WriteField(campo, valor); err != nil {
			return "", err
		}
	}
	cab := textproto.MIMEHeader{}
	cab.Set("Content-Disposition", fmt.Sprintf(`form-data; name="file"; filename=%q`, filepath.Base(p.arquivo)))
	cab.Set("Content-Type", "audio/ogg")
	parte, err := w.CreatePart(cab)
	if err != nil {
		return "", err
	}
	if _, err := parte.Write(dados); err != nil {
		return "", err
	}
	if err := w.Close(); err != nil {
		return "", err
	}
	ctx, cancel := context.WithTimeout(ctx, esperaPara(p.segundos, int64(len(dados))))
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, t.url, &corpo)
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", w.FormDataContentType())
	req.Header.Set("Accept", "application/json")
	if t.token != "" {
		req.Header.Set("Authorization", "Bearer "+t.token)
	}
	resp, err := t.http.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("serviço respondeu %d", resp.StatusCode)
	}
	var r struct {
		Text string `json:"text"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&r); err != nil {
		return "", err
	}
	return strings.TrimSpace(r.Text), nil
}
