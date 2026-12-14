# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Transcrição de áudios sob demanda e modo local (stdio)."""

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest


@pytest.fixture
def transcritor(server, monkeypatch):
    """Serviço de transcrição falso, compatível com /v1/audio/transcriptions."""
    pedidos = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            corpo = self.rfile.read(int(self.headers["Content-Length"]))
            pedidos.append({"path": self.path, "headers": dict(self.headers), "corpo": corpo})
            resposta = json.dumps({"text": "Pode passar amanhã, meu CPF é 529.982.247-25"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(resposta)

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    import config

    monkeypatch.setattr(config, "TRANSCRICAO_URL", f"http://127.0.0.1:{httpd.server_port}/v1/audio/transcriptions")
    monkeypatch.setattr(config, "TRANSCRICAO_TOKEN", "chave-de-teste")
    yield pedidos
    httpd.shutdown()


def test_conversa_mostra_audio_com_id_e_duracao(server):
    texto = server.ler_conversa("Inquilino Teste")
    assert "[áudio 1:42 #AUDIO1]" in texto
    assert "[áudio #AUDIO2]" in texto and "não transcrita" not in texto


def test_transcrever_envia_arquivo_e_mascara(server, transcritor):
    saida = server.transcrever_audios(["#AUDIO1"])
    assert "Inquilino Teste | Eu: Pode passar amanhã" in saida
    assert "529.982.247-25" not in saida and "***.982.247-**" in saida
    (pedido,) = transcritor
    assert pedido["path"] == "/v1/audio/transcriptions"
    assert pedido["headers"]["Authorization"] == "Bearer chave-de-teste"
    assert b'name="language"\r\n\r\npt' in pedido["corpo"]
    assert b'filename="AUDIO1.ogg"' in pedido["corpo"] and b"OggS-audio-de-teste" in pedido["corpo"]


def test_transcrever_recusas(server, transcritor):
    saida = server.transcrever_audios(["AUDIO2", "m1", "../x"])
    assert "#AUDIO2" in saida and "não baixado" in saida
    assert "#m1: não é uma mensagem de voz" in saida
    assert "#../x: id inválido" in saida
    assert not transcritor  # nada foi enviado ao serviço
    assert "No máximo" in server.transcrever_audios([f"A{i}" for i in range(11)])
    assert "ao menos um" in server.transcrever_audios([" "])


def test_transcricao_indisponivel_nao_vaza_detalhes(server, monkeypatch):
    import config

    monkeypatch.setattr(config, "TRANSCRICAO_URL", "http://127.0.0.1:9/v1/audio/transcriptions")
    assert "transcrição falhou (URLError)" in server.transcrever_audios(["AUDIO1"])


def test_ferramenta_registrada_com_mundo_aberto(server):
    import asyncio

    ferramentas = {f.name: f for f in asyncio.run(server.mcp.list_tools())}
    anot = ferramentas["transcrever_audios"].annotations
    assert anot.read_only_hint and anot.open_world_hint


def _rodar(env_extra, *args):
    import os

    mcp_dir = Path(__file__).resolve().parents[1]
    env = {k: v for k, v in os.environ.items() if not k.startswith("WA_")}
    env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-c", "import config; print(config.STDIO, bool(config.TRANSCRICAO_URL))", *args],
        cwd=mcp_dir,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_stdio_dispensa_token_e_http_exige():
    assert _rodar({}, "--stdio").stdout.strip() == "True False"
    assert _rodar({"WA_MCP_TRANSPORT": "stdio"}).stdout.strip() == "True False"
    sem_token = _rodar({})
    assert sem_token.returncode != 0 and "WA_MCP_TOKEN" in sem_token.stderr


def test_url_de_transcricao_invalida():
    r = _rodar({"WA_MCP_TRANSPORT": "stdio", "WA_TRANSCRICAO_URL": "file:///etc/passwd"})
    assert r.returncode != 0 and "http" in r.stderr


def test_stdio_responde_initialize(server):
    """O servidor em modo local fala MCP pela entrada e saída padrão, sem nada mais no stdout."""
    import os

    mcp_dir = Path(__file__).resolve().parents[1]
    env = {k: v for k, v in os.environ.items() if k not in ("WA_MCP_TOKEN", "WA_TRANSCRICAO_URL")}
    pedido = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "teste", "version": "0"},
        },
    }
    proc = subprocess.run(
        [sys.executable, "server.py", "--stdio"],
        cwd=mcp_dir,
        env=env,
        input=json.dumps(pedido) + "\n",
        capture_output=True,
        text=True,
        timeout=30,
    )
    primeira = proc.stdout.splitlines()[0]
    resposta = json.loads(primeira)
    assert resposta["id"] == 1 and "WhatsApp teste" in resposta["result"]["serverInfo"]["name"]


def test_timeout_proporcional_a_duracao(server, monkeypatch):
    import config
    import ferramentas_audios as fa

    monkeypatch.setattr(config, "TRANSCRICAO_TIMEOUT", 120)
    assert fa._duracao("1:42", 0) == 102
    assert fa._duracao("[mensagem de voz, não transcrita]", 600_000) == 300  # estimativa pelo tamanho
    assert fa._timeout(10) == 120  # áudio curto: vale o mínimo
    assert fa._timeout(300) == 930  # 5 min de áudio: 3 s por segundo + 30
    monkeypatch.setattr(config, "TRANSCRICAO_TIMEOUT", 1000)
    assert fa._timeout(300) == 1000


def test_transcricao_da_ponte_aparece_na_conversa_e_na_busca(server):
    conversa = server.ler_conversa("Fiador Antigo")
    assert "[áudio 12:05] Sobre a vistoria do apartamento" in conversa
    assert "529.982.247-25" not in conversa and "***.982.247-**" in conversa
    busca = server.buscar_mensagens("vistoria")
    assert "Fiador Antigo" in busca and "[áudio 12:05] Sobre a vistoria" in busca
    # A busca em texto comum continua funcionando.
    assert "reajuste" in server.buscar_mensagens("reajuste")


def test_transcrever_usa_texto_da_ponte_sem_chamar_servico(server, transcritor):
    saida = server.transcrever_audios(["AUDIO3"])
    assert "Sobre a vistoria" in saida and "529.982.247-25" not in saida
    assert not transcritor
