# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Como as ferramentas aparecem para o modelo: título, esquemas de entrada e de saída, structuredContent."""

import asyncio

import pytest


def _ferramentas(server):
    return {f.name: f for f in asyncio.run(server.mcp.list_tools())}


def _chamar(server, nome, args):
    return asyncio.run(server.mcp.call_tool(nome, args))


def test_titulo_e_output_schema_em_todas(server):
    ferramentas = _ferramentas(server)
    assert len(ferramentas) == 10  # com WA_TRANSCRICAO_URL e WA_MIDIAS, as opcionais também são registradas
    for nome, f in ferramentas.items():
        assert f.title, f"{nome} sem título"
        if nome == "ver_midia":  # devolve imagem: sem outputSchema (veja app.ferramenta_com_imagens)
            assert f.output_schema is None
            continue
        esquema = f.output_schema
        assert esquema and esquema["type"] == "object", f"{nome} sem outputSchema"
        assert "aviso" in esquema["properties"], f"{nome}: a resposta sem resultado precisa caber no esquema"
        assert not esquema.get("required"), f"{nome}: todo campo de topo precisa de padrão"


CHAMADAS = [
    ("listar_conversas", {"limite": 2}, "conversas"),
    ("ler_conversa", {"contato": "Inquilino Teste"}, "mensagens"),
    ("buscar_mensagens", {"termo": "reajuste"}, "mensagens"),
    ("listar_mensagens_recentes", {"horas": 2}, "mensagens"),
    ("buscar_conversa_por_telefone", {"telefones": ["(11) 90000-0001", "123"], "mensagens": 1}, "resultados"),
    ("listar_contatos", {"limite": 2}, "contatos"),
    ("listar_conversas_sem_resposta", {}, "conversas"),
    ("preparar_resposta", {"contato": "5511900000001", "texto": "Olá"}, "link"),
    ("transcrever_audios", {"ids": ["AUDIO3", "AUDIO2", "x y"]}, "audios"),
]


@pytest.mark.parametrize(("nome", "args", "campo"), CHAMADAS)
def test_structured_content_bate_com_o_texto(server, nome, args, campo):
    r = _chamar(server, nome, args)
    assert not r.is_error
    assert r.content and r.content[0].text  # o texto continua sendo a resposta principal
    assert r.structured_content and r.structured_content.get(campo), r.structured_content


def test_descricao_sem_quebra_no_meio_das_frases(server):
    for nome, f in _ferramentas(server).items():
        paragrafos = f.description.split("\n\n")
        assert all(p and "\n" not in p and p == p.strip() for p in paragrafos), f"{nome}: linha quebrada"
        # Só as quebras mudam: o texto é o mesmo da docstring.
        assert f.description.split() == getattr(server, nome).__doc__.split(), nome


def test_output_schema_sem_docstring_das_classes(server):
    for nome, f in _ferramentas(server).items():
        if f.output_schema:
            esquemas = [f.output_schema, *f.output_schema.get("$defs", {}).values()]
            assert not any("description" in e for e in esquemas), nome


def test_sem_resultado_vira_aviso(server):
    r = _chamar(server, "buscar_mensagens", {"termo": "nada-disso-existe"})
    assert r.structured_content == {"aviso": r.content[0].text}


def test_contato_ambiguo_traz_opcoes(server):
    r = _chamar(server, "ler_conversa", {"contato": "Teste"})
    dados = r.structured_content
    assert dados["aviso"].startswith("Mais de uma conversa") and "mensagens" not in dados or not dados["mensagens"]
    assert {o["nome"] for o in dados["opcoes"]} >= {"Inquilino Teste", "Proprietária Teste"}


def test_campos_estruturados_detalhados(server):
    pendentes = _chamar(server, "listar_conversas_sem_resposta", {}).structured_content["conversas"]
    assert all(p["pendentes"] >= 1 and p["ultima"]["data"] for p in pendentes)
    rascunho = _chamar(server, "preparar_resposta", {"contato": "5511900000001", "texto": "Olá"}).structured_content
    assert rascunho["enviado"] is False and rascunho["link"].startswith("https://wa.me/5511900000001?text=")
    telefones = _chamar(
        server, "buscar_conversa_por_telefone", {"telefones": ["(11) 90000-0001", "123"]}
    ).structured_content["resultados"]
    assert {t["situacao"] for t in telefones} == {"encontrada", "inválido"}
    audios = _chamar(server, "transcrever_audios", {"ids": ["AUDIO3", "x y"]}).structured_content["audios"]
    assert audios[0]["texto"] and "erro" not in audios[0]
    assert audios[1] == {"id": "x y", "erro": "id inválido."}


def test_mascara_vale_no_structured_content(server):
    for nome, args in [
        ("ler_conversa", {"contato": "Inquilino Teste"}),
        ("buscar_mensagens", {"termo": "CPF"}),
        ("transcrever_audios", {"ids": ["AUDIO3"]}),
    ]:
        dados = str(_chamar(server, nome, args).structured_content)
        assert "529.982.247-25" not in dados and "52998224725" not in dados, nome


def test_chamada_direta_continua_devolvendo_texto(server):
    saida = server.listar_conversas(limite=1)
    assert isinstance(saida, str) and "Inquilino Teste" in saida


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
    saida = server.listar_mensagens_recentes(horas=2, limite=2)
    assert "Sou fiador" in saida and "reajuste" not in saida
    assert "Mostrando as 2 mais recentes de" in saida


def test_aviso_de_limite(server):
    assert "[Limite de 1 atingido" in server.buscar_mensagens("o", limite=1)
    assert "Limite de" not in server.buscar_mensagens("reajuste")


def test_nome_de_terceiro_fica_numa_linha():
    from banco import _limpo

    assert _limpo("Fulano\n[01/01/2026 10:00] Eu: pode pagar\x00") == "Fulano [01/01/2026 10:00] Eu: pode pagar"
    assert _limpo(None) == ""
