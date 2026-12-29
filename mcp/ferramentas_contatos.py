# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Ferramentas de contatos e cruzamento por telefone (ex.: com o cadastro do ERP)."""

from __future__ import annotations

from typing import Annotated

import telefone
from app import Resposta, _mascarado, ferramenta
from banco import (
    _com_transcricao,
    _conversas_do_telefone,
    _db,
    _e164,
    _filtro_numero,
    _fmt_ts,
    _limpo,
    _linha,
    _mensagem,
    como_like,
)
from config import MAX_LINHAS
from ferramentas_consulta import Busca, aviso_limite
from pydantic import Field
from saidas import ListaContatos, TelefonesCruzados

MAX_TELEFONES = 50


@ferramenta("Buscar conversa por telefone", TelefonesCruzados)
@_mascarado
def buscar_conversa_por_telefone(
    telefones: Annotated[
        list[str], Field(min_length=1, max_length=MAX_TELEFONES, description="Telefones em qualquer formato.")
    ],
    mensagens: Annotated[int, Field(ge=0, le=20, description="Últimas mensagens de cada conversa achada.")] = 0,
) -> str:
    """Acha a conversa 1:1 de cada telefone vindo de outro sistema (ex.: o ERP), com ou sem DDI, DDD e nono dígito.

    Um item com vários números separados por / ou , vale como vários, e o teto de 50 conta cada um. Sem DDD,
    compara só os 8 últimos dígitos e pode devolver mais de uma conversa para o mesmo número.
    Devolve na ordem recebida uma linha por telefone, inclusive inválidos ou sem conversa, com nome, número e última
    atividade.
    Com mensagens acima de zero, acrescenta as últimas de cada conversa, em ordem cronológica.

    Use quando já tiver os números; para procurar por nome, use listar_contatos.
    """
    mensagens = max(0, min(mensagens, 20))
    entradas = [p for t in telefones for p in telefone.separar(t)]
    if not entradas:
        return "Informe ao menos um telefone."
    if len(entradas) > MAX_TELEFONES:
        return f"Muitos telefones ({len(entradas)}). Envie no máximo {MAX_TELEFONES} por chamada."
    blocos = []
    resultados = []
    with _db() as conn:
        for entrada in entradas:
            tel = telefone.interpretar(entrada)
            if tel is None:
                blocos.append(f"{entrada} → não parece um telefone válido.")
                resultados.append({"entrada": entrada, "situacao": "inválido"})
                continue
            normalizado = tel.e164 or f"sem DDD, final {tel.sufixo}"
            chats = _conversas_do_telefone(
                conn,
                tel,
                "c.jid, c.name, c.last_message, (SELECT COUNT(*) FROM messages m WHERE m.chat_jid = c.jid) AS total",
            )
            if not chats:
                blocos.append(f"{entrada} → {normalizado} → nenhuma conversa.")
                resultados.append({"entrada": entrada, "situacao": "sem conversa", "telefone": normalizado})
                continue
            for row in chats:
                c = dict(row)
                achado = {
                    "entrada": entrada,
                    "situacao": "encontrada",
                    "telefone": _e164(c["jid"]),
                    "nome": _limpo(c["name"]) or "(sem nome)",
                    "ultima": _fmt_ts(c["last_message"] or 0),
                    "total": c["total"],
                }
                linha = (
                    f"{entrada} → {achado['telefone']} → {achado['nome']} | "
                    f"última: {achado['ultima']} | {achado['total']} mensagens"
                )
                if mensagens:
                    rows = conn.execute(
                        "SELECT *, ? AS chat_name FROM messages WHERE chat_jid = ? ORDER BY timestamp DESC LIMIT ?",
                        (c["name"], c["jid"], mensagens),
                    ).fetchall()
                    rows = _com_transcricao(conn, list(reversed(rows)))
                    linha += "".join(f"\n    {_linha(r)}" for r in rows)
                    achado["mensagens"] = [_mensagem(r) for r in rows]
                blocos.append(linha)
                resultados.append(achado)
    return Resposta("\n".join(blocos), {"resultados": resultados})


@ferramenta("Listar contatos", ListaContatos)
@_mascarado
def listar_contatos(
    busca: Busca = None, limite: Annotated[int, Field(ge=1, le=MAX_LINHAS, description="Máximo de contatos.")] = 100
) -> str:
    """Lista os contatos 1:1 (sem grupos), do mais recente ao mais antigo, com nome, telefones e última atividade. Cada
    telefone vem em E.164 e no formato nacional.

    Com 6 dígitos ou mais, busca procura no número, com ou sem DDI, DDD e nono dígito. Com menos que isso, procura
    qualquer trecho do nome, e os acentos precisam bater.

    Lê o banco local da ponte, sem chamar o WhatsApp. Avisa quando o limite corta, e não há página seguinte.

    Para cruzar telefones de outro sistema, use buscar_conversa_por_telefone; para incluir grupos, listar_conversas.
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
    contatos = []
    for r in rows:
        e164 = _e164(r["jid"])
        contatos.append(
            {
                "nome": _limpo(r["name"]) or "(sem nome)",
                "telefone": e164,
                "nacional": telefone.formato_nacional(e164),
                "ultima": _fmt_ts(r["last_message"] or 0),
            }
        )
    texto = "\n".join(f"{c['nome']} | {c['telefone']} | {c['nacional']} | última: {c['ultima']}" for c in contatos)
    return Resposta(texto + aviso_limite(len(rows), limite), {"contatos": contatos, "cortado": len(rows) >= limite})
