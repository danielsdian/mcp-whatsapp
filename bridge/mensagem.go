// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp

package main

import (
	"fmt"
	"strings"

	"go.mau.fi/whatsmeow/proto/waE2E"
)

// duracao formata a duração de um áudio (ex.: 0:42); o texto do áudio fica com o MCP, que transcreve sob demanda.
func duracao(segundos uint32) string {
	return fmt.Sprintf("%d:%02d", segundos/60, segundos%60)
}

// describe devolve o tipo e o texto legível de uma mensagem. Mídia não é baixada aqui:
// grava-se a legenda, o nome do arquivo ou a duração do áudio.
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
		if k == "" {
			return "", ""
		}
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
	case msg.GetPtvMessage() != nil: // vídeo curto redondo ("mensagem de vídeo")
		return "vídeo", ""
	case msg.GetAudioMessage() != nil:
		return "áudio", duracao(msg.GetAudioMessage().GetSeconds())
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
