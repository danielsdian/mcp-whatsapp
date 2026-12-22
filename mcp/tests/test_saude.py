# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import saude
from mcp.server.transport_security import TransportSecuritySettings
from starlette.testclient import TestClient


def test_healthz_fora_do_segredo_e_da_protecao_de_host(server):
    app = server.mcp.streamable_http_app(
        streamable_http_path="/segredo-de-teste/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True, allowed_hosts=["mcp.exemplo.com.br"]
        ),
    )
    with TestClient(app, base_url="http://127.0.0.1:8765") as c:
        r = c.get("/healthz")
        assert r.status_code == 200 and r.text == "ok"
        assert c.post("/healthz").status_code == 405
        # O caminho do protocolo continua protegido: o host do HEALTHCHECK não é aceito ali.
        r = c.post("/segredo-de-teste/mcp", json={}, headers={"accept": "application/json, text/event-stream"})
        assert r.status_code in (400, 403, 421)


class _Resposta(BaseHTTPRequestHandler):
    status = 200

    def do_GET(self):  # noqa: N802 (nome exigido pelo http.server)
        self.send_response(self.status if self.path == "/healthz" else 404)
        self.end_headers()

    def log_message(self, *_):
        pass


@pytest.fixture
def servidor_local():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Resposta)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def test_verificar_conforme_o_status(servidor_local):
    porta = servidor_local.server_address[1]
    assert saude.verificar(porta)
    _Resposta.status = 503
    try:
        assert not saude.verificar(porta)
    finally:
        _Resposta.status = 200


def test_main_le_a_porta_do_ambiente(servidor_local, monkeypatch):
    monkeypatch.setenv("WA_MCP_PORT", str(servidor_local.server_address[1]))
    assert saude.main() == 0
    monkeypatch.setenv("WA_MCP_PORT", "não é porta")
    assert saude.main() == 1


def test_sem_servidor_falha():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Resposta)
    porta = srv.server_address[1]
    srv.server_close()
    assert not saude.verificar(porta, timeout=1)


def test_executado_como_script_sai_com_o_codigo(servidor_local, monkeypatch):
    import runpy

    monkeypatch.setenv("WA_MCP_PORT", str(servidor_local.server_address[1]))
    with pytest.raises(SystemExit) as saida:
        runpy.run_path(saude.__file__, run_name="__main__")
    assert saida.value.code == 0
