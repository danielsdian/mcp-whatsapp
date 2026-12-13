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
	"time"

	"github.com/mdp/qrterminal/v3"
	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/store"
	"go.mau.fi/whatsmeow/store/sqlstore"
	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
	waLog "go.mau.fi/whatsmeow/util/log"
	"google.golang.org/protobuf/proto"
	_ "modernc.org/sqlite"
)

const schema = `
CREATE TABLE IF NOT EXISTS chats (
	jid          TEXT PRIMARY KEY,
	name         TEXT,
	last_message INTEGER
);
CREATE TABLE IF NOT EXISTS messages (
	id         TEXT NOT NULL,
	chat_jid   TEXT NOT NULL,
	sender     TEXT,
	from_me    INTEGER NOT NULL,
	timestamp  INTEGER NOT NULL,
	kind       TEXT NOT NULL,
	text       TEXT,
	PRIMARY KEY (chat_jid, id)
);
CREATE INDEX IF NOT EXISTS idx_messages_chat_ts ON messages(chat_jid, timestamp);
CREATE INDEX IF NOT EXISTS idx_messages_ts ON messages(timestamp);
`

type bridge struct {
	cli        *whatsmeow.Client
	db         *sql.DB
	log        waLog.Logger
	ignored    map[string]bool
	grupos     bool
	eu         string
	nomesGrupo map[string]string
}

func main() {
	dataDir := flag.String("data", "/var/lib/wa-bridge", "pasta dos bancos (sessão e mensagens)")
	ignore := flag.String("ignore", "", "números a ignorar, separados por vírgula (ex.: 5511900000000)")
	logLevel := flag.String("log", "INFO", "nível de log: DEBUG, INFO, WARN, ERROR")
	nome := flag.String("nome", "Leitura", "nome do aparelho em 'Aparelhos conectados'")
	eu := flag.String("eu", "Eu", "como rotular as mensagens enviadas por você (ex.: Imobiliaria, Fulano)")
	grupos := flag.Bool("grupos", false, "também gravar conversas em grupo")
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

func (b *bridge) handle(evt any) {
	switch v := evt.(type) {
	case *events.Message:
		b.saveMessage(v)
	case *events.HistorySync:
		b.saveHistory(v)
	case *events.LoggedOut:
		b.log.Warnf("Aparelho desvinculado pelo celular (motivo: %v). Apague a pasta session/ e vincule de novo se quiser retomar.", v.Reason)
		os.Exit(2)
	case *events.Connected:
		b.log.Infof("Conectado ao WhatsApp (somente leitura).")
	}
}

// chatAllowed aceita conversas 1:1 com pessoas e, se -grupos, grupos.
// Canais, status e listas de transmissão nunca entram.
func (b *bridge) chatAllowed(chat types.JID) bool {
	switch chat.Server {
	case types.DefaultUserServer, types.HiddenUserServer:
		return !b.ignored[chat.User]
	case types.GroupServer:
		return b.grupos
	}
	return false
}

func (b *bridge) saveMessage(m *events.Message) {
	chat := m.Info.Chat
	// Conversas com JID oculto (@lid): tenta converter para o número de telefone.
	if chat.Server == types.HiddenUserServer {
		if pn, err := b.cli.Store.LIDs.GetPNForLID(context.Background(), chat); err == nil && !pn.IsEmpty() {
			chat = pn
		}
	}
	if !b.chatAllowed(chat) {
		return
	}
	kind, text := describe(m.Message)
	if kind == "" {
		return // reações, confirmações e mensagens de protocolo não interessam
	}
	isGroup := chat.Server == types.GroupServer
	sender := "contato"
	if m.Info.IsFromMe {
		sender = b.eu
	} else if isGroup {
		sender = b.personName(m.Info.Sender, m.Info.PushName)
	} else if m.Info.PushName != "" {
		sender = m.Info.PushName
	}
	chatName := ""
	if isGroup {
		chatName = b.groupName(chat, "")
	} else {
		chatName = b.contactName(chat, m.Info.IsFromMe, m.Info.PushName)
	}
	b.store(chat, m.Info.ID, sender, m.Info.IsFromMe, m.Info.Timestamp, kind, text, chatName)
}

// personName: nome na agenda, senão nome de perfil, senão o número.
func (b *bridge) personName(jid types.JID, pushName string) string {
	if c, err := b.cli.Store.Contacts.GetContact(context.Background(), jid); err == nil && c.Found && c.FullName != "" {
		return c.FullName
	}
	if pushName != "" {
		return pushName
	}
	return jid.User
}

// groupName usa o nome vindo do histórico; senão consulta o grupo uma única vez por execução.
func (b *bridge) groupName(chat types.JID, hint string) string {
	if hint != "" {
		b.nomesGrupo[chat.String()] = hint
		return hint
	}
	if n, ok := b.nomesGrupo[chat.String()]; ok {
		return n
	}
	n := ""
	if info, err := b.cli.GetGroupInfo(context.Background(), chat); err == nil {
		n = info.Name
	}
	b.nomesGrupo[chat.String()] = n
	return n
}

func (b *bridge) saveHistory(h *events.HistorySync) {
	if h.Data == nil {
		return
	}
	count := 0
	for _, conv := range h.Data.GetConversations() {
		chat, err := types.ParseJID(conv.GetID())
		if err != nil {
			continue
		}
		if chat.Server == types.GroupServer && conv.GetName() != "" {
			b.nomesGrupo[chat.String()] = conv.GetName()
		}
		for _, hm := range conv.GetMessages() {
			evt, err := b.cli.ParseWebMessage(chat, hm.GetMessage())
			if err != nil {
				continue
			}
			b.saveMessage(evt)
			count++
		}
	}
	b.log.Infof("Histórico: %d mensagens processadas (lote %s)", count, h.Data.GetSyncType().String())
}

func (b *bridge) store(chat types.JID, id, sender string, fromMe bool, ts time.Time, kind, text, name string) {
	_, err := b.db.Exec(`INSERT OR IGNORE INTO messages (id, chat_jid, sender, from_me, timestamp, kind, text)
		VALUES (?, ?, ?, ?, ?, ?, ?)`, id, chat.String(), sender, fromMe, ts.Unix(), kind, text)
	if err != nil {
		b.log.Warnf("gravando mensagem: %v", err)
		return
	}
	_, err = b.db.Exec(`INSERT INTO chats (jid, name, last_message) VALUES (?, ?, ?)
		ON CONFLICT(jid) DO UPDATE SET
			name = COALESCE(NULLIF(excluded.name, ''), chats.name),
			last_message = MAX(COALESCE(chats.last_message, 0), excluded.last_message)`,
		chat.String(), name, ts.Unix())
	if err != nil {
		b.log.Warnf("gravando conversa: %v", err)
	}
}

// contactName usa o nome salvo na agenda do celular; senão, o nome de perfil do cliente.
func (b *bridge) contactName(chat types.JID, fromMe bool, pushName string) string {
	if c, err := b.cli.Store.Contacts.GetContact(context.Background(), chat); err == nil && c.Found {
		if c.FullName != "" {
			return c.FullName
		}
		if c.BusinessName != "" {
			return c.BusinessName
		}
		if c.PushName != "" {
			return c.PushName
		}
	}
	if !fromMe {
		return pushName
	}
	return ""
}

// describe devolve o tipo e o texto legível de uma mensagem. Mídia não é baixada:
// grava-se só a legenda e o nome do arquivo.
func describe(msg *waE2E.Message) (kind, text string) {
	if msg == nil {
		return "", ""
	}
	if e := msg.GetEphemeralMessage(); e != nil {
		return describe(e.GetMessage())
	}
	if v := msg.GetViewOnceMessage(); v != nil {
		return describe(v.GetMessage())
	}
	if e := msg.GetEditedMessage(); e != nil {
		k, t := describe(e.GetMessage())
		return k, "[editada] " + t
	}
	switch {
	case msg.GetConversation() != "":
		return "texto", msg.GetConversation()
	case msg.GetExtendedTextMessage() != nil:
		return "texto", msg.GetExtendedTextMessage().GetText()
	case msg.GetImageMessage() != nil:
		return "imagem", msg.GetImageMessage().GetCaption()
	case msg.GetVideoMessage() != nil:
		return "vídeo", msg.GetVideoMessage().GetCaption()
	case msg.GetAudioMessage() != nil:
		return "áudio", "[mensagem de voz, não transcrita]"
	case msg.GetDocumentMessage() != nil:
		d := msg.GetDocumentMessage()
		return "documento", strings.TrimSpace(d.GetFileName() + " " + d.GetCaption())
	case msg.GetLocationMessage() != nil:
		l := msg.GetLocationMessage()
		return "localização", strings.TrimSpace(l.GetName() + " " + l.GetAddress())
	case msg.GetContactMessage() != nil:
		return "contato", msg.GetContactMessage().GetDisplayName()
	case msg.GetStickerMessage() != nil:
		return "figurinha", ""
	}
	return "", ""
}
