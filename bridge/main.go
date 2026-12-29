// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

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
	"errors"
	"flag"
	"fmt"
	"io"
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
	midiasDir  string
	midiasDias int
	filaMidias chan pedidoMidia
	saude      string // <data>/saude, marcado enquanto conectado (HEALTHCHECK)
}

func main() {
	dataDir := flag.String("data", dadosPadrao, "pasta dos bancos (sessão e mensagens)")
	ignore := flag.String("ignore", "", "números a ignorar, separados por vírgula (ex.: 5511900000000)")
	logLevel := flag.String("log", "INFO", "nível de log: DEBUG, INFO, WARN, ERROR")
	nome := flag.String("nome", "Leitura", "nome do aparelho em 'Aparelhos conectados'")
	eu := flag.String("eu", "Eu", "como rotular as mensagens enviadas por você (ex.: Imobiliaria, Fulano)")
	grupos := flag.Bool("grupos", false, "também gravar conversas em grupo")
	audios := flag.Int("audios", 0, "baixar as mensagens de voz dos últimos N dias para <data>/audios, para transcrição (0 = não baixar)")
	midias := flag.Int("midias", 0, "baixar fotos, documentos e vídeos dos últimos N dias para <data>/midias, para o Claude ver quando pedido (0 = não baixar)")
	transcricao := flag.String("transcricao", "", "endpoint /v1/audio/transcriptions para transcrever os áudios baixados (exige -audios; chave opcional em WA_TRANSCRICAO_TOKEN)")
	modelo := flag.String("transcricao-modelo", "whisper-1", "modelo pedido ao serviço de transcrição")
	telefone := flag.String("telefone", "", "vincular por código: número com DDI e DDD, só dígitos (ex.: 5511900000000)")
	saude := flag.Bool("saude", false, "só conferir se a ponte em execução está conectada (HEALTHCHECK do contêiner) e sair")
	flag.Parse()

	if *saude {
		os.Exit(modoSaude(*dataDir, flagDefinida(flag.CommandLine, "data"), "/proc", os.Stderr))
	}

	log := waLog.Stdout("bridge", *logLevel, true)
	ctx := context.Background()
	b, device, err := preparar(ctx, opcoes{
		dados: *dataDir, ignorar: *ignore, eu: *eu, grupos: *grupos, audios: *audios, midias: *midias,
		transcricao: *transcricao, tokenTranscricao: os.Getenv("WA_TRANSCRICAO_TOKEN"), modelo: *modelo,
	}, log)
	if err != nil {
		log.Errorf("%v", err)
		os.Exit(1)
	}
	// Nome que aparece em "Aparelhos conectados" no celular.
	store.DeviceProps.Os = proto.String(*nome)

	cli := novoCliente(b, device, waLog.Stdout("client", "WARN", true))

	if cli.Store.ID == nil {
		qrChan, _ := cli.GetQRChannel(ctx)
		if err := cli.Connect(); err != nil {
			log.Errorf("conectando: %v", err)
			os.Exit(1)
		}
		var parear func() (string, error)
		if *telefone != "" {
			parear = func() (string, error) {
				return cli.PairPhone(ctx, *telefone, true, whatsmeow.PairClientChrome, "Chrome (Linux)")
			}
		}
		vinculado, err := acompanharVinculo(qrChan, parear, os.Stdout, log)
		if err != nil {
			log.Errorf("gerando código de pareamento: %v", err)
			os.Exit(1)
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

	defer b.acompanharSaude(ctx, intervaloSaude, func() bool { return cli.IsConnected() && cli.IsLoggedIn() })()

	sig := make(chan os.Signal, 1)
	signal.Notify(sig, os.Interrupt, syscall.SIGTERM)
	<-sig
	cli.Disconnect()
	b.db.Close()
}

type opcoes struct {
	dados, ignorar, eu                    string
	grupos                                bool
	audios, midias                        int
	transcricao, tokenTranscricao, modelo string
}

// preparar cria as pastas, abre os bancos e monta a ponte, sem conectar ao WhatsApp.
func preparar(ctx context.Context, o opcoes, log waLog.Logger) (*bridge, *store.Device, error) {
	if o.transcricao != "" && o.audios <= 0 {
		return nil, nil, errors.New("-transcricao exige -audios N")
	}
	if err := os.MkdirAll(o.dados, 0o750); err != nil {
		return nil, nil, fmt.Errorf("criando pasta: %w", err)
	}
	device, err := abrirSessao(ctx, o.dados)
	if err != nil {
		return nil, nil, err
	}
	db, err := abrirMensagens(o.dados)
	if err != nil {
		return nil, nil, err
	}

	b := &bridge{db: db, log: log, ignored: map[string]bool{}, grupos: o.grupos, eu: o.eu, nomesGrupo: map[string]string{},
		saude: filepath.Join(o.dados, arquivoSaude)}
	// Marca de uma execução anterior não vale: a ponte só fica saudável depois de conectar.
	if err := os.Remove(b.saude); err != nil && !errors.Is(err, os.ErrNotExist) {
		return nil, nil, fmt.Errorf("limpando %s: %w", arquivoSaude, err)
	}
	b.ignorar(o.ignorar)
	if err := b.iniciarOpcionais(o); err != nil {
		return nil, nil, err
	}
	return b, device, nil
}

// abrirSessao abre o banco da sessão (chaves de criptografia do aparelho vinculado), numa pasta
// só do dono (0700): o servidor MCP não consegue lê-la. Nunca copie este arquivo.
func abrirSessao(ctx context.Context, dados string) (*store.Device, error) {
	sessionDir := filepath.Join(dados, "session")
	if err := os.MkdirAll(sessionDir, 0o700); err != nil {
		return nil, fmt.Errorf("criando pasta da sessão: %w", err)
	}
	sessionDSN := "file:" + filepath.Join(sessionDir, "session.db") + "?_pragma=foreign_keys(1)&_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)"
	container, err := sqlstore.New(ctx, "sqlite", sessionDSN, waLog.Stdout("store", "WARN", true))
	if err != nil {
		return nil, fmt.Errorf("abrindo banco da sessão: %w", err)
	}
	device, err := container.GetFirstDevice(ctx)
	if err != nil {
		return nil, fmt.Errorf("lendo aparelho: %w", err)
	}
	return device, nil
}

// abrirMensagens abre o banco das mensagens, lido pelo servidor MCP, e cria as tabelas.
func abrirMensagens(dados string) (*sql.DB, error) {
	msgDSN := "file:" + filepath.Join(dados, "messages.db") + "?_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)"
	db, err := sql.Open("sqlite", msgDSN)
	if err != nil {
		return nil, fmt.Errorf("abrindo banco de mensagens: %w", err)
	}
	if _, err := db.Exec(schema); err != nil {
		return nil, fmt.Errorf("criando tabelas: %w", err)
	}
	return db, nil
}

// ignorar registra os números de -ignorar (separados por vírgula).
func (b *bridge) ignorar(lista string) {
	for _, n := range strings.Split(lista, ",") {
		if n = strings.TrimSpace(n); n != "" {
			b.ignored[n] = true
		}
	}
}

// iniciarOpcionais liga o download de áudios e mídias e a transcrição, quando pedidos.
func (b *bridge) iniciarOpcionais(o opcoes) error {
	if o.audios > 0 {
		if err := b.iniciarAudios(filepath.Join(o.dados, "audios"), o.audios); err != nil {
			return fmt.Errorf("criando pasta de áudios: %w", err)
		}
	}
	if o.midias > 0 {
		if err := b.iniciarMidias(filepath.Join(o.dados, "midias"), o.midias); err != nil {
			return fmt.Errorf("criando pasta de mídias: %w", err)
		}
	}
	if o.transcricao != "" {
		if err := b.iniciarTranscricao(o.transcricao, o.tokenTranscricao, o.modelo); err != nil {
			return fmt.Errorf("transcrição: %w", err)
		}
	}
	return nil
}

// novoCliente cria o cliente do WhatsApp para a ponte, já com o tratador de eventos.
func novoCliente(b *bridge, device *store.Device, log waLog.Logger) *whatsmeow.Client {
	cli := whatsmeow.NewClient(device, log)
	// Não pedir ao celular para reenviar mensagens que falharam ao descriptografar
	// (evita tráfego atípico de um aparelho que só lê).
	cli.AutomaticMessageRerequestFromPhone = false
	// Reconecta sozinho se a internet da VPS oscilar.
	cli.EnableAutoReconnect = true
	b.cli = cli
	cli.AddEventHandler(b.handle)
	return cli
}

// acompanharVinculo mostra o QR code (ou, com parear, o código de 8 letras) até o celular responder.
func acompanharVinculo(eventos <-chan whatsmeow.QRChannelItem, parear func() (string, error), saida io.Writer, log waLog.Logger) (bool, error) {
	codigoPedido, vinculado := false, false
	for evt := range eventos {
		switch evt.Event {
		case "code":
			if parear != nil {
				// O codigo so pode ser pedido depois que a conexao esta pronta (primeiro evento "code").
				if codigoPedido {
					continue
				}
				codigoPedido = true
				code, err := parear()
				if err != nil {
					return false, err
				}
				fmt.Fprintf(saida, "\nNo celular: Aparelhos conectados > Conectar um aparelho > Conectar com número de telefone.\nDigite o código: %s\n(válido por cerca de 2 minutos)\n\n", code)
				continue
			}
			fmt.Fprintln(saida, "\nNo celular: WhatsApp Business > Aparelhos conectados > Conectar um aparelho, e leia o QR code:")
			qrterminal.GenerateHalfBlock(evt.Code, qrterminal.L, saida)
		case "success":
			vinculado = true
			log.Infof("Aparelho vinculado. A sincronização do histórico pode levar alguns minutos.")
		default:
			log.Infof("Vinculação: %s", evt.Event)
		}
	}
	return vinculado, nil
}
