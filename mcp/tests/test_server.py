# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
import re
from pathlib import Path


def test_ferramentas_mascaram_documentos(server):
    texto = server.ler_conversa("Inquilino Teste")
    assert "529.982.247-25" not in texto and "***.982.247-**" in texto
    assert "11900000001" in texto  # telefone continua visível
    busca = server.buscar_mensagens("CNPJ")
    assert "11444777000161" not in busca and "**.***.777/0001-**" in busca


def test_listar_e_recentes(server):
    assert "Inquilino Teste" in server.listar_conversas()
    assert "Nenhuma conversa" in server.listar_conversas(busca="Ninguém")
    recentes = server.listar_mensagens_recentes(horas=2)
    assert "reajuste" in recentes and "[imagem]" in recentes


def test_contato_ambiguo_pede_numero(server):
    assert "Mais de uma conversa" in server.ler_conversa("Teste")


def test_data_invalida(server):
    import pytest

    with pytest.raises(ValueError):
        server.ler_conversa("Inquilino Teste", de="2026/13/45")


def test_banco_aberto_somente_leitura(server):
    import sqlite3

    import pytest

    with server._db() as conn, pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM messages")


def test_sem_ferramenta_de_envio():
    modulos = [p for p in Path(__file__).resolve().parents[1].glob("*.py")]
    assert len(modulos) >= 8  # server, app, banco, config e os módulos de ferramentas
    for modulo in modulos:
        fonte = modulo.read_text(encoding="utf-8")
        assert not re.search(r"def\s+(enviar|send|responder|apagar|delete)", fonte, re.I), modulo.name


def test_busca_por_telefone_em_varios_formatos(server):
    saida = server.buscar_conversa_por_telefone(["(11) 90000-0001", "+55 21 9 9000-0003", "11 3000-0004 / 0000"])
    linhas = saida.splitlines()
    assert "(11) 90000-0001 → +5511900000001 → Inquilino Teste" in linhas[0]
    # A conta antiga está sem o nono dígito no WhatsApp, mas o número do cadastro tem.
    assert "+5521990000003 → Fiador Antigo" in linhas[1]
    assert "+551130000004 → Escritório Fixo" in linhas[2]
    assert "não parece um telefone" in linhas[3]


def test_busca_por_telefone_sem_conversa_e_sem_ddd(server):
    assert "+5511900000009 → nenhuma conversa" in server.buscar_conversa_por_telefone(["11 90000-0009"])
    assert "Inquilino Teste" in server.buscar_conversa_por_telefone(["90000-0001"])


def test_resposta_sem_mascara_quando_desligada(server, monkeypatch):
    monkeypatch.setenv("MCP_MASK_SENSITIVE", "false")
    texto = server.ler_conversa("Inquilino Teste")
    assert "529.982.247-25" in texto
    assert "***.982.247-**" not in texto
    busca = server.buscar_mensagens("CNPJ")
    assert "11444777000161" in busca
    assert "**.***.777/0001-**" not in busca


def test_busca_por_telefone_traz_mensagens_mascaradas(server):
    saida = server.buscar_conversa_por_telefone(["21 9000-0003"], mensagens=5)
    assert "52998224725" not in saida and "Sou fiador" in saida


def test_busca_por_telefone_limites(server):
    assert "no máximo" in server.buscar_conversa_por_telefone(["11900000001"] * 51)
    assert "ao menos um" in server.buscar_conversa_por_telefone([" "])


def test_ler_conversa_por_telefone_sem_nono_digito(server):
    assert "Conversa com Fiador Antigo (+5521990000003)" in server.ler_conversa("(21) 99000-0003")
    assert "Conversa com Inquilino Teste" in server.ler_conversa("+55 (11) 90000-0001")


def test_listar_contatos(server):
    saida = server.listar_contatos()
    assert "Inquilino Teste | +5511900000001 | (11) 90000-0001" in saida
    assert "Fiador Antigo | +5521990000003 | (21) 99000-0003" in saida
    assert "Grupo" not in saida
    assert server.listar_contatos(busca="21 99000-0003").count("\n") == 0
    assert "Nenhum contato" in server.listar_contatos(busca="Ninguém")


def test_ferramentas_registradas_somente_leitura(server):
    import asyncio

    ferramentas = asyncio.run(server.mcp.list_tools())
    nomes = {f.name for f in ferramentas}
    assert {
        "buscar_conversa_por_telefone",
        "listar_contatos",
        "ler_conversa",
        "listar_conversas_sem_resposta",
        "preparar_resposta",
    } <= nomes
    assert all(f.annotations and f.annotations.read_only_hint for f in ferramentas)


def test_conversas_sem_resposta(server):
    saida = server.listar_conversas_sem_resposta()
    linhas = saida.splitlines()
    # Quem espera há mais tempo vem primeiro; quem já recebeu resposta não aparece.
    assert "Inquilino Teste" not in saida
    assert linhas[0].startswith("Proprietária Teste | +5511900000002") and "2 mensagem(ns) sem resposta" in linhas[0]
    assert "[imagem]" in linhas[0]
    assert linhas[1].startswith("Fiador Antigo") and "52998224725" not in linhas[1]


def test_ler_conversa_com_contato_vazio_casa_com_qualquer_nome(server):
    assert "Mais de uma conversa" in server.ler_conversa("")


def test_preparar_resposta_gera_link_sem_enviar(server):
    saida = server.preparar_resposta("(21) 99000-0003", "Olá! Recebemos, obrigado & até logo.")
    assert "Nada foi enviado" in saida
    assert "https://wa.me/552190000003?text=Ol%C3%A1%21%20Recebemos%2C%20obrigado%20%26%20at%C3%A9%20logo." in saida
    assert "Sou fiador" in saida and "52998224725" not in saida  # contexto mascarado


def test_preparar_resposta_recusas(server):
    assert "vazio" in server.preparar_resposta("Inquilino Teste", "   ")
    assert "CPF ou CNPJ" in server.preparar_resposta("Inquilino Teste", "Seu CPF 529.982.247-25 está ok")
    assert "Mais de uma conversa" in server.preparar_resposta("Teste", "oi")
    assert "Nenhuma conversa 1:1" in server.preparar_resposta("Grupo Condomínio", "oi")
    assert "longo demais" in server.preparar_resposta("Inquilino Teste", "x" * 4001)


def test_ler_conversa_le_grupo_pelo_nome_com_o_autor(server):
    texto = str(server.ler_conversa("Grupo Condomínio"))
    assert "Síndico Teste" in texto
    assert "Reunião de condomínio quinta" in texto
