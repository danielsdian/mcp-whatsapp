# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Servidor MCP SOMENTE LEITURA sobre o banco gravado pelo wa-bridge.

Expõe ao Claude ferramentas para listar conversas e contatos, buscar
mensagens, ler uma conversa e achar a conversa de um telefone vindo de outro
sistema (ex.: o cadastro de pessoas do ERP), em qualquer formato. Abre o SQLite em modo somente leitura (mode=ro): não há como
alterar dados nem enviar mensagens por aqui.

Cada conta (trabalho, pessoal) roda como uma instância separada deste
servidor, com porta, segredo e URL próprios: cada uma vira um conector
diferente no Claude, e você ativa só o que cada Projeto precisa.

Variáveis de ambiente:
  WA_CONTA       nome da conta (ex.: trabalho, pessoal)
  WA_EU          rótulo das mensagens enviadas por você (ex.: Imobiliaria, Fulano)
  WA_DB          caminho do messages.db (padrão /var/lib/wa-bridge/messages.db)
  WA_MCP_TOKEN   segredo longo que entra no caminho da URL (obrigatório)
  WA_MCP_HOST    domínio público do conector (ex.: mcp.exemplo.com.br)
  WA_MCP_PORT    porta local (padrão 8765)
  WA_MCP_BIND    interface de escuta (padrão 127.0.0.1; 0.0.0.0 em contêiner)
  MCP_MASK_SENSITIVE  false desliga a máscara de CPF/CNPJ (padrão: ligada)
"""

from __future__ import annotations

import os

from mcp.server.transport_security import TransportSecuritySettings

import ferramentas_consulta
import ferramentas_contatos
import ferramentas_pendencias
from app import mcp
from banco import _db
from config import PORT, TOKEN, allowed_hosts
from ferramentas_consulta import buscar_mensagens, ler_conversa, listar_conversas, mensagens_recentes
from ferramentas_contatos import buscar_conversa_por_telefone, listar_contatos
from ferramentas_pendencias import conversas_sem_resposta, preparar_resposta

# Importar os módulos acima registra as ferramentas em `mcp`; os nomes reexportados
# existem para os testes e para quem importa este arquivo.
__all__ = [
    "mcp", "_db", "ferramentas_consulta", "ferramentas_contatos", "ferramentas_pendencias",
    "buscar_conversa_por_telefone", "buscar_mensagens", "conversas_sem_resposta", "ler_conversa",
    "listar_contatos", "listar_conversas", "mensagens_recentes", "preparar_resposta",
]

if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host=os.environ.get("WA_MCP_BIND", "127.0.0.1"),
        port=PORT,
        streamable_http_path=f"/{TOKEN}/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=allowed_hosts,
            allowed_origins=["https://claude.ai", "https://claude.com"],
        ),
    )
