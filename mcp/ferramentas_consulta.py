# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Ferramentas de consulta: conversas, leitura, busca e mensagens recentes."""

from __future__ import annotations

from datetime import datetime, timedelta

from app import SO_LEITURA, _mascarado, mcp
from banco import (
    _com_transcricao,
    _db,
    _e164,
    _filtro_numero,
    _fmt_ts,
    _linha,
    _parse_data,
    _resolver_contato,
    _tem_transcricoes,
    como_like,
)
from config import MAX_LINHAS, TZ


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def listar_conversas(busca: str | None = None, ativas_nos_ultimos_dias: int | None = None, limite: int = 50) -> str:
    """Lista conversas com contato, número, última mensagem e quantidade de mensagens.

    Use buscar_mensagens para pesquisar texto ou ler_conversa para abrir o histórico. Sem registros,
    devolve um aviso. Ordena pela atividade mais recente; busca filtra nome ou telefone e o limite padrão é 50.

    busca: parte do nome ou telefone em formato livre, opcional.
    ativas_nos_ultimos_dias: só conversas com mensagem no período; inteiro opcional.
    limite: máximo de conversas, de 1 a 500; padrão 50.
    """
    limite = max(1, min(limite, 500))
    sql = (
        "SELECT c.jid, c.name, c.last_message, COUNT(m.id) AS total FROM chats c "
        "LEFT JOIN messages m ON m.chat_jid = c.jid WHERE 1=1"
    )
    params: list = []
    if busca:
        if filtro := _filtro_numero(busca):
            sql += f" AND {filtro[0]}"
            params += filtro[1]
        else:
            sql += " AND c.name LIKE ? ESCAPE '\\'"
            params.append(como_like(busca))
    if ativas_nos_ultimos_dias:
        sql += " AND c.last_message >= ?"
        params.append(int((datetime.now(TZ) - timedelta(days=ativas_nos_ultimos_dias)).timestamp()))
    sql += " GROUP BY c.jid ORDER BY c.last_message DESC LIMIT ?"
    params.append(limite)
    with _db() as conn:
        rows = conn.execute(sql, params).fetchall()
    if not rows:
        return "Nenhuma conversa encontrada."
    return "\n".join(
        f"{r['name'] or '(sem nome)'} | {_e164(r['jid'])} | última: {_fmt_ts(r['last_message'] or 0)} | {r['total']} mensagens"
        for r in rows
    )


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def ler_conversa(contato: str, de: str | None = None, ate: str | None = None, ultimas: int = 100) -> str:
    """Lê uma conversa em ordem cronológica e devolve texto, tipo e horário de cada mensagem.

    Use buscar_mensagens para localizar termos ou conversas_sem_resposta para pendências. Sem mensagens no
    período, devolve um aviso. Quando houver ambiguidades, informa as opções; o limite padrão é 100.

    contato: nome ou telefone em formato livre, obrigatoriamente uma conversa.
    de / ate: limites do período em AAAA-MM-DD ou DD/MM/AAAA, opcionais.
    ultimas: mensagens mais recentes, de 1 a 2000; padrão 100.
    """
    ultimas = max(1, min(ultimas, MAX_LINHAS))
    with _db() as conn:
        chats = _resolver_contato(conn, contato)
        if not chats:
            return f"Nenhuma conversa encontrada para {contato!r}."
        if len(chats) > 1 and not any((c["name"] or "").lower() == contato.lower() for c in chats):
            opcoes = "\n".join(f"- {c['name'] or '(sem nome)'} ({_e164(c['jid'])})" for c in chats)
            return f"Mais de uma conversa corresponde a {contato!r}. Especifique pelo número:\n{opcoes}"
        chat = next((c for c in chats if (c["name"] or "").lower() == contato.lower()), chats[0])
        sql = "SELECT *, ? AS chat_name FROM messages WHERE chat_jid = ?"
        params: list = [chat["name"], chat["jid"]]
        if (t := _parse_data(de)) is not None:
            sql += " AND timestamp >= ?"
            params.append(t)
        if (t := _parse_data(ate, fim=True)) is not None:
            sql += " AND timestamp <= ?"
            params.append(t)
        sql += " ORDER BY timestamp DESC LIMIT ?"
        params.append(ultimas)
        rows = _com_transcricao(conn, list(reversed(conn.execute(sql, params).fetchall())))
    if not rows:
        return "Nenhuma mensagem no período."
    cab = f"Conversa com {chat['name'] or '(sem nome)'} ({_e164(chat['jid'])}) — {len(rows)} mensagens\n"
    return cab + "\n".join(_linha(r) for r in rows)


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def buscar_mensagens(
    termo: str, contato: str | None = None, de: str | None = None, ate: str | None = None, limite: int = 50
) -> str:
    """Busca mensagens por termo e também procura o texto em áudios já transcritos.

    Use ler_conversa para ler o contexto completo e listar_conversas para localizar uma conversa. Sem ocorrências,
    devolve um aviso. Os resultados ficam em ordem cronológica inversa e respeitam o limite informado.

    termo: texto a encontrar, obrigatório.
    contato: nome ou número para restringir, opcional.
    de / ate: período em AAAA-MM-DD ou DD/MM/AAAA, opcional.
    limite: máximo de mensagens, de 1 a 500; padrão 50.
    """
    limite = max(1, min(limite, 500))
    sql = (
        "SELECT m.*, c.name AS chat_name FROM messages m LEFT JOIN chats c ON c.jid = m.chat_jid "
        "WHERE (m.text LIKE ? ESCAPE '\\'"
    )
    params: list = [como_like(termo)]
    with _db() as conn:
        if _tem_transcricoes(conn):  # também acha o termo dentro dos áudios transcritos
            sql += (
                " OR EXISTS (SELECT 1 FROM transcricoes t WHERE t.chat_jid = m.chat_jid AND t.id = m.id"
                " AND t.texto LIKE ? ESCAPE '\\')"
            )
            params.append(como_like(termo))
        sql += ")"
        if contato:
            chats = _resolver_contato(conn, contato)
            if not chats:
                return f"Nenhuma conversa encontrada para {contato!r}."
            sql += f" AND m.chat_jid IN ({','.join('?' * len(chats))})"
            params += [c["jid"] for c in chats]
        if (t := _parse_data(de)) is not None:
            sql += " AND m.timestamp >= ?"
            params.append(t)
        if (t := _parse_data(ate, fim=True)) is not None:
            sql += " AND m.timestamp <= ?"
            params.append(t)
        sql += " ORDER BY m.timestamp DESC LIMIT ?"
        params.append(limite)
        rows = _com_transcricao(conn, conn.execute(sql, params).fetchall())
    if not rows:
        return f"Nenhuma mensagem contém {termo!r}."
    return "\n".join(_linha(r, com_contato=True) for r in rows)


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def mensagens_recentes(horas: int = 24, limite: int = 200) -> str:
    """Lista mensagens recentes de todas as conversas como resumo do período.

    Use buscar_mensagens para texto específico ou ler_conversa para contexto de um contato. Sem mensagens,
    devolve um aviso e os resultados são limitados em ordem por conversa e horário.

    horas: período, de 1 a 744; padrão 24.
    limite: máximo de mensagens, de 1 a 2000; padrão 200.
    """
    horas = max(1, min(horas, 24 * 31))
    limite = max(1, min(limite, MAX_LINHAS))
    desde = int((datetime.now(TZ) - timedelta(hours=horas)).timestamp())
    with _db() as conn:
        rows = conn.execute(
            "SELECT m.*, c.name AS chat_name FROM messages m LEFT JOIN chats c ON c.jid = m.chat_jid "
            "WHERE m.timestamp >= ? ORDER BY m.chat_jid, m.timestamp LIMIT ?",
            (desde, limite),
        ).fetchall()
        rows = _com_transcricao(conn, rows)
    if not rows:
        return f"Nenhuma mensagem nas últimas {horas} horas."
    return "\n".join(_linha(r, com_contato=True) for r in rows)
