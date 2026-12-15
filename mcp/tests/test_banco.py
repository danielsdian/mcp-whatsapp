# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
import sqlite3
from pathlib import Path

import pytest


def test_como_like_trata_curingas_como_texto(server):
    from banco import como_like

    assert como_like("100%") == "%100\\%%"
    assert como_like("a_b") == "%a\\_b%"
    assert como_like("a\\b") == "%a\\\\b%"
    assert como_like("simples") == "%simples%"


def test_busca_com_curinga_nao_casa_tudo(server):
    assert "Nenhuma mensagem contém" in server.buscar_mensagens("%")
    assert "Nenhuma mensagem contém" in server.buscar_mensagens("_")
    assert "Nenhuma conversa encontrada" in server.listar_conversas(busca="%")
    assert "Nenhum contato encontrado" in server.listar_contatos(busca="_")
    assert "Nenhuma conversa encontrada" in server.ler_conversa("%")


def test_busca_normal_continua_funcionando(server):
    assert "reajuste" in server.buscar_mensagens("reajuste")
    assert "Inquilino Teste" in server.listar_conversas(busca="Inquilino")


def test_conexao_so_leitura_com_query_only(server):
    from banco import _db

    with _db() as conn:
        assert conn.execute("PRAGMA query_only").fetchone()[0] == 1
        for sql in ("DELETE FROM messages", "DROP TABLE chats", "INSERT INTO chats VALUES ('x', 'x', 0)"):
            with pytest.raises(sqlite3.OperationalError):
                conn.execute(sql)


def test_parse_data_formatos_e_erro(server):
    from banco import _parse_data

    assert _parse_data("2026-03-01") == _parse_data("01/03/2026")
    assert _parse_data("2026-03-01", fim=True) - _parse_data("2026-03-01") == 86399
    assert _parse_data(None) is None and _parse_data("") is None
    with pytest.raises(ValueError):
        _parse_data("03/01/26x")


def test_modulos_tem_spdx_na_primeira_linha():
    for modulo in Path(__file__).resolve().parents[1].glob("*.py"):
        # REUSE-IgnoreStart
        assert modulo.read_text(encoding="utf-8").splitlines()[0] == "# SPDX-License-Identifier: AGPL-3.0-only", (
            # REUSE-IgnoreEnd
            modulo.name
        )


def test_dockerfile_copia_todos_os_modulos():
    raiz = Path(__file__).resolve().parents[1]
    copia = next(
        linha
        for linha in (raiz / "Dockerfile").read_text(encoding="utf-8").splitlines()
        if linha.startswith("COPY ") and ".py" in linha
    )
    for modulo in raiz.glob("*.py"):
        assert modulo.name in copia.split(), f"{modulo.name} não está no COPY do Dockerfile"
