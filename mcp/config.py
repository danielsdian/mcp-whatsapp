# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Configuração lida das variáveis de ambiente (veja a lista em server.py)."""

from __future__ import annotations

import os
import sys
from zoneinfo import ZoneInfo

CONTA = os.environ.get("WA_CONTA", "trabalho")
EU = os.environ.get("WA_EU", "Eu")
DB_PATH = os.environ.get("WA_DB", f"/var/lib/wa-bridge/{CONTA}/messages.db")
TOKEN = os.environ.get("WA_MCP_TOKEN", "")
PUBLIC_HOST = os.environ.get("WA_MCP_HOST", "")
PORT = int(os.environ.get("WA_MCP_PORT", "8765"))
TZ = ZoneInfo("America/Sao_Paulo")
MAX_LINHAS = 2000

if len(TOKEN) < 32:
    sys.exit("Defina WA_MCP_TOKEN com pelo menos 32 caracteres (ex.: openssl rand -hex 32).")

allowed_hosts = ["127.0.0.1:*", "localhost:*"]
if PUBLIC_HOST:
    allowed_hosts += [PUBLIC_HOST, f"{PUBLIC_HOST}:*"]

DESCRICOES = {
    "trabalho": "WhatsApp do trabalho da imobiliária: conversas com inquilinos, proprietários e interessados.",
    "pessoal": "WhatsApp pessoal do dono da conta.",
}
