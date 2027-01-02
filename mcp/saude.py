# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""
HEALTHCHECK do contêiner: GET /healthz no próprio servidor, em 127.0.0.1 e sem proxy.

Uso: `python saude.py` (sai com 0 se o servidor responder 200, senão 1). Lê só WA_MCP_PORT,
sem importar config.py, para não depender do segredo nem do OAuth.
"""

from __future__ import annotations

import http.client
import os
import sys


def verificar(porta: int, timeout: float = 4.0) -> bool:
    """Devolve True se GET /healthz em 127.0.0.1:<porta> responder 200."""
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=timeout)
    try:
        conexao.request("GET", "/healthz")
        return conexao.getresponse().status == 200
    except OSError:
        return False
    finally:
        conexao.close()


def main() -> int:
    """Código de saída do HEALTHCHECK: 0 se o servidor responde, 1 caso contrário."""
    try:
        porta = int(os.environ.get("WA_MCP_PORT", "8765"))
    except ValueError:
        return 1
    return 0 if verificar(porta) else 1


if __name__ == "__main__":
    sys.exit(main())
