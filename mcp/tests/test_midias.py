# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""ver_midia: foto, PDF, DOCX, texto e vídeo baixados pela ponte, com a máscara LGPD."""

import asyncio
import base64
import io
import json
import sqlite3
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, NumberObject

CHAT = "5511900000002@s.whatsapp.net"
CPF = "529.982.247-25"
JPEG = b"\xff\xd8\xff\xe0jpeg-de-teste\xff\xd9"


def _pdf_texto(texto: str) -> bytes:
    escritor = PdfWriter()
    pagina = escritor.add_blank_page(width=300, height=300)
    fonte = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    pagina[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): escritor._add_object(fonte)})}
    )
    conteudo = DecodedStreamObject()
    conteudo.set_data(f"BT /F1 12 Tf 20 200 Td ({texto}) Tj ET".encode("latin-1"))
    pagina[NameObject("/Contents")] = escritor._add_object(conteudo)
    saida = io.BytesIO()
    escritor.write(saida)
    return saida.getvalue()


def _pdf_digitalizado() -> bytes:
    escritor = PdfWriter()
    pagina = escritor.add_blank_page(width=300, height=300)
    imagem = DecodedStreamObject()
    imagem.set_data(JPEG)
    imagem.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/Width"): NumberObject(1),
            NameObject("/Height"): NumberObject(1),
            NameObject("/Filter"): NameObject("/DCTDecode"),
        }
    )
    pagina[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/XObject"): DictionaryObject({NameObject("/I1"): escritor._add_object(imagem)})}
    )
    saida = io.BytesIO()
    escritor.write(saida)
    return saida.getvalue()


def _docx(texto: str) -> bytes:
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as pacote:
        pacote.writestr("word/document.xml", f"<w:document><w:p><w:t>{texto}</w:t></w:p></w:document>")
    return saida.getvalue()


@pytest.fixture(scope="module")
def midias(server):
    import config

    arquivos = {
        "FOTO": ("imagem", ".jpg", JPEG),
        "PDF": ("documento", ".pdf", _pdf_texto(f"Contrato do locatario CPF {CPF}")),
        "DIGITALIZADO": ("documento", ".pdf", _pdf_digitalizado()),
        "DOCX": ("documento", ".docx", _docx(f"Vistoria &amp; laudo, CPF {CPF}")),
        "CSV": ("documento", ".csv", f"nome;cpf\nFulano;{CPF}\n".encode()),
        "VIDEO": ("vídeo", ".mp4", b"mp4-de-teste"),
        "QUEBRADO": ("documento", ".pdf", b"isto nao e um pdf"),
        "SEMARQUIVO": ("imagem", None, b""),
    }
    pasta = Path(config.MIDIAS_DIR)
    with sqlite3.connect(config.DB_PATH) as conn:
        for id_, (tipo, extensao, dados) in arquivos.items():
            conn.execute(
                "INSERT INTO messages VALUES (?, ?, ?, 0, ?, ?, ?)",
                (id_, CHAT, "Proprietária Teste", 1_000_000, tipo, f"legenda {CPF}" if id_ == "FOTO" else ""),
            )
            if extensao:
                (pasta / f"{id_}{extensao}").write_bytes(dados)
    yield server
    with sqlite3.connect(config.DB_PATH) as conn:
        conn.executemany("DELETE FROM messages WHERE id = ?", [(i,) for i in arquivos])
    for id_, (_, extensao, _) in arquivos.items():
        if extensao:
            (pasta / f"{id_}{extensao}").unlink(missing_ok=True)


def _ver(server, id_):
    r = asyncio.run(server.mcp.call_tool("ver_midia", {"id": id_}))
    assert not r.is_error and r.structured_content is None
    return r.content


def test_foto_vem_como_imagem_com_legenda_mascarada(midias):
    texto, imagem = _ver(midias, "#FOTO")
    assert "Proprietária Teste" in texto.text and CPF not in texto.text
    assert imagem.mime_type == "image/jpeg" and base64.b64decode(imagem.data) == JPEG


@pytest.mark.parametrize(("id_", "trecho"), [("PDF", "Contrato"), ("DOCX", "Vistoria & laudo"), ("CSV", "Fulano")])
def test_documento_vem_como_texto_mascarado(midias, id_, trecho):
    conteudo = _ver(midias, id_)
    assert len(conteudo) == 1
    assert trecho in conteudo[0].text and CPF not in conteudo[0].text and "***.982.247-**" in conteudo[0].text


def test_pdf_digitalizado_vem_como_imagem(midias):
    texto, imagem = _ver(midias, "DIGITALIZADO")
    assert "digitalizadas" in texto.text
    assert base64.b64decode(imagem.data) == JPEG


def test_corte_nao_deixa_cpf_pela_metade(monkeypatch):
    import ferramentas_midias

    monkeypatch.setattr(ferramentas_midias, "MAX_CARACTERES", 10)
    assert "529" not in ferramentas_midias._cortar(f"cpf {CPF}")


def test_video_devolve_so_a_fala(midias, monkeypatch):
    import config

    tipos = []

    class Servico(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            corpo = self.rfile.read(int(self.headers["Content-Length"]))
            tipos.append(b"Content-Type: video/mp4" in corpo)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"text": f"o telhado vazou, CPF {CPF}"}).encode())

        def log_message(self, *args):
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Servico)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        monkeypatch.setattr(config, "TRANSCRICAO_URL", f"http://127.0.0.1:{servidor.server_port}/v1")
        texto = _ver(midias, "VIDEO")[0].text
    finally:
        servidor.shutdown()
    assert "telhado" in texto and CPF not in texto and tipos == [True]


def test_falhas_viram_aviso(midias, monkeypatch):
    import config

    monkeypatch.setattr(config, "TRANSCRICAO_URL", "http://127.0.0.1:9/v1/audio/transcriptions")  # porta sem serviço
    assert "Não foi possível ler" in _ver(midias, "QUEBRADO")[0].text
    assert "não baixado" in _ver(midias, "SEMARQUIVO")[0].text
    for id_ in ("m1", "../messages", "nao-existe"):
        assert "Não é uma foto" in _ver(midias, id_)[0].text
    assert "Não foi possível transcrever" in _ver(midias, "VIDEO")[0].text  # serviço fora do ar


def test_listagem_mostra_o_id_so_com_arquivo(midias):
    r = asyncio.run(midias.mcp.call_tool("ler_conversa", {"contato": "5511900000002"}))
    assert "[imagem #FOTO]" in r.content[0].text and "[imagem #SEMARQUIVO]" not in r.content[0].text
    ids = {m.get("midia") for m in r.structured_content["mensagens"]}
    assert {"FOTO", "PDF", "VIDEO"} <= ids and "SEMARQUIVO" not in ids
