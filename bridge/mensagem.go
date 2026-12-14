// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"strings"

	"go.mau.fi/whatsmeow/proto/waE2E"
)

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
