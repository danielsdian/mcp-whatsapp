// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias

package main

import (
	"context"

	"go.mau.fi/whatsmeow/types"
)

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
