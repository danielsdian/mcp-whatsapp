// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

package main

import (
	"context"
	"os"
	"time"

	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
)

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
		if b.saude != "" {
			if err := marcarSaude(b.saude, time.Now()); err != nil {
				b.log.Warnf("gravando %s: %v", arquivoSaude, err)
			}
		}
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
	if kind == "áudio" {
		b.enfileirarAudio(m.Message, chat.String(), m.Info.ID, m.Info.Timestamp)
	}
	if !m.IsViewOnce {
		b.enfileirarMidia(m.Message, m.Info.ID, m.Info.Timestamp)
	}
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
