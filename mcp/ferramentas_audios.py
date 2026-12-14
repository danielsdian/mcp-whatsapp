# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Transcrição de mensagens de voz, sob demanda.

A ponte (com -audios N) baixa os áudios para WA_AUDIOS/<id>.ogg. Esta ferramenta
envia o arquivo a um serviço de transcrição compatível com /v1/audio/transcriptions,
configurado em WA_TRANSCRICAO_URL (de preferência local, como o whisper.cpp na
mesma máquina), e devolve o texto. Nada é guardado: a transcrição só vive na resposta.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
import uuid

import config
from app import LEITURA_EXTERNA, _mascarado, mcp
from banco import _db, _e164, _fmt_ts

MAX_IDS = 10
MAX_BYTES = 16 * 1024 * 1024
TIMEOUT = 120
_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _multipart(campos: dict[str, str], nome_arquivo: str, dados: bytes) -> tuple[bytes, str]:
    fronteira = uuid.uuid4().hex
    partes = []
    for nome, valor in campos.items():
        partes.append(f'--{fronteira}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n{valor}\r\n'.encode())
    partes.append(
        f'--{fronteira}\r\nContent-Disposition: form-data; name="file"; filename="{nome_arquivo}"\r\n'
        "Content-Type: audio/ogg\r\n\r\n".encode()
    )
    partes += [dados, f"\r\n--{fronteira}--\r\n".encode()]
    return b"".join(partes), f"multipart/form-data; boundary={fronteira}"


def _transcrever(caminho: str, nome: str) -> str:
    with open(caminho, "rb") as f:
        dados = f.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise ValueError("áudio grande demais")
    campos = {"model": config.TRANSCRICAO_MODELO, "language": "pt", "response_format": "json"}
    corpo, tipo = _multipart(campos, nome, dados)
    cabecalhos = {"Content-Type": tipo, "Accept": "application/json"}
    if config.TRANSCRICAO_TOKEN:
        cabecalhos["Authorization"] = f"Bearer {config.TRANSCRICAO_TOKEN}"
    pedido = urllib.request.Request(config.TRANSCRICAO_URL, data=corpo, headers=cabecalhos, method="POST")
    with urllib.request.urlopen(pedido, timeout=TIMEOUT) as resp:  # noqa: S310 (URL fixa da configuração)
        return str(json.load(resp).get("text", "")).strip()


@_mascarado
def transcrever_audios(ids: list[str]) -> str:
    """Transcreve mensagens de voz. ids: os ids que ler_conversa mostra em [áudio 0:42 #id] (até 10)."""
    ids = list(dict.fromkeys(i.strip().lstrip("#") for i in ids if i and i.strip()))
    if not ids:
        return "Informe ao menos um id de áudio."
    if len(ids) > MAX_IDS:
        return f"No máximo {MAX_IDS} áudios por vez."
    linhas = []
    with _db() as conn:
        for id_ in ids:
            if not _ID.match(id_):
                linhas.append(f"#{id_}: id inválido.")
                continue
            r = conn.execute(
                "SELECT m.*, c.name AS chat_name FROM messages m LEFT JOIN chats c ON c.jid = m.chat_jid "
                "WHERE m.id = ? AND m.kind = 'áudio' LIMIT 1",
                (id_,),
            ).fetchone()
            if not r:
                linhas.append(f"#{id_}: não é uma mensagem de voz gravada.")
                continue
            cab = f"#{id_} [{_fmt_ts(r['timestamp'])}] {r['chat_name'] or _e164(r['chat_jid'])} | {r['sender']}"
            caminho = os.path.join(config.AUDIOS_DIR, f"{id_}.ogg")
            if not os.path.isfile(caminho):
                linhas.append(f"{cab}: áudio não baixado (a ponte guarda só os recentes, com -audios).")
                continue
            try:
                texto = _transcrever(caminho, f"{id_}.ogg")
            except (OSError, ValueError, urllib.error.URLError) as erro:
                # O log diz só o tipo do erro, nunca o conteúdo do áudio.
                print(f"transcrição falhou: {type(erro).__name__}", file=sys.stderr)
                linhas.append(f"{cab}: transcrição falhou ({type(erro).__name__}).")
                continue
            linhas.append(f"{cab}: {texto.replace(chr(10), ' ⏎ ') or '(sem fala)'}")
    return "\n".join(linhas)


# Ferramenta desligada não é registrada (economia de tokens).
if config.TRANSCRICAO_URL:
    mcp.tool(annotations=LEITURA_EXTERNA)(transcrever_audios)
