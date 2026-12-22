# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Casos de borda das ferramentas, da configuração e do OAuth (só dados fictícios)."""

import importlib
import sqlite3
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
from conftest import SCHEMA


def test_listar_conversas_por_numero_e_por_atividade(server):
    assert "Inquilino Teste" in server.listar_conversas(busca="11 90000-0001")
    assert "Inquilino Teste" in server.listar_conversas(ativas_nos_ultimos_dias=1)


def test_ler_conversa_com_periodo(server):
    assert "Nenhuma mensagem no período." == server.ler_conversa("Inquilino Teste", de="2001-01-01", ate="02/01/2001")


def test_buscar_mensagens_por_contato_e_periodo(server):
    assert "Nenhuma conversa encontrada" in server.buscar_mensagens("reajuste", contato="Ninguém Aqui")
    assert "reajuste" in server.buscar_mensagens("reajuste", contato="Inquilino Teste")
    assert "Nenhuma mensagem contém" in server.buscar_mensagens("reajuste", de="2001-01-01", ate="2001-01-02")


@pytest.fixture
def banco_vazio(tmp_path, monkeypatch, server):
    """Banco com uma conversa 1:1 sem nome cuja última mensagem é um áudio longo transcrito."""
    import banco

    db = tmp_path / "vazio.db"
    agora = int(time.time())
    with sqlite3.connect(db) as conn:
        conn.executescript(SCHEMA)
        conn.execute("CREATE TABLE transcricoes (chat_jid TEXT, id TEXT, texto TEXT, PRIMARY KEY (chat_jid, id))")
        conn.execute("INSERT INTO chats VALUES (?, ?, ?)", ("5519988880001@s.whatsapp.net", None, agora - 3 * 86400))
        conn.execute(
            "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("A1", "5519988880001@s.whatsapp.net", "x", 0, agora - 3 * 86400, "áudio", "0:30"),
        )
        conn.execute(
            "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("A0", "5519988880001@s.whatsapp.net", "x", 0, agora - 3 * 86400 - 10, "texto", "x" * 250),
        )
        conn.execute("INSERT INTO transcricoes VALUES (?, ?, ?)", ("5519988880001@s.whatsapp.net", "A1", "fala " * 80))
    monkeypatch.setattr(banco, "DB_PATH", str(db))
    return agora


def test_sem_resposta_corta_audio_longo_e_mostra_dias(server, banco_vazio):
    saida = server.listar_conversas_sem_resposta(dias=7)
    assert "(sem nome)" in saida and "esperando há 3 dias" in saida
    assert "…" in saida


def test_mensagens_recentes_sem_nada(server, banco_vazio):
    assert server.listar_mensagens_recentes(horas=1) == "Nenhuma mensagem nas últimas 1 horas."


def test_preparar_resposta_sem_mensagens_e_sem_nome(server, banco_vazio):
    saida = server.preparar_resposta("19 98888-0001", "Olá, tudo bem?")
    assert "https://wa.me/5519988880001?text=Ol%C3%A1" in saida


def test_tempo_de_espera():
    import ferramentas_pendencias as fp

    assert fp._tempo(30) == "1 min"
    assert fp._tempo(7200) == "2 h"
    assert fp._tempo(5 * 86400) == "5 dias"


# Configuração: importada de novo com outro ambiente e depois devolvida como estava.
@pytest.fixture
def importar_config(monkeypatch, server):
    original = sys.modules["config"]

    def importar(**env):
        for chave in ("WA_TRANSCRICAO_URL", "MCP_OAUTH_EMISSOR", "WA_MCP_TOKEN", "WA_MCP_HOST", "WA_MCP_TRANSPORT"):
            monkeypatch.delenv(chave, raising=False)
        for chave, valor in env.items():
            monkeypatch.setenv(chave, valor)
        sys.modules.pop("config", None)
        return importlib.import_module("config")

    yield importar
    sys.modules["config"] = original


def test_config_recusa_url_de_transcricao_sem_http(importar_config):
    with pytest.raises(SystemExit, match="WA_TRANSCRICAO_URL"):
        importar_config(WA_TRANSCRICAO_URL="ftp://exemplo.test", WA_MCP_TOKEN="t" * 40)


def test_config_recusa_oauth_incompleto(importar_config):
    with pytest.raises(SystemExit, match="MCP_URL_PUBLICA"):
        importar_config(MCP_OAUTH_EMISSOR="https://login.exemplo.test")


def test_config_recusa_token_curto(importar_config):
    with pytest.raises(SystemExit, match="32 caracteres"):
        importar_config(WA_MCP_TOKEN="curto")


def test_config_usa_host_do_oauth_e_host_publico(importar_config):
    cfg = importar_config(
        MCP_OAUTH_EMISSOR="https://login.exemplo.test",
        MCP_URL_PUBLICA="https://mcp.exemplo.com.br/mcp",
        MCP_OAUTH_USUARIOS="ana@exemplo.test",
    )
    assert cfg.PUBLIC_HOST == "mcp.exemplo.com.br"
    assert "mcp.exemplo.com.br:*" in cfg.allowed_hosts


def test_config_em_stdio_nao_exige_token(importar_config):
    cfg = importar_config(WA_MCP_TRANSPORT="stdio", WA_MCP_HOST="mcp.exemplo.com.br")
    assert cfg.STDIO and cfg.OAUTH is None
    assert "mcp.exemplo.com.br" in cfg.allowed_hosts


# OAuth: leitura real de metadados por HTTP local, sem seguir redirecionamento.
class _Metadados(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/redireciona":
            self.send_response(302)
            self.send_header("Location", "/.well-known/openid-configuration")
            self.end_headers()
            return
        corpo = b'{"jwks_uri": "https://login.exemplo.test/jwks"}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):  # noqa: ANN002
        pass


def test_get_json_le_e_nao_segue_redirecionamento():
    import urllib.error

    import oauth

    srv = HTTPServer(("127.0.0.1", 0), _Metadados)
    Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        assert oauth._get_json(base + "/.well-known/openid-configuration")["jwks_uri"].endswith("/jwks")
        with pytest.raises(urllib.error.HTTPError):
            oauth._get_json(base + "/redireciona")
    finally:
        srv.shutdown()


def test_verificador_descobre_jwks_quando_nao_configurado(monkeypatch):
    import oauth

    cfg = oauth.carregar_oauth(
        {
            "MCP_OAUTH_EMISSOR": "https://login.exemplo.test",
            "MCP_URL_PUBLICA": "https://mcp.exemplo.com.br/mcp",
            "MCP_OAUTH_USUARIOS": "ana@exemplo.test",
        }
    )
    pedidos = []

    class ClienteFalso:
        def __init__(self, url, **_kw):
            pedidos.append(url)

        def get_signing_key_from_jwt(self, _token):
            raise oauth.jwt.PyJWTError("sem chave")

    monkeypatch.setattr(oauth, "descobrir_jwks", lambda emissor: emissor + "/jwks")
    monkeypatch.setattr(oauth.jwt, "PyJWKClient", ClienteFalso)
    v = oauth.VerificadorJwt(cfg)
    assert v._verificar("token") is None
    assert pedidos == ["https://login.exemplo.test/jwks"]


def test_sem_resposta_sem_pendencias_na_janela(server, banco_vazio):
    assert server.listar_conversas_sem_resposta(dias=1) == "Nenhuma conversa esperando resposta nos últimos 1 dias."


def test_sem_resposta_corta_texto_longo(server, tmp_path, monkeypatch):
    import banco

    db = tmp_path / "longo.db"
    with sqlite3.connect(db) as conn:
        conn.executescript(SCHEMA)
        conn.execute("INSERT INTO chats VALUES (?, ?, ?)", ("5519977770001@s.whatsapp.net", "Gil", int(time.time())))
        conn.execute(
            "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("T1", "5519977770001@s.whatsapp.net", "Gil", 0, int(time.time()) - 60, "texto", "y" * 250),
        )
    monkeypatch.setattr(banco, "DB_PATH", str(db))
    assert "y" * 200 + "…" in server.listar_conversas_sem_resposta()


def test_busca_por_trecho_de_numero_e_telefone_sem_forma(server):
    import banco
    import telefone

    with banco._db() as conn:
        assert banco._conversas_do_telefone(conn, telefone.Telefone("x", None, ())) == []
        # 0800 não é telefone com conta no WhatsApp: a busca cai no trecho de número.
        assert banco._filtro_numero("0800 123 4567") == ("c.jid LIKE ?", ["%08001234567%"])


def test_cnpj_repetido_ou_mal_formado_nao_vale():
    import mascara

    assert not mascara.cnpj_valido("00.000.000/0000-00")
    assert not mascara.cnpj_valido("123")


def test_audio_grande_demais_e_recusado(tmp_path, monkeypatch, server):
    import ferramentas_audios as fa

    arquivo = tmp_path / "grande.ogg"
    arquivo.write_bytes(b"0" * 11)
    monkeypatch.setattr(fa, "MAX_BYTES", 10)
    with pytest.raises(ValueError, match="grande demais"):
        fa._transcrever(str(arquivo), "grande.ogg")


def test_telefones_que_nao_formam_numero():
    import banco
    import telefone

    assert telefone.interpretar("812345678") is None  # nove dígitos sem DDD que não começam com 9
    assert telefone._brasil("1112345678") == []  # DDD com número que não é celular nem fixo
    assert banco._filtro_numero("9888-0001") == ("c.jid LIKE ?", ["%98880001@s.whatsapp.net"])
