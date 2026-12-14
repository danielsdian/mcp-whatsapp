# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Ferramentas de contatos e cruzamento por telefone (ex.: com o cadastro do ERP)."""

from __future__ import annotations

import telefone
from app import SO_LEITURA, _mascarado, mcp
from banco import _conversas_do_telefone, como_like, _db, _e164, _filtro_numero, _fmt_ts, _linha
from config import MAX_LINHAS


MAX_TELEFONES = 50


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def buscar_conversa_por_telefone(telefones: list[str], mensagens: int = 0) -> str:
    """Acha a conversa de cada telefone, em qualquer formato, para cruzar com outro sistema (ex.: o ERP).

    Use com os telefones do cadastro de pessoas, inquilinos ou proprietários do ERP para saber
    quem é quem no WhatsApp. Aceita até 50 telefones por chamada, cada um como veio do cadastro:
    '(11) 90000-0001', '11900000001', '+55 11 90000-0001', '0xx11 90000-0001', com ou sem o
    nono dígito, ou vários no mesmo campo separados por '/', ',' ou ';'. Sem DDD, busca pelos
    8 dígitos finais e pode achar mais de uma conversa.

    telefones: lista de telefones (máx. 50).
    mensagens: quantas mensagens mais recentes de cada conversa achada trazer (0 a 20, padrão 0).
    """
    mensagens = max(0, min(mensagens, 20))
    entradas = [p for t in telefones for p in telefone.separar(t)]
    if not entradas:
        return "Informe ao menos um telefone."
    if len(entradas) > MAX_TELEFONES:
        return f"Muitos telefones ({len(entradas)}). Envie no máximo {MAX_TELEFONES} por chamada."
    blocos = []
    with _db() as conn:
        for entrada in entradas:
            tel = telefone.interpretar(entrada)
            if tel is None:
                blocos.append(f"{entrada} → não parece um telefone válido.")
                continue
            normalizado = tel.e164 or f"sem DDD, final {tel.sufixo}"
            chats = _conversas_do_telefone(
                conn,
                tel,
                "c.jid, c.name, c.last_message, (SELECT COUNT(*) FROM messages m WHERE m.chat_jid = c.jid) AS total",
            )
            if not chats:
                blocos.append(f"{entrada} → {normalizado} → nenhuma conversa.")
                continue
            for c in chats:
                linha = (
                    f"{entrada} → {_e164(c['jid'])} → {c['name'] or '(sem nome)'} | "
                    f"última: {_fmt_ts(c['last_message'] or 0)} | {c['total']} mensagens"
                )
                if mensagens:
                    rows = conn.execute(
                        "SELECT *, ? AS chat_name FROM messages WHERE chat_jid = ? ORDER BY timestamp DESC LIMIT ?",
                        (c["name"], c["jid"], mensagens),
                    ).fetchall()
                    linha += "".join(f"\n    {_linha(r)}" for r in reversed(rows))
                blocos.append(linha)
    return "\n".join(blocos)


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def listar_contatos(busca: str | None = None, limite: int = 200) -> str:
    """Lista os contatos com conversa 1:1: nome, telefone em E.164 e no formato nacional.

    Bom para cruzar em lote com o cadastro de pessoas do ERP: o E.164 (+5511900000001) já vem
    com o nono dígito, no mesmo formato que buscar_conversa_por_telefone devolve. Grupos e
    contatos de número oculto ficam de fora.

    busca: parte do nome, ou o telefone em qualquer formato (opcional).
    limite: máximo de contatos (1 a 2000, padrão 200).
    """
    limite = max(1, min(limite, MAX_LINHAS))
    sql = "SELECT c.jid, c.name, c.last_message FROM chats c WHERE c.jid LIKE '%@s.whatsapp.net'"
    params: list = []
    if busca:
        if filtro := _filtro_numero(busca):
            sql += f" AND {filtro[0]}"
            params += filtro[1]
        else:
            sql += " AND c.name LIKE ? ESCAPE '\\'"
            params.append(como_like(busca))
    sql += " ORDER BY c.last_message DESC LIMIT ?"
    params.append(limite)
    with _db() as conn:
        rows = conn.execute(sql, params).fetchall()
    if not rows:
        return "Nenhum contato encontrado."
    linhas = []
    for r in rows:
        e164 = _e164(r["jid"])
        linhas.append(
            f"{r['name'] or '(sem nome)'} | {e164} | {telefone.formato_nacional(e164)} | "
            f"última: {_fmt_ts(r['last_message'] or 0)}"
        )
    return "\n".join(linhas)
