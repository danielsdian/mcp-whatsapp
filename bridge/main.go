// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

// wa-bridge: ponte SOMENTE LEITURA entre o WhatsApp e um banco SQLite.
//
// Este programa se vincula ao número como um "aparelho conectado" (igual ao
// WhatsApp Web) e apenas GRAVA as mensagens de conversas 1:1. Ele não contém
// nenhuma chamada de envio: não envia mensagens, não marca como lida e não
// publica presença ("online"/"digitando"). Canais e status são ignorados;
// grupos só entram com -grupos.
//
// Cada conta (ex.: trabalho, pessoal) roda como uma instância separada, com
// sua própria pasta de dados:
//
//	wa-bridge -data /var/lib/wa-bridge/trabalho -nome "Leitura" -eu Imobiliaria
//
// Para vincular: sem -telefone, mostra um QR code no terminal; com
// -telefone 5511XXXXXXXXX, mostra um código de 8 letras para digitar no celular
// (Aparelhos conectados > Conectar um aparelho > Conectar com número de telefone).
package main

import (
	"context"
	"database/sql"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"

	"github.com/mdp/qrterminal/v3"
	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/store"
	"go.mau.fi/whatsmeow/store/sqlstore"
	waLog "go.mau.fi/whatsmeow/util/log"
	"google.golang.org/protobuf/proto"
	_ "modernc.org/sqlite"
)

type bridge struct {
	cli        *whatsmeow.Client
	db         *sql.DB
	log        waLog.Logger
	ignored    map[string]bool
	grupos     bool
	eu         string
	nomesGrupo map[string]string
	audiosDir  string
	audiosDias int
	filaAudios chan pedidoAudio
	transcr    *transcritor
}

func main() {
	dataDir := flag.String("data", "/var/lib/wa-bridge", "pasta dos bancos (sessão e mensagens)")
	ignore := flag.String("ignore", "", "números a ignorar, separados por vírgula (ex.: 5511900000000)")
	logLevel := flag.String("log", "INFO", "nível de log: DEBUG, INFO, WARN, ERROR")
	nome := flag.String("nome", "Leitura", "nome do aparelho em 'Aparelhos conectados'")
	eu := flag.String("eu", "Eu", "como rotular as mensagens enviadas por você (ex.: Imobiliaria, Fulano)")
	grupos := flag.Bool("grupos", false, "também gravar conversas em grupo")
	audios := flag.Int("audios", 0, "baixar as mensagens de voz dos últimos N dias para <data>/audios, para transcrição (0 = não baixar)")
	transcricao := flag.String("transcricao", "", "endpoint /v1/audio/transcriptions para transcrever os áudios baixados (exige -audios; chave opcional em WA_TRANSCRICAO_TOKEN)")
	modelo := flag.String("transcricao-modelo", "whisper-1", "modelo pedido ao serviço de transcrição")
	telefone := flag.String("telefone", "", "vincular por código: número com DDI e DDD, só dígitos (ex.: 5511900000000)")
	flag.Parse()

	log := waLog.Stdout("bridge", *logLevel, true)
	if err := os.MkdirAll(*dataDir, 0o750); err != nil {
		log.Errorf("criando pasta: %v", err)
		os.Exit(1)
	}
	ctx := context.Background()

	// Banco da sessão (chaves de criptografia do aparelho vinculado), numa pasta
	// só do dono (0700): o servidor MCP não consegue lê-la. Nunca copie este arquivo.
	sessionDir := filepath.Join(*dataDir, "session")
	if err := os.MkdirAll(sessionDir, 0o700); err != nil {
		log.Errorf("criando pasta da sessão: %v", err)
		os.Exit(1)
	}
	sessionDSN := "file:" + filepath.Join(sessionDir, "session.db") + "?_pragma=foreign_keys(1)&_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)"
	container, err := sqlstore.New(ctx, "sqlite", sessionDSN, waLog.Stdout("store", "WARN", true))
	if err != nil {
		log.Errorf("abrindo banco da sessão: %v", err)
		os.Exit(1)
	}
	device, err := container.GetFirstDevice(ctx)
	if err != nil {
		log.Errorf("lendo aparelho: %v", err)
		os.Exit(1)
	}
	// Nome que aparece em "Aparelhos conectados" no celular.
	store.DeviceProps.Os = proto.String(*nome)

	// Banco das mensagens, lido pelo servidor MCP.
	msgDSN := "file:" + filepath.Join(*dataDir, "messages.db") + "?_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)"
	db, err := sql.Open("sqlite", msgDSN)
	if err != nil {
		log.Errorf("abrindo banco de mensagens: %v", err)
		os.Exit(1)
	}
	if _, err := db.Exec(schema); err != nil {
		log.Errorf("criando tabelas: %v", err)
		os.Exit(1)
	}

	b := &bridge{db: db, log: log, ignored: map[string]bool{}, grupos: *grupos, eu: *eu, nomesGrupo: map[string]string{}}
	for _, n := range strings.Split(*ignore, ",") {
		if n = strings.TrimSpace(n); n != "" {
			b.ignored[n] = true
		}
	}

	if *audios > 0 {
		if err := b.iniciarAudios(filepath.Join(*dataDir, "audios"), *audios); err != nil {
			log.Errorf("criando pasta de áudios: %v", err)
			os.Exit(1)
		}
	}
	if *transcricao != "" {
		if *audios <= 0 {
			log.Errorf("-transcricao exige -audios N")
			os.Exit(1)
		}
		if err := b.iniciarTranscricao(*transcricao, os.Getenv("WA_TRANSCRICAO_TOKEN"), *modelo); err != nil {
			log.Errorf("transcrição: %v", err)
			os.Exit(1)
		}
	}

	cli := whatsmeow.NewClient(device, waLog.Stdout("client", "WARN", true))
	// Não pedir ao celular para reenviar mensagens que falharam ao descriptografar
	// (evita tráfego atípico de um aparelho que só lê).
	cli.AutomaticMessageRerequestFromPhone = false
	// Reconecta sozinho se a internet da VPS oscilar.
	cli.EnableAutoReconnect = true
	b.cli = cli
	cli.AddEventHandler(b.handle)

	if cli.Store.ID == nil {
		qrChan, _ := cli.GetQRChannel(ctx)
		if err := cli.Connect(); err != nil {
			log.Errorf("conectando: %v", err)
			os.Exit(1)
		}
		codigoPedido, vinculado := false, false
		for evt := range qrChan {
			switch evt.Event {
			case "code":
				if *telefone != "" {
					// O codigo so pode ser pedido depois que a conexao esta pronta (primeiro evento "code").
					if codigoPedido {
						continue
					}
					codigoPedido = true
					code, err := cli.PairPhone(ctx, *telefone, true, whatsmeow.PairClientChrome, "Chrome (Linux)")
					if err != nil {
						log.Errorf("gerando código de pareamento: %v", err)
						os.Exit(1)
					}
					fmt.Printf("\nNo celular: Aparelhos conectados > Conectar um aparelho > Conectar com número de telefone.\nDigite o código: %s\n(válido por cerca de 2 minutos)\n\n", code)
					continue
				}
				fmt.Println("\nNo celular: WhatsApp Business > Aparelhos conectados > Conectar um aparelho, e leia o QR code:")
				qrterminal.GenerateHalfBlock(evt.Code, qrterminal.L, os.Stdout)
			case "success":
				vinculado = true
				log.Infof("Aparelho vinculado. A sincronização do histórico pode levar alguns minutos.")
			default:
				log.Infof("Vinculação: %s", evt.Event)
			}
		}
		if !vinculado {
			log.Errorf("Aparelho não vinculado (código expirado ou recusado). Rode o vínculo de novo.")
			cli.Disconnect()
			os.Exit(3)
		}
	} else if err := cli.Connect(); err != nil {
		log.Errorf("conectando: %v", err)
		os.Exit(1)
	}

	sig := make(chan os.Signal, 1)
	signal.Notify(sig, os.Interrupt, syscall.SIGTERM)
	<-sig
	cli.Disconnect()
	db.Close()
}
