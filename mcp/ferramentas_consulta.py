# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Ferramentas de consulta: conversas, leitura, busca e mensagens recentes."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Annotated

from app import Resposta, _mascarado, ferramenta
from banco import (
    _com_transcricao,
    _db,
    _e164,
    _fmt_ts,
    _limpo,
    _linha,
    _mensagem,
    _parametros_busca,
    _parse_data,
    _resolver_contato,
    _tem_transcricoes,
    como_like,
)
from config import MAX_LINHAS, TZ
from pydantic import Field
from saidas import ConversaLida, ListaConversas, ListaMensagens

Busca = Annotated[str | None, Field(description="Parte do nome ou do telefone.")]
Contato = Annotated[str, Field(description="Nome ou telefone de uma conversa, ou nome de um grupo.")]
De = Annotated[str | None, Field(description="Início do período (AAAA-MM-DD ou DD/MM/AAAA).")]
Ate = Annotated[str | None, Field(description="Fim do período (AAAA-MM-DD ou DD/MM/AAAA).")]

_SQL_LISTAR = (
    "SELECT c.jid, c.name, c.last_message, COUNT(m.id) AS total FROM chats c "
    "LEFT JOIN messages m ON m.chat_jid = c.jid "
    "WHERE (:padroes IS NULL OR EXISTS (SELECT 1 FROM json_each(:padroes) p WHERE c.jid LIKE p.value)) "
    "AND (:nome IS NULL OR c.name LIKE :nome ESCAPE '\\') "
    "AND (:desde IS NULL OR c.last_message >= :desde) "
    "GROUP BY c.jid ORDER BY c.last_message DESC LIMIT :limite"
)
_SQL_LER = (
    "SELECT *, :nome AS chat_name FROM messages WHERE chat_jid = :jid "
    "AND timestamp >= COALESCE(:de, -9223372036854775807) AND timestamp <= COALESCE(:ate, 9223372036854775807) "
    "ORDER BY timestamp DESC LIMIT :limite"
)
_SQL_BUSCAR = (
    "SELECT m.*, c.name AS chat_name FROM messages m LEFT JOIN chats c ON c.jid = m.chat_jid "
    "WHERE m.text LIKE :termo ESCAPE '\\' "
    "AND (:jids IS NULL OR m.chat_jid IN (SELECT value FROM json_each(:jids))) "
    "AND m.timestamp >= COALESCE(:de, -9223372036854775807) AND m.timestamp <= COALESCE(:ate, 9223372036854775807) "
    "ORDER BY m.timestamp DESC LIMIT :limite"
)
# Igual à de cima, achando o termo também nos áudios transcritos (a tabela só existe com transcrição).
_SQL_BUSCAR_COM_AUDIOS = (
    "SELECT m.*, c.name AS chat_name FROM messages m LEFT JOIN chats c ON c.jid = m.chat_jid "
    "WHERE (m.text LIKE :termo ESCAPE '\\' OR EXISTS (SELECT 1 FROM transcricoes t "
    "WHERE t.chat_jid = m.chat_jid AND t.id = m.id AND t.texto LIKE :termo ESCAPE '\\')) "
    "AND (:jids IS NULL OR m.chat_jid IN (SELECT value FROM json_each(:jids))) "
    "AND m.timestamp >= COALESCE(:de, -9223372036854775807) AND m.timestamp <= COALESCE(:ate, 9223372036854775807) "
    "ORDER BY m.timestamp DESC LIMIT :limite"
)


def aviso_limite(mostradas: int, limite: int) -> str:
    """Linha final quando o limite cortou o resultado, para o modelo saber que há mais."""
    return (
        f"\n[Limite de {limite} atingido: pode haver mais. Refine a busca ou aumente o limite.]"
        if mostradas >= limite
        else ""
    )


def _ambiguo(contato: str, chats: list) -> Resposta:
    """Contato que serve para mais de uma conversa: devolve as opções em vez de escolher uma."""
    opcoes = [{"nome": _limpo(c["name"]) or "(sem nome)", "telefone": _e164(c["jid"])} for c in chats]
    aviso = f"Mais de uma conversa corresponde a {contato!r}. Especifique pelo número:"
    lista = "\n".join(f"- {o['nome']} ({o['telefone']})" for o in opcoes)
    return Resposta(f"{aviso}\n{lista}", {"aviso": aviso, "opcoes": opcoes})


@ferramenta("Listar conversas", ListaConversas)
@_mascarado
def listar_conversas(
    busca: Busca = None,
    ativas_nos_ultimos_dias: Annotated[
        int | None, Field(ge=1, le=3650, description="Só com mensagem nesse período.")
    ] = None,
    limite: Annotated[int, Field(ge=1, le=500, description="Máximo de conversas.")] = 50,
) -> str:
    """Lista conversas, inclusive grupos, da mais recente para a mais antiga: nome, telefone, última mensagem e total.

    A busca aceita parte do nome ou do número, com ou sem DDI e DDD. O filtro ativas_nos_ultimos_dias olha a data da
    última mensagem.

    Lê o banco local da ponte, sem chamar o WhatsApp. Não há deslocamento: quando o limite corta, um aviso no fim pede
    para refinar a busca ou aumentar o limite.

    Use para ver o que está ativo ou achar o nome de uma conversa. Para lê-la, use ler_conversa; para achar um texto,
    buscar_mensagens; para listar só pessoas, listar_contatos.
    """
    limite = max(1, min(limite, 500))
    desde = None
    if ativas_nos_ultimos_dias:
        desde = int((datetime.now(TZ) - timedelta(days=ativas_nos_ultimos_dias)).timestamp())
    with _db() as conn:
        rows = conn.execute(_SQL_LISTAR, {**_parametros_busca(busca), "desde": desde, "limite": limite}).fetchall()
    if not rows:
        return "Nenhuma conversa encontrada."
    conversas = [
        {
            "nome": _limpo(r["name"]) or "(sem nome)",
            "telefone": _e164(r["jid"]),
            "ultima": _fmt_ts(r["last_message"] or 0),
            "mensagens": r["total"],
        }
        for r in rows
    ]
    texto = "\n".join(
        f"{c['nome']} | {c['telefone']} | última: {c['ultima']} | {c['mensagens']} mensagens" for c in conversas
    ) + aviso_limite(len(rows), limite)
    return Resposta(texto, {"conversas": conversas, "cortado": len(rows) >= limite})


@ferramenta("Ler conversa", ConversaLida)
@_mascarado
def ler_conversa(
    contato: Contato,
    de: De = None,
    ate: Ate = None,
    ultimas: Annotated[int, Field(ge=1, le=MAX_LINHAS, description="Quantas das mensagens mais recentes.")] = 100,
) -> str:
    """Lê as mensagens de uma conversa ou de um grupo em ordem cronológica, com data, autor e áudios transcritos.

    Informe em contato o nome da conversa, uma parte dele ou o telefone. Um texto com 6 dígitos ou mais é lido como
    número, mesmo que seja nome de grupo. Se o texto servir para várias conversas e nenhuma tiver exatamente esse nome
    (maiúsculas à parte), nada é lido e voltam as opções.

    Os grupos são lidos pelo nome do grupo. A leitura vem do banco local da ponte e não marca a conversa como lida.

    O período (de e ate) vale por dias inteiros, e data inválida dá erro. Dentro dele, ultimas pega as mensagens mais
    recentes. Não há página seguinte: para um trecho antigo, use de/ate.

    Para um assunto em várias conversas, use buscar_mensagens.
    """
    ultimas = max(1, min(ultimas, MAX_LINHAS))
    with _db() as conn:
        chats = _resolver_contato(conn, contato)
        if not chats:
            return f"Nenhuma conversa encontrada para {contato!r}."
        if len(chats) > 1 and not any((c["name"] or "").lower() == contato.lower() for c in chats):
            return _ambiguo(contato, chats)
        chat = next((c for c in chats if (c["name"] or "").lower() == contato.lower()), chats[0])
        parametros = {
            "nome": chat["name"],
            "jid": chat["jid"],
            "de": _parse_data(de),
            "ate": _parse_data(ate, fim=True),
            "limite": ultimas,
        }
        rows = _com_transcricao(conn, list(reversed(conn.execute(_SQL_LER, parametros).fetchall())))
    nome, numero = _limpo(chat["name"]) or "(sem nome)", _e164(chat["jid"])
    if not rows:
        return Resposta(
            "Nenhuma mensagem no período.",
            {"contato": nome, "telefone": numero, "aviso": "Nenhuma mensagem no período."},
        )
    cab = f"Conversa com {nome} ({numero}) — {len(rows)} mensagens\n"
    return Resposta(
        cab + "\n".join(_linha(r) for r in rows),
        {"contato": nome, "telefone": numero, "mensagens": [_mensagem(r) for r in rows]},
    )


@ferramenta("Buscar mensagens", ListaMensagens)
@_mascarado
def buscar_mensagens(
    termo: Annotated[str, Field(min_length=1, max_length=200, description="Texto a encontrar.")],
    contato: Annotated[str | None, Field(description="Restringe a conversas com esse nome ou telefone.")] = None,
    de: De = None,
    ate: Ate = None,
    limite: Annotated[int, Field(ge=1, le=500, description="Máximo de mensagens.")] = 50,
) -> str:
    """Busca um trecho de texto em todas as conversas, das mensagens mais recentes às antigas.

    Inclui os áudios já transcritos, e cada achado traz data, conversa, autor e texto.

    O termo é literal (% e _ valem como texto) e só ignora maiúsculas em letras sem acento, então os acentos precisam
    bater. contato restringe às conversas com esse nome ou telefone, e de/ate valem por dias inteiros.
    Quando o limite corta, um aviso no fim diz que pode haver mais.

    Para ler uma conversa inteira, use ler_conversa; para achar a conversa de um telefone,
    buscar_conversa_por_telefone.
    """
    limite = max(1, min(limite, 500))
    with _db() as conn:
        jids = None
        if contato:
            chats = _resolver_contato(conn, contato)
            if not chats:
                return f"Nenhuma conversa encontrada para {contato!r}."
            jids = json.dumps([c["jid"] for c in chats])
        parametros = {
            "termo": como_like(termo),
            "jids": jids,
            "de": _parse_data(de),
            "ate": _parse_data(ate, fim=True),
            "limite": limite,
        }
        sql = _SQL_BUSCAR_COM_AUDIOS if _tem_transcricoes(conn) else _SQL_BUSCAR
        rows = _com_transcricao(conn, conn.execute(sql, parametros).fetchall())
    if not rows:
        return f"Nenhuma mensagem contém {termo!r}."
    return Resposta(
        "\n".join(_linha(r, com_contato=True) for r in rows) + aviso_limite(len(rows), limite),
        {"mensagens": [_mensagem(r, com_contato=True) for r in rows], "cortado": len(rows) >= limite},
    )


@ferramenta("Mensagens recentes", ListaMensagens)
@_mascarado
def listar_mensagens_recentes(
    horas: Annotated[
        int, Field(ge=1, le=24 * 31, description="Quantas horas para trás, contadas a partir de agora.")
    ] = 24,
    limite: Annotated[
        int, Field(ge=1, le=MAX_LINHAS, description="Máximo de mensagens somando todas as conversas.")
    ] = 200,
) -> str:
    """Lista as mensagens recentes de todas as conversas, agrupadas por conversa, para resumir o período.

    Vêm as das últimas horas pedidas, em ordem cronológica dentro de cada conversa.

    Lê o banco local da ponte, sem chamar o WhatsApp, e mostra o áudio já transcrito quando houver.

    O limite vale para o total, não por conversa: uma conversa movimentada pode tirar as outras. Ficam as mais recentes
    e a resposta diz o total. Para ver as cortadas, aumente limite ou use ler_conversa.

    Não aceita datas: para um dia específico de uma conversa, use ler_conversa com de/ate.

    Para só as conversas que esperam resposta, use listar_conversas_sem_resposta; para um assunto, buscar_mensagens.
    """
    horas = max(1, min(horas, 24 * 31))
    limite = max(1, min(limite, MAX_LINHAS))
    desde = int((datetime.now(TZ) - timedelta(hours=horas)).timestamp())
    with _db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM messages WHERE timestamp >= ?", (desde,)).fetchone()[0]
        # As mais recentes primeiro (o corte do LIMIT não pode depender da ordem dos jids);
        # depois agrupa por conversa e põe em ordem cronológica para leitura.
        rows = conn.execute(
            "SELECT m.*, c.name AS chat_name FROM messages m LEFT JOIN chats c ON c.jid = m.chat_jid "
            "WHERE m.timestamp >= ? ORDER BY m.timestamp DESC LIMIT ?",
            (desde, limite),
        ).fetchall()
        rows = sorted(rows, key=lambda r: (r["chat_jid"], r["timestamp"]))
        rows = _com_transcricao(conn, rows)
    if not rows:
        return f"Nenhuma mensagem nas últimas {horas} horas."
    texto = "\n".join(_linha(r, com_contato=True) for r in rows)
    dados = {"mensagens": [_mensagem(r, com_contato=True) for r in rows]}
    if total > len(rows):
        texto += f"\n[Mostrando as {len(rows)} mais recentes de {total}. Diminua as horas ou aumente o limite.]"
        dados |= {"cortado": True, "total": total}
    return Resposta(texto, dados)
