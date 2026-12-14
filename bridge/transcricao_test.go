// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"database/sql"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	waLog "go.mau.fi/whatsmeow/util/log"
)

func TestTranscricaoGravaTextoNaTabela(t *testing.T) {
	var recebido struct{ auth, lang, nome string }
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if err := r.ParseMultipartForm(1 << 20); err != nil {
			t.Error(err)
		}
		_, cab, _ := r.FormFile("file")
		recebido.auth, recebido.lang, recebido.nome = r.Header.Get("Authorization"), r.FormValue("language"), cab.Filename
		_ = json.NewEncoder(w).Encode(map[string]string{"text": " Pode passar amanhã. "})
	}))
	defer srv.Close()

	dir := t.TempDir()
	db, err := sql.Open("sqlite", "file:"+filepath.Join(dir, "messages.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	if _, err := db.Exec(schema); err != nil {
		t.Fatal(err)
	}
	arquivo := filepath.Join(dir, "AUDIO1.ogg")
	if err := os.WriteFile(arquivo, []byte("OggS"), 0o600); err != nil {
		t.Fatal(err)
	}
	b := &bridge{db: db, log: waLog.Noop}
	if err := b.iniciarTranscricao("ftp://x", "", "m"); err == nil {
		t.Fatal("URL sem http deveria ser recusada")
	}
	b.transcr = &transcritor{url: srv.URL, token: "chave", modelo: "whisper-1", http: srv.Client()}
	p := pedidoTranscricao{chat: "5511900000001@s.whatsapp.net", id: "AUDIO1", arquivo: arquivo, segundos: 600}
	b.transcrever(p)

	var texto string
	if err := db.QueryRow(`SELECT texto FROM transcricoes WHERE id = 'AUDIO1'`).Scan(&texto); err != nil || texto != "Pode passar amanhã." {
		t.Fatalf("texto = %q, erro %v", texto, err)
	}
	if recebido.auth != "Bearer chave" || recebido.lang != "pt" || recebido.nome != "AUDIO1.ogg" {
		t.Fatalf("pedido incorreto: %+v", recebido)
	}
	// Já transcrito: não chama o serviço de novo.
	srv.Config.Handler = http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { t.Error("chamou de novo") })
	b.transcrever(p)
}

func TestTranscricaoComErroNaoGrava(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = io.Copy(io.Discard, r.Body)
		http.Error(w, "falhou", http.StatusInternalServerError)
	}))
	defer srv.Close()
	tr := &transcritor{url: srv.URL, http: srv.Client()}
	arquivo := filepath.Join(t.TempDir(), "A.ogg")
	_ = os.WriteFile(arquivo, []byte("OggS"), 0o600)
	if _, err := tr.pedir(t.Context(), pedidoTranscricao{arquivo: arquivo}); err == nil || !strings.Contains(err.Error(), "500") {
		t.Fatalf("erro esperado, veio %v", err)
	}
}

func TestEsperaProporcionalAoAudio(t *testing.T) {
	if esperaPara(10, 0) != 2*time.Minute {
		t.Fatal("áudio curto: espera mínima")
	}
	if got := esperaPara(1200, 0); got != 61*time.Minute { // 20 min de áudio
		t.Fatalf("20 min de áudio: espera %v", got)
	}
	if got := esperaPara(0, 600*bytesPorSegundo); got != 31*time.Minute { // sem duração: pelo tamanho
		t.Fatalf("estimativa pelo tamanho: %v", got)
	}
}

func TestPedirFalhasDoServico(t *testing.T) {
	arquivo := filepath.Join(t.TempDir(), "A.ogg")
	if err := os.WriteFile(arquivo, []byte("OggS"), 0o600); err != nil {
		t.Fatal(err)
	}
	p := pedidoTranscricao{arquivo: arquivo, segundos: 5}

	t.Run("arquivo inexistente", func(t *testing.T) {
		tr := &transcritor{url: "http://127.0.0.1:1", http: http.DefaultClient}
		if _, err := tr.pedir(t.Context(), pedidoTranscricao{arquivo: filepath.Join(t.TempDir(), "nao-existe.ogg")}); err == nil {
			t.Fatal("arquivo inexistente deveria dar erro")
		}
	})
	t.Run("URL inválida", func(t *testing.T) {
		tr := &transcritor{url: "http://exemplo\x7f.test", http: http.DefaultClient}
		if _, err := tr.pedir(t.Context(), p); err == nil {
			t.Fatal("URL inválida deveria dar erro")
		}
	})
	t.Run("serviço fora do ar", func(t *testing.T) {
		srv := httptest.NewServer(http.NotFoundHandler())
		url := srv.URL
		srv.Close()
		tr := &transcritor{url: url, http: &http.Client{Timeout: time.Second}}
		if _, err := tr.pedir(t.Context(), p); err == nil {
			t.Fatal("conexão recusada deveria dar erro")
		}
	})
	t.Run("resposta que não é JSON", func(t *testing.T) {
		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { _, _ = w.Write([]byte("não é json")) }))
		defer srv.Close()
		tr := &transcritor{url: srv.URL, http: srv.Client()}
		if _, err := tr.pedir(t.Context(), p); err == nil {
			t.Fatal("resposta inválida deveria dar erro")
		}
	})
	t.Run("sem token não envia Authorization", func(t *testing.T) {
		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Header.Get("Authorization") != "" {
				t.Error("não deveria enviar Authorization sem token")
			}
			_, _ = w.Write([]byte(`{"text":"ok"}`))
		}))
		defer srv.Close()
		tr := &transcritor{url: srv.URL, http: srv.Client()}
		if txt, err := tr.pedir(t.Context(), p); err != nil || txt != "ok" {
			t.Fatalf("texto %q, erro %v", txt, err)
		}
	})
}

func TestTranscreverComServicoComErroNaoGrava(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { http.Error(w, "x", http.StatusBadGateway) }))
	defer srv.Close()
	dir := t.TempDir()
	db, err := sql.Open("sqlite", "file:"+filepath.Join(dir, "messages.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	if _, err := db.Exec(schema); err != nil {
		t.Fatal(err)
	}
	arquivo := filepath.Join(dir, "A.ogg")
	_ = os.WriteFile(arquivo, []byte("OggS"), 0o600)
	b := &bridge{db: db, log: waLog.Noop, transcr: &transcritor{url: srv.URL, http: srv.Client()}}
	b.transcrever(pedidoTranscricao{chat: "c", id: "A", arquivo: arquivo})
	var n int
	if err := db.QueryRow(`SELECT COUNT(*) FROM transcricoes`).Scan(&n); err != nil || n != 0 {
		t.Fatalf("erro do serviço não pode gravar texto (n=%d, err=%v)", n, err)
	}
}
