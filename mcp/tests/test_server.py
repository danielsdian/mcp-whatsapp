# SPDX-License-Identifier: AGPL-3.0-only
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
    recentes = server.mensagens_recentes(horas=2)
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
    fonte = (Path(__file__).resolve().parents[1] / "server.py").read_text(encoding="utf-8")
    assert not re.search(r"def\s+(enviar|send|responder|apagar|delete)", fonte, re.I)
