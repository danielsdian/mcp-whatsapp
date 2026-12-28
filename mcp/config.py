# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Configuração lida das variáveis de ambiente e da linha de comando (veja a lista em server.py)."""

from __future__ import annotations

import os
import sys
from zoneinfo import ZoneInfo

from oauth import carregar_oauth

CONTA = os.environ.get("WA_CONTA", "trabalho")
EU = os.environ.get("WA_EU", "Eu")
DB_PATH = os.environ.get("WA_DB", f"/var/lib/wa-bridge/{CONTA}/messages.db")
TOKEN = os.environ.get("WA_MCP_TOKEN", "")
# Modo local (stdio): o Claude Desktop inicia o servidor no computador; sem porta, sem segredo na URL.
STDIO = "--stdio" in sys.argv[1:] or os.environ.get("WA_MCP_TRANSPORT", "").lower() == "stdio"
PUBLIC_HOST = os.environ.get("WA_MCP_HOST", "")
PORT = int(os.environ.get("WA_MCP_PORT", "8765"))
TZ = ZoneInfo("America/Sao_Paulo")
MAX_LINHAS = 2000

# Transcrição de áudios (opcional): endpoint compatível com /v1/audio/transcriptions
# (whisper.cpp, speaches, OpenAI...). Sem URL, a ferramenta não é registrada.
AUDIOS_DIR = os.environ.get("WA_AUDIOS") or os.path.join(os.path.dirname(DB_PATH), "audios")
# Mídias (opcional): pasta <data>/midias que a ponte preenche com -midias. Sem ela, ver_midia não é registrada.
MIDIAS_DIR = os.environ.get("WA_MIDIAS", "")
TRANSCRICAO_URL = os.environ.get("WA_TRANSCRICAO_URL", "")
TRANSCRICAO_TOKEN = os.environ.get("WA_TRANSCRICAO_TOKEN", "")
TRANSCRICAO_MODELO = os.environ.get("WA_TRANSCRICAO_MODELO", "whisper-1")
# Espera mínima pela transcrição, em segundos; áudios longos ganham mais (3 s por segundo de áudio).
TRANSCRICAO_TIMEOUT = int(os.environ.get("WA_TRANSCRICAO_TIMEOUT", "120"))

if TRANSCRICAO_URL and not TRANSCRICAO_URL.startswith(("http://", "https://")):
    sys.exit("WA_TRANSCRICAO_URL precisa começar com http:// ou https://.")

# OAuth 2.1 (opcional, só no HTTP): com MCP_OAUTH_EMISSOR a URL fica /mcp, sem segredo no caminho.
try:
    OAUTH = None if STDIO else carregar_oauth(os.environ)
except ValueError as erro:
    sys.exit(str(erro))

if not STDIO and not OAUTH and len(TOKEN) < 32:
    sys.exit(
        "Defina WA_MCP_TOKEN com pelo menos 32 caracteres (ex.: openssl rand -hex 32) ou configure o OAuth (MCP_OAUTH_EMISSOR)."
    )

if OAUTH and not PUBLIC_HOST:
    PUBLIC_HOST = OAUTH.host

allowed_hosts = ["127.0.0.1:*", "localhost:*"]
if PUBLIC_HOST:
    allowed_hosts += [PUBLIC_HOST, f"{PUBLIC_HOST}:*"]

DESCRICOES = {
    "trabalho": "WhatsApp do trabalho da imobiliária: conversas com inquilinos, proprietários e interessados.",
    "pessoal": "WhatsApp pessoal do dono da conta.",
}
# Descrição própria da conta (ex.: "WhatsApp do financeiro: boletos e repasses."), para contas além das duas acima.
DESCRICAO = os.environ.get("WA_DESCRICAO", "").strip()
