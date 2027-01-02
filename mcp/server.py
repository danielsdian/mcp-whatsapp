# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""
Servidor MCP SOMENTE LEITURA sobre o banco gravado pelo wa-bridge.

Expõe ao Claude ferramentas para listar conversas e contatos, buscar
mensagens, ler uma conversa e achar a conversa de um telefone vindo de outro
sistema (ex.: o cadastro de pessoas do ERP), em qualquer formato. Abre o SQLite em modo somente leitura (mode=ro): não há como
alterar dados nem enviar mensagens por aqui.

Cada conta (trabalho, pessoal) roda como uma instância separada deste
servidor, com porta, segredo e URL próprios: cada uma vira um conector
diferente no Claude, e você ativa só o que cada Projeto precisa.

Modo local (Claude Desktop): `python server.py --stdio` (ou WA_MCP_TRANSPORT=stdio)
conversa pela entrada e saída padrão; WA_MCP_TOKEN, porta e domínio não são usados.

Variáveis de ambiente:
  WA_CONTA       nome da conta (ex.: trabalho, pessoal)
  WA_EU          rótulo das mensagens enviadas por você (ex.: Imobiliaria, Fulano)
  WA_DB          caminho do messages.db (padrão /var/lib/wa-bridge/messages.db)
  WA_MCP_TOKEN   segredo longo que entra no caminho da URL (obrigatório no HTTP sem OAuth)
  MCP_URL_PUBLICA, MCP_OAUTH_EMISSOR, MCP_OAUTH_USUARIOS  OAuth 2.1 (URL vira /mcp, sem segredo);
                 opcionais MCP_OAUTH_AUDIENCIA, MCP_OAUTH_JWKS_URL, MCP_OAUTH_ESCOPOS (veja DOCKER.md)
  WA_MCP_TRANSPORT  stdio para o modo local (o mesmo que --stdio)
  WA_AUDIOS      pasta dos áudios baixados pela ponte (padrão: audios/ ao lado do banco)
  WA_MIDIAS      pasta das fotos, documentos e vídeos da ponte (-midias); sem ela, não há ver_midia
  WA_TRANSCRICAO_URL     endpoint /v1/audio/transcriptions; sem ele, não há transcrição
  WA_TRANSCRICAO_TOKEN   chave Bearer do serviço de transcrição (opcional)
  WA_TRANSCRICAO_MODELO  modelo pedido ao serviço (padrão whisper-1)
  WA_TRANSCRICAO_TIMEOUT espera mínima em segundos (padrão 120; +3 s por segundo de áudio)
  WA_MCP_HOST    domínio público do conector (ex.: mcp.exemplo.com.br)
  WA_MCP_PORT    porta local (padrão 8765)
  WA_MCP_BIND    interface de escuta (padrão 127.0.0.1; 0.0.0.0 em contêiner)
  MCP_MASK_SENSITIVE  false desliga a máscara de CPF/CNPJ (padrão: ligada)
"""

from __future__ import annotations

import os

import ferramentas_audios
import ferramentas_consulta
import ferramentas_contatos
import ferramentas_midias
import ferramentas_pendencias
from app import mcp
from banco import _db
from config import OAUTH, PORT, STDIO, TOKEN, allowed_hosts
from ferramentas_audios import transcrever_audios
from ferramentas_consulta import buscar_mensagens, ler_conversa, listar_conversas, listar_mensagens_recentes
from ferramentas_contatos import buscar_conversa_por_telefone, listar_contatos
from ferramentas_midias import ver_midia
from ferramentas_pendencias import listar_conversas_sem_resposta, preparar_resposta
from mcp.server.transport_security import TransportSecuritySettings

# Importar os módulos acima registra as ferramentas em `mcp`; os nomes reexportados
# existem para os testes e para quem importa este arquivo.
__all__ = [
    "mcp",
    "_db",
    "ferramentas_audios",
    "ferramentas_consulta",
    "ferramentas_contatos",
    "ferramentas_midias",
    "ferramentas_pendencias",
    "buscar_conversa_por_telefone",
    "buscar_mensagens",
    "listar_conversas_sem_resposta",
    "ler_conversa",
    "listar_contatos",
    "listar_conversas",
    "listar_mensagens_recentes",
    "preparar_resposta",
    "transcrever_audios",
    "ver_midia",
]

if __name__ == "__main__" and STDIO:
    mcp.run(transport="stdio")
elif __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host=os.environ.get("WA_MCP_BIND", "127.0.0.1"),
        port=PORT,
        streamable_http_path="/mcp" if OAUTH else f"/{TOKEN}/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=allowed_hosts,
            allowed_origins=["https://claude.ai", "https://claude.com"],
        ),
    )
