# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Ferramentas de contatos e cruzamento por telefone (ex.: com o cadastro do ERP)."""

from __future__ import annotations

import telefone
from app import SO_LEITURA, _mascarado, mcp
from banco import _com_transcricao, _conversas_do_telefone, _db, _e164, _filtro_numero, _fmt_ts, _linha, como_like
from config import MAX_LINHAS

MAX_TELEFONES = 50


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def buscar_conversa_por_telefone(telefones: list[str], mensagens: int = 0) -> str:
    """Relaciona telefones do ERP ou de outro cadastro às conversas 1:1 no WhatsApp.

    Use listar_contatos quando não houver telefone de partida e ler_conversa para o contexto completo. Telefone
    sem correspondência gera uma linha de aviso, sem erro global. Normaliza DDI, DDD e nono dígito antes da busca.

    telefones: até 50 valores em formatos livres, separados por , / ou ;.
    mensagens: mensagens recentes por correspondência, de 0 a 20; padrão 0.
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
            for row in chats:
                c = dict(row)
                linha = (
                    f"{entrada} → {_e164(c['jid'])} → {c['name'] or '(sem nome)'} | "
                    f"última: {_fmt_ts(c['last_message'] or 0)} | {c['total']} mensagens"
                )
                if mensagens:
                    rows = conn.execute(
                        "SELECT *, ? AS chat_name FROM messages WHERE chat_jid = ? ORDER BY timestamp DESC LIMIT ?",
                        (c["name"], c["jid"], mensagens),
                    ).fetchall()
                    linha += "".join(f"\n    {_linha(r)}" for r in _com_transcricao(conn, list(reversed(rows))))
                blocos.append(linha)
    return "\n".join(blocos)


@mcp.tool(annotations=SO_LEITURA)
@_mascarado
def listar_contatos(busca: str | None = None, limite: int = 100) -> str:
    """Lista contatos 1:1 com nome, telefone E.164 e formato nacional, excluindo grupos.

    Use buscar_conversa_por_telefone para cruzar telefones conhecidos e ler_conversa para abrir um contato.
    Sem correspondências, devolve um aviso. A ordenação começa pelo contato mais recentemente ativo.

    busca: parte do nome ou telefone em formato livre, opcional.
    limite: máximo de contatos, de 1 a 2000; padrão 100.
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
