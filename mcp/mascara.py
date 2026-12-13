# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Máscara LGPD para o texto das mensagens (mesmas regras de packages/core/src/mask.ts).

CPF e CNPJ formatados são sempre mascarados. Sem pontuação, só quando o dígito
verificador bate, para não esconder telefones e outros números.
"""

from __future__ import annotations

import os
import re

_CPF_FMT = re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)")
_CNPJ_FMT = re.compile(r"(?<!\d)\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}(?!\d)")
_RAW_14 = re.compile(r"(?<!\d)\d{14}(?!\d)")
_RAW_11 = re.compile(r"(?<!\d)\d{11}(?!\d)")


def _digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def _repetido(d: str) -> bool:
    return len(set(d)) == 1


def cpf_valido(texto: str) -> bool:
    d = _digitos(texto)
    if len(d) != 11 or _repetido(d):
        return False

    def calc(n: int) -> int:
        r = (sum(int(d[i]) * (n + 1 - i) for i in range(n)) * 10) % 11
        return 0 if r == 10 else r

    return calc(9) == int(d[9]) and calc(10) == int(d[10])


def cnpj_valido(texto: str) -> bool:
    d = _digitos(texto)
    if len(d) != 14 or _repetido(d):
        return False

    def calc(n: int) -> int:
        pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if n == 12 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        r = sum(int(d[i]) * pesos[i] for i in range(n)) % 11
        return 0 if r < 2 else 11 - r

    return calc(12) == int(d[12]) and calc(13) == int(d[13])


def mascarar_cpf(texto: str) -> str:
    d = _digitos(texto)
    return f"***.{d[3:6]}.{d[6:9]}-**"


def mascarar_cnpj(texto: str) -> str:
    d = _digitos(texto)
    return f"**.***.{d[5:8]}/{d[8:12]}-**"


def mascarar_documentos(texto: str) -> str:
    """Mascara CPFs e CNPJs em qualquer texto livre."""
    if not texto:
        return texto
    texto = _CNPJ_FMT.sub(lambda m: mascarar_cnpj(m.group()), texto)
    texto = _CPF_FMT.sub(lambda m: mascarar_cpf(m.group()), texto)
    texto = _RAW_14.sub(lambda m: mascarar_cnpj(m.group()) if cnpj_valido(m.group()) else m.group(), texto)
    return _RAW_11.sub(lambda m: mascarar_cpf(m.group()) if cpf_valido(m.group()) else m.group(), texto)


def mascara_ligada() -> bool:
    """MCP_MASK_SENSITIVE=false desliga (padrão: ligada), como nos outros conectores."""
    return os.environ.get("MCP_MASK_SENSITIVE", "true").strip().lower() not in {"false", "0", "nao", "não", "no"}
