# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Ferramentas de pendências: conversas sem resposta e rascunhos (nunca enviam)."""

from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

from app import SO_LEITURA, _mascarado, mcp
from banco import _audio, _com_transcricao, _db, _e164, _fmt_ts, _linha, _numero, _resolver_contato
from config import TZ
from mascara import mascarar_documentos

MAX_RASCUNHO = 4000


def _tempo(segundos: int) -> str:
    if segundos < 3600:
        return f"{max(1, segundos // 60)} min"
    if segundos < 2 * 86400:
        return f"{segundos // 3600} h"
    return f"{segundos // 86400} dias"


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def conversas_sem_resposta(dias: int = 7, limite: int = 30) -> str:
    """Lista conversas 1:1 cuja última mensagem foi do contato e aguarda resposta.

    Use ler_conversa para revisar o contexto e preparar_resposta apenas para gerar um rascunho enviado pelo usuário.
    Sem pendências, devolve um aviso. Retorna as mais antigas primeiro, com tempo de espera e quantidade pendente.

    dias: janela da última mensagem, de 1 a 90; padrão 7.
    limite: máximo de conversas, de 1 a 200; padrão 30.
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
    for r in rows:
        texto = (r["text"] or "").replace("\n", " ⏎ ")
        if len(texto) > 200:
            texto = texto[:200] + "…"
        tipo = "" if r["kind"] == "texto" else f"[{r['kind']}] "
        if r["kind"] == "áudio":
            texto, tipo = "", _audio(r)
            if len(tipo) > 220:
                tipo = tipo[:220] + "…"
        linhas.append(
            f"{r['name'] or '(sem nome)'} | {_e164(r['jid'])} | esperando há {_tempo(agora - r['timestamp'])} | "
            f"{r['pendentes']} mensagem(ns) sem resposta | última ({_fmt_ts(r['timestamp'])}): {tipo}{texto}"
        )
    return "\n".join(linhas)


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def preparar_resposta(contato: str, texto: str) -> str:
    """Cria um rascunho seguro como link wa.me para o usuário revisar e enviar fora do conector.

    Use ler_conversa antes para conferir o contexto e não use esta ferramenta como confirmação de envio. Ela nunca
    envia mensagens, devolve o link somente e recusa CPF, CNPJ ou dados bancários no texto.

    contato: nome ou telefone de uma única conversa 1:1.
    texto: conteúdo do rascunho, até 4000 caracteres.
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
            opcoes = "\n".join(f"- {c['name'] or '(sem nome)'} ({_e164(c['jid'])})" for c in chats)
            return f"Mais de uma conversa corresponde a {contato!r}. Especifique pelo número:\n{opcoes}"
        chat = exatos[0] if exatos else chats[0]
        rows = conn.execute(
            "SELECT *, ? AS chat_name FROM messages WHERE chat_jid = ? ORDER BY timestamp DESC LIMIT 5",
            (chat["name"], chat["jid"]),
        ).fetchall()
        rows = _com_transcricao(conn, list(reversed(rows)))
    numero = _numero(chat["jid"])
    link = f"https://wa.me/{numero}?text={quote(texto, safe='')}"
    contexto = "\n".join(_linha(r) for r in rows) or "(sem mensagens gravadas)"
    return (
        f"Rascunho para {chat['name'] or '(sem nome)'} ({_e164(chat['jid'])}). Nada foi enviado: "
        "o usuário revisa e envia pelo WhatsApp.\n\n"
        f"Texto:\n{texto}\n\n"
        f"Abrir no WhatsApp com o texto preenchido:\n{link}\n\n"
        f"Últimas mensagens da conversa:\n{contexto}"
    )
