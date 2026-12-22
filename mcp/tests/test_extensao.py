# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Extensão .mcpb: manifesto coerente com o config.py e limpeza do ambiente."""

import importlib.util
import json
import re
from pathlib import Path

PASTA = Path(__file__).resolve().parents[2]


def _iniciar():
    spec = importlib.util.spec_from_file_location("iniciar", PASTA / "extensao" / "iniciar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_limpa_campos_vazios_e_nao_substituidos():
    env = {"A": "", "B": " ", "C": "${user_config.conta}", "D": "valor", "E": "x${user_config.y}"}
    assert _iniciar().limpar_env(env) == {"D": "valor", "E": "x${user_config.y}"}


def test_manifesto_coerente():
    m = json.loads((PASTA / "manifest.json").read_text(encoding="utf-8"))
    assert m["version"] == (PASTA / "version.txt").read_text(encoding="utf-8").strip()
    config = (PASTA / "mcp" / "config.py").read_text(encoding="utf-8")
    env = dict(m["server"]["mcp_config"]["env"])
    assert env.pop("WA_MCP_TRANSPORT") == "stdio"
    usados = set()
    for variavel, valor in env.items():
        assert f'"{variavel}"' in config, f"{variavel} não é lida pelo config.py"
        chave = re.fullmatch(r"\$\{user_config\.(\w+)\}", valor).group(1)
        assert chave in m["user_config"], f"{variavel} sem campo em user_config"
        usados.add(chave)
    for chave, campo in m["user_config"].items():
        assert chave in usados, f"{chave} não chega ao servidor"
        if "token" in chave:
            assert campo.get("sensitive"), f"{chave} deve ser sensitive"


def test_versao_anunciada_no_handshake(server):
    """serverInfo.version é a do conector (version.txt), não a do SDK nem vazia."""
    versao = (PASTA / "version.txt").read_text(encoding="utf-8").strip()
    assert server.mcp.version == versao


def test_imagem_copia_todos_os_modulos():
    """Módulo novo fora do COPY do Dockerfile quebra a imagem com ModuleNotFoundError."""
    copy = next(
        linha
        for linha in (PASTA / "mcp" / "Dockerfile").read_text(encoding="utf-8").splitlines()
        if linha.startswith("COPY ") and linha.rstrip().endswith("./") and ".py" in linha
    )
    copiados = set(copy.split()[1:-1])
    modulos = {p.name for p in (PASTA / "mcp").glob("*.py")}
    assert modulos <= copiados, f"faltam no COPY do Dockerfile: {sorted(modulos - copiados)}"
