# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""
Transcrição de mensagens de voz, sob demanda.

A ponte (com -audios N) baixa os áudios para WA_AUDIOS/<id>.ogg e, com
-transcricao, já grava o texto na tabela transcricoes (o caminho para áudios
longos, que não cabem no tempo de uma chamada). Esta ferramenta devolve esse
texto ou, se ainda não houver, envia o arquivo a um serviço de transcrição compatível com /v1/audio/transcriptions,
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
from typing import Annotated

import config
from app import LEITURA_EXTERNA, Resposta, _mascarado, ferramenta
from banco import _db, _e164, _fmt_ts, _limpo, _tem_transcricoes
from pydantic import Field
from saidas import ListaTranscricoes

MAX_IDS = 10
MAX_BYTES = 16 * 1024 * 1024
SEGUNDOS_POR_SEGUNDO = 3  # CPU sem GPU: o modelo small fica perto de 1x o tempo real
BYTES_POR_SEGUNDO = 2000  # mensagem de voz (Opus ~16 kbit/s), para áudios sem duração gravada
_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _multipart(campos: dict[str, str], nome_arquivo: str, dados: bytes, tipo: str) -> tuple[bytes, str]:
    fronteira = uuid.uuid4().hex
    partes = []
    for nome, valor in campos.items():
        partes.append(f'--{fronteira}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n{valor}\r\n'.encode())
    partes.append(
        f'--{fronteira}\r\nContent-Disposition: form-data; name="file"; filename="{nome_arquivo}"\r\n'
        f"Content-Type: {tipo}\r\n\r\n".encode()
    )
    partes += [dados, f"\r\n--{fronteira}--\r\n".encode()]
    return b"".join(partes), f"multipart/form-data; boundary={fronteira}"


def _duracao(texto: str | None, tamanho: int) -> int:
    """Segundos de áudio: a duração gravada pela ponte (ex.: 1:42) ou uma estimativa pelo tamanho."""
    if texto and re.fullmatch(r"\d+:\d{2}", texto):
        minutos, segundos = texto.split(":")
        return int(minutos) * 60 + int(segundos)
    return tamanho // BYTES_POR_SEGUNDO


def _timeout(segundos_de_audio: int) -> int:
    return max(config.TRANSCRICAO_TIMEOUT, SEGUNDOS_POR_SEGUNDO * segundos_de_audio + 30)


def _transcrever(caminho: str, nome: str, duracao: str | None = None, tipo_arquivo: str = "audio/ogg") -> str:
    with open(caminho, "rb") as f:
        dados = f.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise ValueError("áudio grande demais")
    timeout = _timeout(_duracao(duracao, len(dados)))
    campos = {"model": config.TRANSCRICAO_MODELO, "language": "pt", "response_format": "json"}
    corpo, tipo = _multipart(campos, nome, dados, tipo_arquivo)
    cabecalhos = {"Content-Type": tipo, "Accept": "application/json"}
    if config.TRANSCRICAO_TOKEN:
        cabecalhos["Authorization"] = f"Bearer {config.TRANSCRICAO_TOKEN}"
    pedido = urllib.request.Request(config.TRANSCRICAO_URL, data=corpo, headers=cabecalhos, method="POST")
    with urllib.request.urlopen(pedido, timeout=timeout) as resp:  # noqa: S310  # nosec B310 (http/https validado em config.py)
        return str(json.load(resp).get("text", "")).strip()


@_mascarado
def transcrever_audios(
    ids: Annotated[
        list[str], Field(min_length=1, max_length=MAX_IDS, description="Ids dos áudios, como em [áudio 0:42 #id].")
    ],
) -> str:
    """
    Transcreve mensagens de voz que aparecem como [áudio 0:42 #id] sem texto, enviando o áudio ao serviço externo.

    ids: até 10, com ou sem #; repetidos contam uma vez. Devolve uma linha por id, com o texto ou o motivo da falha
    (ex.: áudio antigo não baixado). Áudios já transcritos aparecem em ler_conversa e buscar_mensagens, sem custo.
    """
    ids = list(dict.fromkeys(i.strip().lstrip("#") for i in ids if i and i.strip()))
    if not ids:
        return "Informe ao menos um id de áudio."
    if len(ids) > MAX_IDS:
        return f"No máximo {MAX_IDS} áudios por vez."
    linhas = []
    audios = []

    def falha(id_: str, cab: str, motivo: str, info: dict | None = None) -> None:
        linhas.append(f"{cab}: {motivo}")
        audios.append({"id": id_, **(info or {}), "erro": motivo})

    def pronto(cab: str, info: dict, texto: str) -> None:
        linhas.append(f"{cab}: {texto.replace(chr(10), ' ⏎ ') or '(sem fala)'}")
        audios.append({**info, "texto": texto or "(sem fala)"})

    with _db() as conn:
        prontas = _tem_transcricoes(conn)
        for id_ in ids:
            if not _ID.match(id_):
                falha(id_, f"#{id_}", "id inválido.")
                continue
            r = conn.execute(
                "SELECT m.*, c.name AS chat_name FROM messages m LEFT JOIN chats c ON c.jid = m.chat_jid "
                "WHERE m.id = ? AND m.kind = 'áudio' LIMIT 1",
                (id_,),
            ).fetchone()
            if not r:
                falha(id_, f"#{id_}", "não é uma mensagem de voz gravada.")
                continue
            info = {
                "id": id_,
                "data": _fmt_ts(r["timestamp"]),
                "conversa": _limpo(r["chat_name"]) or _e164(r["chat_jid"]),
                "autor": _limpo(r["sender"]),
            }
            cab = f"#{id_} [{info['data']}] {info['conversa']} | {info['autor']}"
            if prontas and (
                t := conn.execute(
                    "SELECT texto FROM transcricoes WHERE chat_jid = ? AND id = ?", (r["chat_jid"], id_)
                ).fetchone()
            ):
                pronto(cab, info, t["texto"])
                continue
            caminho = os.path.join(config.AUDIOS_DIR, f"{id_}.ogg")
            if not os.path.isfile(caminho):
                falha(id_, cab, "áudio não baixado (a ponte guarda só os recentes, com -audios).", info)
                continue
            try:
                texto = _transcrever(caminho, f"{id_}.ogg", r["text"])
            except (OSError, ValueError, urllib.error.URLError) as erro:
                # O log diz só o tipo do erro, nunca o conteúdo do áudio.
                print(f"transcrição falhou: {type(erro).__name__}", file=sys.stderr)
                falha(id_, cab, f"transcrição falhou ({type(erro).__name__}).", info)
                continue
            pronto(cab, info, texto)
    return Resposta("\n".join(linhas), {"audios": audios})


# Ferramenta desligada não é registrada (economia de tokens).
if config.TRANSCRICAO_URL:
    ferramenta("Transcrever áudios", ListaTranscricoes, LEITURA_EXTERNA)(transcrever_audios)
