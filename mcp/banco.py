# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Acesso somente leitura ao SQLite da ponte e utilitários de busca."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timedelta

import config
import telefone
from config import DB_PATH, TZ

MIDIAS = ("imagem", "vídeo", "documento")  # tipos cujo arquivo a ponte baixa com -midias
EXTENSOES_MIDIA = (".jpg", ".png", ".webp", ".pdf", ".docx", ".txt", ".csv", ".mp4", ".3gp")
_ID_ARQUIVO = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
# As consultas são textos fixos: listas entram num só parâmetro, em JSON, lido por json_each.
_SQL_POR_JIDS = (  # números completos: usa a chave primária
    "SELECT c.jid, c.name, c.last_message, (SELECT COUNT(*) FROM messages m WHERE m.chat_jid = c.jid) AS total "
    "FROM chats c WHERE c.jid IN (SELECT value FROM json_each(?)) ORDER BY c.last_message DESC LIMIT 10"
)
_SQL_POR_SUFIXO = (  # sem DDD: compara o final
    "SELECT c.jid, c.name, c.last_message, (SELECT COUNT(*) FROM messages m WHERE m.chat_jid = c.jid) AS total "
    "FROM chats c WHERE c.jid LIKE ? ORDER BY c.last_message DESC LIMIT 10"
)
_SQL_RESOLVER = (
    "SELECT c.jid, c.name FROM chats c WHERE CASE WHEN :padroes IS NULL THEN c.name LIKE :nome ESCAPE '\\' "
    "ELSE EXISTS (SELECT 1 FROM json_each(:padroes) p WHERE c.jid LIKE p.value) END "
    "ORDER BY c.last_message DESC LIMIT 10"
)


def _arquivo_midia(id_: str) -> str | None:
    """Caminho do arquivo baixado pela ponte para a mensagem, ou None (desligado, id estranho ou sem arquivo)."""
    if not config.MIDIAS_DIR or not _ID_ARQUIVO.match(id_):
        return None
    caminhos = (os.path.join(config.MIDIAS_DIR, id_ + extensao) for extensao in EXTENSOES_MIDIA)
    return next((c for c in caminhos if os.path.isfile(c)), None)


def _com_arquivo(r) -> str:
    """Id da mensagem quando há arquivo para ver_midia; vazio caso contrário."""
    return r["id"] if r["kind"] in MIDIAS and _arquivo_midia(r["id"]) else ""


def como_like(trecho: str) -> str:
    r"""Padrão LIKE para "contém `trecho`", com %, _ e \ tratados como texto literal.

    Use junto de `ESCAPE '\'` na consulta.
    """
    escapado = trecho.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escapado}%"


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=5)
    conn.execute("PRAGMA query_only = ON")  # segunda trava, além do mode=ro
    conn.row_factory = sqlite3.Row
    return conn


def _limpo(texto: str | None) -> str:
    """Nome ou remetente (escritos por terceiros) numa linha só: quebras e caracteres de controle viram espaço.

    Assim um nome não consegue forjar uma linha nova de mensagem na resposta.
    """
    return "".join(" " if (c < " " or c == "\x7f") else c for c in (texto or "")).strip()


def _fmt_ts(ts: int) -> str:
    return datetime.fromtimestamp(ts, TZ).strftime("%d/%m/%Y %H:%M")


def _parse_data(valor: str | None, fim: bool = False) -> int | None:
    """Aceita AAAA-MM-DD ou DD/MM/AAAA. Para 'fim', vai até 23:59:59 do dia."""
    if not valor:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            d = datetime.strptime(valor.strip(), fmt).replace(tzinfo=TZ)
            if fim:
                d += timedelta(days=1, seconds=-1)
            return int(d.timestamp())
        except ValueError:
            continue
    raise ValueError(f"Data inválida: {valor!r}. Use AAAA-MM-DD ou DD/MM/AAAA.")


def _numero(jid: str) -> str:
    return jid.split("@", 1)[0]


def _e164(jid: str) -> str:
    """Número da conversa para exibir: E.164 nas conversas 1:1, o identificador nos grupos."""
    return telefone.e164_do_jid(jid) or _numero(jid)


def _padroes_do_telefone(tel: telefone.Telefone) -> list[str]:
    """Padrões LIKE sobre c.jid de um telefone (com e sem o nono dígito; sem DDD, pelos 8 finais)."""
    if tel.variantes:
        return [f"{v}@s.whatsapp.net" for v in tel.variantes]
    return [f"%{tel.sufixo}@s.whatsapp.net"] if tel.sufixo else []


def _conversas_do_telefone(conn: sqlite3.Connection, tel: telefone.Telefone) -> list[sqlite3.Row]:
    """Conversas 1:1 de um telefone interpretado, com última atividade e total de mensagens."""
    if not (padroes := _padroes_do_telefone(tel)):
        return []
    if tel.variantes:
        return conn.execute(_SQL_POR_JIDS, (json.dumps(padroes),)).fetchall()
    return conn.execute(_SQL_POR_SUFIXO, (padroes[0],)).fetchall()


def _filtro_numero(busca: str) -> list[str] | None:
    """Padrões LIKE sobre c.jid para uma busca que tem cara de número, ou None se for nome."""
    digitos = "".join(c for c in busca if c.isdigit())
    if len(digitos) < 6:
        return None
    tel = telefone.interpretar(busca)
    return (tel and _padroes_do_telefone(tel)) or [f"%{digitos}%"]  # trecho de número


def _parametros_busca(busca: str | None) -> dict[str, str | None]:
    """Parâmetros :padroes e :nome de uma busca por número ou por nome; sem busca, os dois ficam nulos."""
    padroes = _filtro_numero(busca) if busca else None
    if padroes:
        return {"padroes": json.dumps(padroes), "nome": None}
    return {"padroes": None, "nome": como_like(busca) if busca else None}


def _resolver_contato(conn: sqlite3.Connection, contato: str) -> list[sqlite3.Row]:
    """Encontra conversas por telefone (qualquer formato, ou parte do número) ou por nome (parcial)."""
    parametros = _parametros_busca(contato)
    if parametros["padroes"] is None:
        parametros["nome"] = como_like(contato)  # contato vazio casa com qualquer nome
    return conn.execute(_SQL_RESOLVER, parametros).fetchall()


def _tem_transcricoes(conn: sqlite3.Connection) -> bool:
    """Diz se há a tabela transcricoes (a ponte com -transcricao a cria; bancos antigos não a têm)."""
    return (
        conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'transcricoes'").fetchone()
        is not None
    )


def _com_transcricao(conn: sqlite3.Connection, rows: list) -> list:
    """Junta às mensagens de voz o texto transcrito pela ponte, se houver."""
    if not any(r["kind"] == "áudio" for r in rows) or not _tem_transcricoes(conn):
        return rows
    saida = []
    for r in rows:
        d = dict(r)
        if r["kind"] == "áudio":
            t = conn.execute(
                "SELECT texto FROM transcricoes WHERE chat_jid = ? AND id = ?", (r["chat_jid"], r["id"])
            ).fetchone()
            d["transcricao"] = t["texto"] if t else None
        saida.append(d)
    return saida


def _audio(r) -> str:
    """Áudio: duração (pontes novas) e o texto transcrito; sem texto e com transcrição sob demanda, o id."""
    texto = r["text"] or ""
    duracao = f" {texto}" if texto[:1].isdigit() else ""
    transcricao = r["transcricao"] if "transcricao" in r.keys() else None
    if transcricao is not None:
        return f"[áudio{duracao}] " + (transcricao.replace("\n", " ⏎ ") or "(sem fala)")
    return f"[áudio{duracao} #{r['id']}]" if config.TRANSCRICAO_URL else f"[áudio{duracao}]"


def _linha(r, com_contato: bool = False) -> str:
    if r["kind"] == "áudio":
        texto, tipo = "", _audio(r)
    else:
        texto = (r["text"] or "").replace("\n", " ⏎ ")
        id_ = _com_arquivo(r)
        rotulo = f"{r['kind']} #{id_}" if id_ else r["kind"]
        tipo = "" if r["kind"] == "texto" else f"[{rotulo}] "
    prefixo = f"{_limpo(r['chat_name']) or _e164(r['chat_jid'])} | " if com_contato else ""
    return f"[{_fmt_ts(r['timestamp'])}] {prefixo}{_limpo(r['sender'])}: {tipo}{texto}"


def _mensagem(r, com_contato: bool = False) -> dict:
    """Devolve em campos (structuredContent) a mesma mensagem de `_linha`."""
    if r["kind"] == "áudio":
        texto, tipo = _audio(r), "áudio"
    else:
        texto, tipo = (r["text"] or ""), r["kind"]
    dados = {"data": _fmt_ts(r["timestamp"]), "autor": _limpo(r["sender"]), "tipo": tipo, "texto": texto}
    if id_ := _com_arquivo(r):
        dados["midia"] = id_
    if com_contato:
        dados["conversa"] = _limpo(r["chat_name"]) or _e164(r["chat_jid"])
    return dados
