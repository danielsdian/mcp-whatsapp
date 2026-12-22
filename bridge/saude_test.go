// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	waLog "go.mau.fi/whatsmeow/util/log"
)

func TestConferirSaude(t *testing.T) {
	caminho := filepath.Join(t.TempDir(), arquivoSaude)
	agora := time.Now()
	if err := conferirSaude(caminho, agora, limiteSaude); err == nil || !strings.Contains(err.Error(), "ainda não conectou") {
		t.Fatalf("sem marca deveria falhar, veio %v", err)
	}
	if err := marcarSaude(caminho, agora); err != nil {
		t.Fatal(err)
	}
	if err := conferirSaude(caminho, agora.Add(time.Minute), limiteSaude); err != nil {
		t.Fatalf("marca recente deveria passar: %v", err)
	}
	if err := conferirSaude(caminho, agora.Add(limiteSaude+time.Minute), limiteSaude); err == nil || !strings.Contains(err.Error(), "sem conexão") {
		t.Fatalf("marca velha deveria falhar, veio %v", err)
	}
}

func TestManterSaudeSoMarcaConectado(t *testing.T) {
	caminho := filepath.Join(t.TempDir(), arquivoSaude)
	var conectado atomic.Bool
	ctx, cancelar := context.WithCancel(context.Background())
	feito := make(chan struct{})
	go func() {
		manterSaude(ctx, caminho, 10*time.Millisecond, conectado.Load, t.Logf)
		close(feito)
	}()
	time.Sleep(50 * time.Millisecond)
	if _, err := os.Stat(caminho); err == nil {
		t.Fatal("desconectado não deveria marcar")
	}
	conectado.Store(true)
	prazo := time.Now().Add(2 * time.Second)
	for {
		if _, err := os.Stat(caminho); err == nil {
			break
		}
		if time.Now().After(prazo) {
			t.Fatal("conectado deveria marcar")
		}
		time.Sleep(10 * time.Millisecond)
	}
	cancelar()
	<-feito
}

func TestDadosDosArgs(t *testing.T) {
	casos := []struct {
		args []string
		quer string
	}{
		{nil, dadosPadrao},
		{[]string{"-data", "/data", "-nome", "Leitura"}, "/data"},
		{[]string{"--data=/dados/trabalho", "-grupos"}, "/dados/trabalho"},
		{[]string{"-eu", "data", "-audios", "30"}, dadosPadrao},
		{[]string{"-grupos", "--", "-data", "/x"}, dadosPadrao},
		{[]string{"---data", "/x"}, dadosPadrao},
	}
	for _, c := range casos {
		if got := dadosDosArgs(c.args); got != c.quer {
			t.Errorf("dadosDosArgs(%q) = %q, queria %q", c.args, got, c.quer)
		}
	}
}

func TestArgsDaPonte(t *testing.T) {
	proc := t.TempDir()
	escrever := func(pid string, args ...string) {
		t.Helper()
		if err := os.MkdirAll(filepath.Join(proc, pid), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(proc, pid, "cmdline"), []byte(strings.Join(args, "\x00")+"\x00"), 0o644); err != nil {
			t.Fatal(err)
		}
	}
	// PID 1 é a ponte.
	escrever("1", "/wa-bridge", "-data", "/data")
	if args, ok := argsDaPonte(proc, 99); !ok || dadosDosArgs(args) != "/data" {
		t.Fatalf("PID 1: %v %v", args, ok)
	}
	// Com init: true, o PID 1 é o init; a própria verificação (-saude) é ignorada.
	escrever("1", "/sbin/docker-init", "--", "/wa-bridge", "-data", "/data")
	escrever("7", "/wa-bridge", "-saude")
	escrever("8", "/wa-bridge", "-data", "/dados")
	if args, ok := argsDaPonte(proc, 7); !ok || dadosDosArgs(args) != "/dados" {
		t.Fatalf("init: %v %v", args, ok)
	}
	if err := os.RemoveAll(filepath.Join(proc, "8")); err != nil {
		t.Fatal(err)
	}
	if _, ok := argsDaPonte(proc, 7); ok {
		t.Fatal("sem ponte em execução deveria falhar")
	}
}

func TestPrepararApagaMarcaAntiga(t *testing.T) {
	dados := t.TempDir()
	velho := filepath.Join(dados, arquivoSaude)
	if err := marcarSaude(velho, time.Now()); err != nil {
		t.Fatal(err)
	}
	b, _, err := preparar(context.Background(), opcoes{dados: dados, eu: "Eu"}, waLog.Noop)
	if err != nil {
		t.Fatal(err)
	}
	defer b.db.Close()
	if b.saude != velho {
		t.Fatalf("caminho da marca: %q", b.saude)
	}
	if _, err := os.Stat(velho); err == nil {
		t.Fatal("a marca da execução anterior deveria ter sido apagada")
	}
}
