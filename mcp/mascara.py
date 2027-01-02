# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""
Máscara LGPD para o texto das mensagens (mesmas regras de packages/core/src/mask.ts).

CPF e CNPJ formatados são sempre mascarados. Sem pontuação, só quando o dígito
verificador bate, para não esconder telefones e outros números.
"""

from __future__ import annotations

import os
import re

_CPF_FMT = re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)")
# CNPJ numérico ou alfanumérico (formato novo de 2026: 12 letras maiúsculas ou dígitos + 2 dígitos).
_CNPJ_FMT = re.compile(r"(?<![0-9A-Z])[0-9A-Z]{2}\.[0-9A-Z]{3}\.[0-9A-Z]{3}/[0-9A-Z]{4}-\d{2}(?![0-9A-Z])")
_RAW_14 = re.compile(r"(?<![0-9A-Z])[0-9A-Z]{12}\d{2}(?![0-9A-Z])")
_RAW_11 = re.compile(r"(?<!\d)\d{11}(?!\d)")
# Código de unidade consumidora de energia (N.NNN.NNN.NNN-NN): o final tem o formato de um CPF.
_CODIGO_ENERGIA = re.compile(r"\s*\d\.\d{3}\.\d{3}\.\d{3}-\d{2}\s*")
_DIGITO_PONTO = re.compile(r"\d\.")


def _digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def _repetido(d: str) -> bool:
    return len(set(d)) == 1


def cpf_valido(texto: str) -> bool:
    """Confere os dois dígitos verificadores do CPF, com ou sem pontuação."""
    d = _digitos(texto)
    if len(d) != 11 or _repetido(d):
        return False

    def calc(n: int) -> int:
        r = (sum(int(d[i]) * (n + 1 - i) for i in range(n)) * 10) % 11
        return 0 if r == 10 else r

    return calc(9) == int(d[9]) and calc(10) == int(d[10])


def _alfanumerico(texto: str) -> str:
    return re.sub(r"[^0-9A-Z]", "", texto.upper())


def cnpj_valido(texto: str) -> bool:
    """Valor de cada caractere = código ASCII - 48 (A = 17), o que mantém o CNPJ numérico igual."""
    d = _alfanumerico(texto)
    if not re.fullmatch(r"[0-9A-Z]{12}\d{2}", d) or _repetido(d):
        return False

    def calc(n: int) -> int:
        pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if n == 12 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        r = sum((ord(d[i]) - 48) * pesos[i] for i in range(n)) % 11
        return 0 if r < 2 else 11 - r

    return calc(12) == int(d[12]) and calc(13) == int(d[13])


def mascarar_cpf(texto: str) -> str:
    """Mostra só os seis dígitos do meio: ***.456.789-**."""
    d = _digitos(texto)
    return f"***.{d[3:6]}.{d[6:9]}-**"


def mascarar_cnpj(texto: str) -> str:
    """Mostra só o miolo da raiz e a filial: **.***.345/0001-**."""
    d = _alfanumerico(texto)
    return f"**.***.{d[5:8]}/{d[8:12]}-**"


def _mascarar_cpf_formatado(m: re.Match[str]) -> str:
    """CPF colado a "dígito." é parte de um número maior: só fica sem máscara se não for um CPF válido."""
    numero_maior = _DIGITO_PONTO.fullmatch(m.string[max(0, m.start() - 2) : m.start()])
    return m.group() if numero_maior and not cpf_valido(m.group()) else mascarar_cpf(m.group())


def mascarar_documentos(texto: str) -> str:
    """Mascara CPFs e CNPJs em qualquer texto livre."""
    # O valor inteiro é um código de energia: nenhum CPF é escrito assim.
    if not texto or _CODIGO_ENERGIA.fullmatch(texto):
        return texto
    texto = _CNPJ_FMT.sub(lambda m: mascarar_cnpj(m.group()), texto)
    texto = _CPF_FMT.sub(_mascarar_cpf_formatado, texto)
    texto = _RAW_14.sub(lambda m: mascarar_cnpj(m.group()) if cnpj_valido(m.group()) else m.group(), texto)
    return _RAW_11.sub(lambda m: mascarar_cpf(m.group()) if cpf_valido(m.group()) else m.group(), texto)


def mascara_ligada() -> bool:
    """MCP_MASK_SENSITIVE=false desliga (padrão: ligada), como nos outros conectores."""
    return os.environ.get("MCP_MASK_SENSITIVE", "true").strip().lower() not in {"false", "0", "nao", "não", "no"}
