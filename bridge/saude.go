// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

// Verificação de saúde para o HEALTHCHECK do contêiner. A imagem é distroless (sem shell nem
// curl) e a ponte não tem porta, então ela própria marca <data>/saude enquanto está conectada
// e vinculada, e `wa-bridge -saude` confere se a marca é recente. O arquivo não guarda nada
// além da hora da última marca.

import (
	"context"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

const (
	arquivoSaude   = "saude"
	intervaloSaude = 30 * time.Second
	// Folga para a reconexão automática: só fica unhealthy depois de uns minutos sem conexão.
	limiteSaude = 3 * time.Minute
	dadosPadrao = "/var/lib/wa-bridge"
)

// marcarSaude grava a hora atual em caminho (a hora de modificação é o que conta).
func marcarSaude(caminho string, agora time.Time) error {
	return os.WriteFile(caminho, []byte(strconv.FormatInt(agora.Unix(), 10)+"\n"), 0o640)
}

// manterSaude marca a saúde a cada intervalo enquanto conectado() for verdadeiro, até ctx acabar.
func manterSaude(ctx context.Context, caminho string, intervalo time.Duration, conectado func() bool, log func(string, ...any)) {
	t := time.NewTicker(intervalo)
	defer t.Stop()
	for {
		if conectado() {
			if err := marcarSaude(caminho, time.Now()); err != nil {
				log("gravando %s: %v", arquivoSaude, err)
			}
		}
		select {
		case <-ctx.Done():
			return
		case <-t.C:
		}
	}
}

// conferirSaude devolve erro se a marca não existe ou é mais velha que limite.
func conferirSaude(caminho string, agora time.Time, limite time.Duration) error {
	info, err := os.Stat(caminho)
	if err != nil {
		return fmt.Errorf("a ponte ainda não conectou ao WhatsApp (%s ausente)", arquivoSaude)
	}
	if idade := agora.Sub(info.ModTime()); idade > limite {
		return fmt.Errorf("sem conexão com o WhatsApp há %s", idade.Round(time.Second))
	}
	return nil
}

// dadosDosArgs acha o valor de -data (ou --data, -data=, --data=) nos argumentos da ponte.
func dadosDosArgs(args []string) string {
	dados := dadosPadrao
	for i := 0; i < len(args); i++ {
		a := args[i]
		if a == "--" {
			break
		}
		nome := strings.TrimLeft(a, "-")
		if hifens := len(a) - len(nome); hifens == 0 || hifens > 2 {
			continue
		}
		if v, ok := strings.CutPrefix(nome, "data="); ok {
			dados = v
		} else if nome == "data" && i+1 < len(args) {
			dados = args[i+1]
			i++
		}
	}
	return dados
}

// argsDaPonte devolve os argumentos da ponte em execução, lidos de <proc>/<pid>/cmdline: o PID 1
// quando ele é a ponte, senão o primeiro outro processo wa-bridge (contêiner com init: true).
func argsDaPonte(proc string, proprio int) ([]string, bool) {
	ler := func(pid string) ([]string, bool) {
		bruto, err := os.ReadFile(filepath.Join(proc, pid, "cmdline"))
		if err != nil || len(bruto) == 0 {
			return nil, false
		}
		args := strings.Split(strings.TrimRight(string(bruto), "\x00"), "\x00")
		if filepath.Base(args[0]) != "wa-bridge" {
			return nil, false
		}
		for _, a := range args[1:] {
			if strings.TrimLeft(a, "-") == "saude" {
				return nil, false
			}
		}
		return args[1:], true
	}
	if args, ok := ler("1"); ok {
		return args, true
	}
	entradas, err := os.ReadDir(proc)
	if err != nil {
		return nil, false
	}
	for _, e := range entradas {
		pid, err := strconv.Atoi(e.Name())
		if err != nil || pid == 1 || pid == proprio {
			continue
		}
		if args, ok := ler(e.Name()); ok {
			return args, true
		}
	}
	return nil, false
}

// acompanharSaude marca a saúde em segundo plano enquanto conectado() for verdadeiro; a função
// devolvida para a marcação.
func (b *bridge) acompanharSaude(ctx context.Context, intervalo time.Duration, conectado func() bool) func() {
	ctx, parar := context.WithCancel(ctx)
	go manterSaude(ctx, b.saude, intervalo, conectado, b.log.Warnf)
	return parar
}

// flagDefinida diz se a flag nome foi passada na linha de comando (não só o padrão).
func flagDefinida(fs *flag.FlagSet, nome string) bool {
	definida := false
	fs.Visit(func(f *flag.Flag) { definida = definida || f.Name == nome })
	return definida
}

// modoSaude roda o -saude: escreve o motivo em saida e devolve o código de saída (0 ou 1).
func modoSaude(dados string, explicito bool, proc string, saida io.Writer) int {
	if err := verificarSaude(dados, explicito, proc); err != nil {
		fmt.Fprintln(saida, err)
		return 1
	}
	return 0
}

// verificarSaude confere a marca em dados ou, sem -data explícito, no -data da ponte em execução.
func verificarSaude(dados string, explicito bool, proc string) error {
	if !explicito {
		args, ok := argsDaPonte(proc, os.Getpid())
		if !ok {
			return fmt.Errorf("processo da ponte não encontrado")
		}
		dados = dadosDosArgs(args)
	}
	return conferirSaude(filepath.Join(dados, arquivoSaude), time.Now(), limiteSaude)
}
