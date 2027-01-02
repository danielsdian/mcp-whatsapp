# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Ferramentas de pendências: conversas sem resposta e rascunhos (nunca enviam)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from urllib.parse import quote

from app import Resposta, _mascarado, ferramenta
from banco import (
    _audio,
    _com_transcricao,
    _db,
    _e164,
    _fmt_ts,
    _limpo,
    _linha,
    _mensagem,
    _numero,
    _resolver_contato,
)
from config import TZ
from ferramentas_consulta import _ambiguo
from mascara import mascarar_documentos
from pydantic import Field
from saidas import ListaPendentes, Rascunho

MAX_RASCUNHO = 4000


def _tempo(segundos: int) -> str:
    if segundos < 3600:
        return f"{max(1, segundos // 60)} min"
    if segundos < 2 * 86400:
        return f"{segundos // 3600} h"
    return f"{segundos // 86400} dias"


@ferramenta("Conversas sem resposta", ListaPendentes)
@_mascarado
def listar_conversas_sem_resposta(
    dias: Annotated[int, Field(ge=1, le=90, description="Só conversas cuja última mensagem caiu nessa janela.")] = 7,
    limite: Annotated[int, Field(ge=1, le=200, description="Máximo de conversas.")] = 30,
) -> str:
    """
    Lista as conversas 1:1 cuja última mensagem é do contato, das que esperam há mais tempo às mais novas.

    Cada uma traz nome, telefone, tempo de espera, quantas mensagens sem resposta e a última delas.

    O parâmetro dias olha só a data da última mensagem: com dias=7, uma conversa parada há 10 dias não aparece.

    O limite conta conversas. Se houver mais, ficam as que esperam há mais tempo, sem aviso; para ver as outras, aumente
    limite.

    Lê o banco local da ponte, sem chamar o WhatsApp.

    Para responder, leia com ler_conversa usando o telefone, porque um grupo pode ter o mesmo nome, e monte o rascunho
    com preparar_resposta. Grupos e conversas já respondidas ficam de fora; para elas, use listar_mensagens_recentes
    ou listar_conversas.
    """
    dias = max(1, min(dias, 90))
    limite = max(1, min(limite, 200))
    agora = int(datetime.now(TZ).timestamp())
    desde = agora - dias * 86400
    sql = """
        SELECT c.jid, c.name, m.id, m.timestamp, m.kind, m.text,
          (SELECT COUNT(*) FROM messages x WHERE x.chat_jid = c.jid AND x.from_me = 0 AND x.timestamp >
             COALESCE((SELECT MAX(y.timestamp) FROM messages y WHERE y.chat_jid = c.jid AND y.from_me = 1), 0)) AS pendentes
        FROM chats c
        JOIN messages m ON m.chat_jid = c.jid
          AND m.timestamp = (SELECT MAX(z.timestamp) FROM messages z WHERE z.chat_jid = c.jid)
        WHERE c.jid LIKE '%@s.whatsapp.net' AND m.from_me = 0 AND m.timestamp >= ?
        GROUP BY c.jid
        ORDER BY m.timestamp ASC
        LIMIT ?
    """
    with _db() as conn:
        rows = conn.execute(sql, (desde, limite)).fetchall()
        rows = [{**dict(r), "chat_jid": r["jid"]} for r in rows]
        rows = _com_transcricao(conn, rows)
    if not rows:
        return f"Nenhuma conversa esperando resposta nos últimos {dias} dias."
    linhas = []
    conversas = []
    for r in rows:
        texto = (r["text"] or "").replace("\n", " ⏎ ")
        if len(texto) > 200:
            texto = texto[:200] + "…"
        tipo = "" if r["kind"] == "texto" else f"[{r['kind']}] "
        if r["kind"] == "áudio":
            texto, tipo = "", _audio(r)
            if len(tipo) > 220:
                tipo = tipo[:220] + "…"
        pendente = {
            "nome": _limpo(r["name"]) or "(sem nome)",
            "telefone": _e164(r["jid"]),
            "esperando": _tempo(agora - r["timestamp"]),
            "pendentes": r["pendentes"],
            "ultima": {
                "data": _fmt_ts(r["timestamp"]),
                "autor": _limpo(r["name"]) or "(sem nome)",
                "tipo": r["kind"],
                "texto": tipo if r["kind"] == "áudio" else texto,
            },
        }
        conversas.append(pendente)
        linhas.append(
            f"{pendente['nome']} | {pendente['telefone']} | esperando há {pendente['esperando']} | "
            f"{r['pendentes']} mensagem(ns) sem resposta | última ({pendente['ultima']['data']}): {tipo}{texto}"
        )
    return Resposta("\n".join(linhas), {"conversas": conversas})


@ferramenta("Preparar resposta (rascunho)", Rascunho)
@_mascarado
def preparar_resposta(
    contato: Annotated[str, Field(description="Nome ou telefone de uma conversa 1:1.")],
    texto: Annotated[str, Field(min_length=1, max_length=MAX_RASCUNHO, description="Texto do rascunho.")],
) -> str:
    """
    Monta um link wa.me com o texto preenchido, para o usuário revisar e enviar pelo WhatsApp. Não envia nada.

    Em contato, informe o nome, parte dele ou o telefone (6 dígitos ou mais). Se servir para mais de uma conversa, o nome
    exato desempata; sem ele, volta a lista de opções em vez do link.

    O texto vai inteiro e codificado no link, com as quebras de linha. Se tiver CPF ou CNPJ, nada é montado.

    Junto do link vêm as 5 últimas mensagens, para conferir. Entregue o link e nunca diga que a mensagem foi enviada:
    nenhuma ferramenta deste servidor envia mensagens, quem envia é o usuário.

    Não serve para grupos, porque o link wa.me só abre conversa 1:1. Para ler a conversa antes de redigir, use
    ler_conversa com o telefone, porque um grupo pode ter o mesmo nome.
    """
    texto = texto.strip()
    if not texto:
        return "O texto do rascunho está vazio."
    if len(texto) > MAX_RASCUNHO:
        return f"Rascunho longo demais ({len(texto)} caracteres). Use no máximo {MAX_RASCUNHO}."
    if mascarar_documentos(texto) != texto:
        return "O rascunho contém CPF ou CNPJ. Tire esses dados do texto e prepare de novo."
    with _db() as conn:
        chats = [c for c in _resolver_contato(conn, contato) if c["jid"].endswith("@s.whatsapp.net")]
        if not chats:
            return f"Nenhuma conversa 1:1 encontrada para {contato!r}."
        exatos = [c for c in chats if (c["name"] or "").lower() == contato.lower()]
        if len(chats) > 1 and len(exatos) != 1:
            return _ambiguo(contato, chats)
        chat = exatos[0] if exatos else chats[0]
        rows = conn.execute(
            "SELECT *, ? AS chat_name FROM messages WHERE chat_jid = ? ORDER BY timestamp DESC LIMIT 5",
            (chat["name"], chat["jid"]),
        ).fetchall()
        rows = _com_transcricao(conn, list(reversed(rows)))
    numero = _numero(chat["jid"])
    link = f"https://wa.me/{numero}?text={quote(texto, safe='')}"
    contexto = "\n".join(_linha(r) for r in rows) or "(sem mensagens gravadas)"
    nome, telefone = _limpo(chat["name"]) or "(sem nome)", _e164(chat["jid"])
    return Resposta(
        f"Rascunho para {nome} ({telefone}). Nada foi enviado: "
        "o usuário revisa e envia pelo WhatsApp.\n\n"
        f"Texto:\n{texto}\n\n"
        f"Abrir no WhatsApp com o texto preenchido:\n{link}\n\n"
        f"Últimas mensagens da conversa:\n{contexto}",
        {
            "contato": nome,
            "telefone": telefone,
            "texto": texto,
            "link": link,
            "enviado": False,
            "ultimas": [_mensagem(r) for r in rows],
        },
    )
