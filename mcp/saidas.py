# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""Formato das respostas (outputSchema e structuredContent) de cada ferramenta.

O texto continua sendo a resposta principal; estes modelos descrevem os mesmos dados em campos.
Todo campo tem padrão, para que uma resposta sem resultado (só `aviso`) também valide.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


def _enxugar(esquema: dict[str, Any]) -> None:
    """Tira do esquema o que só gasta tokens na listagem: títulos repetidos, padrões e o ramo null.

    Campos vazios ou None nunca vão no structuredContent (exclude_unset/exclude_none), então o esquema
    pode anunciar só o tipo de verdade; quem é obrigatório continua em `required`.
    """
    esquema.pop("title", None)
    for campo in esquema.get("properties", {}).values():
        campo.pop("title", None)
        campo.pop("default", None)
        ramos = campo.get("anyOf")
        if ramos and {"type": "null"} in ramos:
            resto = [r for r in ramos if r != {"type": "null"}]
            if len(resto) == 1:
                campo.pop("anyOf")
                campo.update(resto[0])


class _Modelo(BaseModel):
    model_config = ConfigDict(json_schema_extra=_enxugar)


class _Base(_Modelo):
    model_config = ConfigDict(extra="forbid", json_schema_extra=_enxugar)

    aviso: str | None = Field(None, description="Motivo de não haver resultado, ou alerta sobre ele.")


class Mensagem(_Modelo):
    data: str = Field(description="DD/MM/AAAA HH:MM, America/Sao_Paulo.")
    conversa: str | None = Field(None, description="Nome ou telefone da conversa, nas buscas em várias.")
    autor: str
    tipo: str = Field(description="texto, áudio, imagem, documento etc.")
    texto: str = Field(description="Texto ou transcrição; vazio se não houver.")
    midia: str | None = Field(None, description="Id para ver_midia, quando há arquivo.")


class Opcao(_Modelo):
    nome: str
    telefone: str


class Conversa(_Modelo):
    nome: str
    telefone: str = Field(description="E.164 (1:1) ou id do grupo.")
    ultima: str = Field(description="Data da última mensagem.")
    mensagens: int = Field(description="Total de mensagens gravadas.")


class ListaConversas(_Base):
    conversas: list[Conversa] = []
    cortado: bool = Field(False, description="True se o limite cortou o resultado.")


class ConversaLida(_Base):
    contato: str | None = None
    telefone: str | None = None
    mensagens: list[Mensagem] = []
    opcoes: list[Opcao] = Field([], description="Conversas possíveis quando o contato é ambíguo.")


class ListaMensagens(_Base):
    mensagens: list[Mensagem] = []
    cortado: bool = Field(False, description="True se o limite cortou o resultado.")
    total: int | None = Field(None, description="Total no período, quando há mais que o limite.")


class Contato(_Modelo):
    nome: str
    telefone: str = Field(description="E.164.")
    nacional: str = Field(description="Formato nacional, ex.: (11) 90000-0000.")
    ultima: str = Field(description="Data da última mensagem.")


class ListaContatos(_Base):
    contatos: list[Contato] = []
    cortado: bool = Field(False, description="True se o limite cortou o resultado.")


class ResultadoTelefone(_Modelo):
    entrada: str = Field(description="Telefone como foi informado.")
    situacao: Literal["encontrada", "sem conversa", "inválido"]
    telefone: str | None = Field(None, description="E.164 da conversa, ou a forma normalizada.")
    nome: str | None = None
    ultima: str | None = None
    total: int | None = Field(None, description="Total de mensagens gravadas.")
    mensagens: list[Mensagem] = []


class TelefonesCruzados(_Base):
    resultados: list[ResultadoTelefone] = []


class Pendente(_Modelo):
    nome: str
    telefone: str
    esperando: str = Field(description="Tempo desde a última mensagem do contato.")
    pendentes: int = Field(description="Mensagens do contato desde a última resposta.")
    ultima: Mensagem


class ListaPendentes(_Base):
    conversas: list[Pendente] = []


class Rascunho(_Base):
    contato: str | None = None
    telefone: str | None = None
    texto: str | None = None
    link: str | None = Field(None, description="wa.me com o texto preenchido, para o usuário enviar.")
    enviado: Literal[False] = Field(False, description="Sempre false: nada é enviado.")
    ultimas: list[Mensagem] = Field([], description="Últimas mensagens da conversa, para conferir.")
    opcoes: list[Opcao] = Field([], description="Conversas possíveis quando o contato é ambíguo.")


class Transcricao(_Modelo):
    id: str
    data: str | None = None
    conversa: str | None = None
    autor: str | None = None
    texto: str | None = Field(None, description="Transcrição; ausente se falhou.")
    erro: str | None = Field(None, description="Motivo da falha.")


class ListaTranscricoes(_Base):
    audios: list[Transcricao] = []
