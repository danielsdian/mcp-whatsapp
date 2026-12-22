// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"context"
	"flag"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"go.mau.fi/whatsmeow/types/events"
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

func TestModoSaude(t *testing.T) {
	dados := t.TempDir()
	var saida strings.Builder
	if code := modoSaude(dados, true, t.TempDir(), &saida); code != 1 || !strings.Contains(saida.String(), "ainda não conectou") {
		t.Fatalf("sem marca: %d %q", code, saida.String())
	}
	if err := marcarSaude(filepath.Join(dados, arquivoSaude), time.Now()); err != nil {
		t.Fatal(err)
	}
	saida.Reset()
	if code := modoSaude(dados, true, t.TempDir(), &saida); code != 0 || saida.Len() != 0 {
		t.Fatalf("com marca: %d %q", code, saida.String())
	}
	// Sem -data explícito, o caminho vem da ponte em execução.
	proc := t.TempDir()
	if err := os.MkdirAll(filepath.Join(proc, "1"), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(proc, "1", "cmdline"), []byte("/wa-bridge\x00-data\x00"+dados+"\x00"), 0o644); err != nil {
		t.Fatal(err)
	}
	if code := modoSaude("/nao/existe", false, proc, &saida); code != 0 {
		t.Fatalf("pela ponte em execução: %d %q", code, saida.String())
	}
	saida.Reset()
	if code := modoSaude(dados, false, t.TempDir(), &saida); code != 1 || !strings.Contains(saida.String(), "não encontrado") {
		t.Fatalf("sem ponte: %d %q", code, saida.String())
	}
}

func TestFlagDefinida(t *testing.T) {
	fs := flag.NewFlagSet("t", flag.ContinueOnError)
	fs.String("data", dadosPadrao, "")
	fs.Bool("saude", false, "")
	if err := fs.Parse([]string{"-saude"}); err != nil {
		t.Fatal(err)
	}
	if flagDefinida(fs, "data") || !flagDefinida(fs, "saude") {
		t.Fatal("só -saude foi passada")
	}
}

func TestConectadoMarcaSaudeEAcompanhamento(t *testing.T) {
	dados := t.TempDir()
	b := &bridge{log: waLog.Noop, saude: filepath.Join(dados, arquivoSaude)}
	b.handle(&events.Connected{})
	if err := conferirSaude(b.saude, time.Now(), limiteSaude); err != nil {
		t.Fatalf("o evento Connected deveria marcar: %v", err)
	}
	if err := os.Remove(b.saude); err != nil {
		t.Fatal(err)
	}
	parar := b.acompanharSaude(context.Background(), 10*time.Millisecond, func() bool { return true })
	defer parar()
	prazo := time.Now().Add(2 * time.Second)
	for conferirSaude(b.saude, time.Now(), limiteSaude) != nil {
		if time.Now().After(prazo) {
			t.Fatal("o acompanhamento deveria marcar")
		}
		time.Sleep(10 * time.Millisecond)
	}
	// Sem caminho (ponte montada nos testes antigos), o evento não grava nada.
	(&bridge{log: waLog.Noop}).handle(&events.Connected{})
}

func TestFalhaAoGravarSaudeSoAvisa(t *testing.T) {
	inexistente := filepath.Join(t.TempDir(), "sem-pasta", arquivoSaude)
	(&bridge{log: waLog.Noop, saude: inexistente}).handle(&events.Connected{})
	var avisos atomic.Int32
	ctx, cancelar := context.WithCancel(context.Background())
	feito := make(chan struct{})
	go func() {
		manterSaude(ctx, inexistente, 10*time.Millisecond, func() bool { return true }, func(string, ...any) { avisos.Add(1) })
		close(feito)
	}()
	prazo := time.Now().Add(2 * time.Second)
	for avisos.Load() == 0 && time.Now().Before(prazo) {
		time.Sleep(10 * time.Millisecond)
	}
	cancelar()
	<-feito
	if avisos.Load() == 0 {
		t.Fatal("a falha ao gravar deveria virar aviso no log")
	}
}

func TestPrepararFalhaSeNaoConsegueLimparMarca(t *testing.T) {
	dados := t.TempDir()
	// Uma pasta não vazia no lugar do arquivo impede a remoção.
	if err := os.MkdirAll(filepath.Join(dados, arquivoSaude, "x"), 0o750); err != nil {
		t.Fatal(err)
	}
	if _, _, err := preparar(context.Background(), opcoes{dados: dados, eu: "Eu"}, waLog.Noop); err == nil || !strings.Contains(err.Error(), "limpando") {
		t.Fatalf("deveria falhar ao limpar a marca, veio %v", err)
	}
}
