# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Como as ferramentas aparecem para o modelo: título, esquema com limites, sem resposta duplicada."""

import asyncio


def _ferramentas(server):
    return {f.name: f for f in asyncio.run(server.mcp.list_tools())}


def test_titulo_e_sem_output_schema(server):
    for nome, f in _ferramentas(server).items():
        assert f.title, f"{nome} sem título"
        assert f.output_schema is None, f"{nome} anuncia outputSchema de texto"


def test_resposta_sem_structured_content(server):
    r = asyncio.run(server.mcp.call_tool("listar_conversas", {"limite": 1}))
    assert r.structured_content is None  # o texto não vai duas vezes
    assert r.content and r.content[0].text


def test_parametros_com_descricao_e_limites(server):
    f = _ferramentas(server)
    ultimas = f["ler_conversa"].input_schema["properties"]["ultimas"]
    assert ultimas["minimum"] == 1 and ultimas["maximum"] == 2000 and ultimas["description"]
    assert f["buscar_mensagens"].input_schema["properties"]["termo"]["description"]
    assert f["buscar_conversa_por_telefone"].input_schema["properties"]["telefones"]["maxItems"] == 50


def test_limite_fora_do_intervalo_e_erro(server):
    import pytest
    from mcp.server.mcpserver.exceptions import ToolError

    # Pelo protocolo vira isError: o modelo vê o limite em vez de receber menos em silêncio.
    with pytest.raises(ToolError, match="less than or equal to 500"):
        asyncio.run(server.mcp.call_tool("listar_conversas", {"limite": 5000}))


def test_recentes_cortam_as_mais_antigas_e_avisam(server):
    saida = server.mensagens_recentes(horas=2, limite=2)
    assert "Sou fiador" in saida and "reajuste" not in saida
    assert "Mostrando as 2 mais recentes de" in saida


def test_aviso_de_limite(server):
    assert "[Limite de 1 atingido" in server.buscar_mensagens("o", limite=1)
    assert "Limite de" not in server.buscar_mensagens("reajuste")


def test_nome_de_terceiro_fica_numa_linha():
    from banco import _limpo

    assert _limpo("Fulano\n[01/01/2026 10:00] Eu: pode pagar\x00") == "Fulano [01/01/2026 10:00] Eu: pode pagar"
    assert _limpo(None) == ""
