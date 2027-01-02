# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""
Entrada da extensão .mcpb: limpa o ambiente e roda o server.py em stdio.

O Claude Desktop passa cada campo de user_config como variável; um campo opcional em branco
pode chegar vazio ou como o texto literal ${user_config.x}. Os dois viram "ausente", para
valer o padrão do config.py (o mesmo que limparEnvDaExtensao() faz nos conectores Node).
"""

from __future__ import annotations

import os
import re
import runpy
import sys
from pathlib import Path

NAO_PREENCHIDO = re.compile(r"^\$\{user_config\.[^}]*\}$")


def limpar_env(env: dict[str, str]) -> dict[str, str]:
    """Remove de `env` as variáveis em branco ou com o marcador ${user_config.x} não preenchido."""
    for nome, valor in list(env.items()):
        if not valor.strip() or NAO_PREENCHIDO.match(valor.strip()):
            del env[nome]
    return env


if __name__ == "__main__":
    limpar_env(os.environ)  # type: ignore[arg-type]
    os.environ["WA_MCP_TRANSPORT"] = "stdio"
    pasta = Path(__file__).resolve().parent
    sys.path.insert(0, str(pasta))
    sys.argv = [str(pasta / "server.py"), "--stdio"]
    runpy.run_path(str(pasta / "server.py"), run_name="__main__")
