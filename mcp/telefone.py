# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
"""
Telefones em E.164, para cruzar números vindos de outro sistema (ex.: o ERP) com as conversas.

O WhatsApp guarda cada conversa pelo número completo, só com dígitos
(5511900000001@s.whatsapp.net). Cadastros costumam ter o número em outros
formatos: com ou sem DDI, com zero de discagem, com código de operadora e,
no Brasil, com ou sem o nono dígito do celular. Contas antigas ainda aparecem
no WhatsApp sem o nono dígito, então a busca tenta as duas formas.

Nada aqui acessa a rede ou outro conector: é só texto.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DDI_BRASIL = "55"
# DDDs válidos no Brasil (Anatel).
_DDDS = {
    11,
    12,
    13,
    14,
    15,
    16,
    17,
    18,
    19,
    21,
    22,
    24,
    27,
    28,
    31,
    32,
    33,
    34,
    35,
    37,
    38,
    41,
    42,
    43,
    44,
    45,
    46,
    47,
    48,
    49,
    51,
    53,
    54,
    55,
    61,
    62,
    63,
    64,
    65,
    66,
    67,
    68,
    69,
    71,
    73,
    74,
    75,
    77,
    79,
    81,
    82,
    83,
    84,
    85,
    86,
    87,
    88,
    89,
    91,
    92,
    93,
    94,
    95,
    96,
    97,
    98,
    99,
}
_SEPARADORES = re.compile(r"[,;/|\r\n]|\b(?:ou|e)\b", re.I)
# Prefixos não geográficos (0800, 0300, 0500, 0900): não têm DDD nem E.164.
_NAO_GEOGRAFICO = re.compile(r"^0[3589]00")


@dataclass(frozen=True)
class Telefone:
    """
    Número interpretado.

    e164: +5511900000001 quando o número está completo; None se faltou o DDD.
    variantes: números só com dígitos (como no WhatsApp) que valem para este telefone.
    sufixo: últimos 8 dígitos, usado quando o número veio sem DDD.
    """

    entrada: str
    e164: str | None
    variantes: tuple[str, ...]
    sufixo: str | None = None


def _digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def _brasil(nacional: str) -> list[str]:
    """Recebe DDD + número (10 ou 11 dígitos) e devolve as formas completas, a canônica primeiro."""
    ddd, numero = nacional[:2], nacional[2:]
    if int(ddd) not in _DDDS:
        return []
    if len(numero) == 9 and numero[0] == "9":
        # Celular com nono dígito: o WhatsApp pode ter a conta sem ele.
        return [DDI_BRASIL + ddd + numero, DDI_BRASIL + ddd + numero[1:]]
    if len(numero) == 8 and numero[0] in "6789":
        # Celular no formato antigo: a forma canônica ganha o nono dígito.
        return [DDI_BRASIL + ddd + "9" + numero, DDI_BRASIL + ddd + numero]
    if len(numero) == 8 and numero[0] in "2345":
        return [DDI_BRASIL + ddd + numero]  # fixo
    return []


def _formas_internacionais(digitos: str) -> list[str]:
    """Formas de um número escrito com o DDI ('+' ou '00')."""
    if digitos.startswith(DDI_BRASIL):
        return _brasil(digitos[2:]) if len(digitos) in (12, 13) else []
    return [digitos] if 8 <= len(digitos) <= 15 else []  # outro país: usa como veio


def _sem_discagem(digitos: str) -> str:
    """Tira o zero de discagem (0 11 ...) e o código de operadora (0 15 11 ...)."""
    if not digitos.startswith("0"):
        return digitos
    digitos = digitos[1:]
    if len(digitos) in (12, 13) and not digitos.startswith(DDI_BRASIL):
        return digitos[2:]
    return digitos


def _formas_nacionais(digitos: str) -> list[str]:
    """Formas de um número escrito sem '+' nem '00', assumindo o Brasil."""
    if len(digitos) in (10, 11):
        return _brasil(digitos)
    if len(digitos) in (12, 13) and digitos.startswith(DDI_BRASIL):
        return _brasil(digitos[2:])
    return []


def _telefone(entrada: str, formas: list[str]) -> Telefone | None:
    return Telefone(entrada, "+" + formas[0], tuple(formas)) if formas else None


def interpretar(entrada: str) -> Telefone | None:
    """
    Interpreta um telefone em qualquer formato comum. Devolve None se não parecer telefone.

    Sem DDI, assume Brasil (+55). Com '+' ou '00' na frente, respeita o DDI dado.
    """
    texto = entrada.strip()
    digitos = _digitos(texto)
    if not digitos:
        return None
    if texto.startswith("+"):
        return _telefone(entrada, _formas_internacionais(digitos))
    if digitos.startswith("00"):
        return _telefone(entrada, _formas_internacionais(digitos[2:]))
    if _NAO_GEOGRAFICO.match(digitos):
        return None  # 0800 e afins não são DDD 80 nem têm conta no WhatsApp
    digitos = _sem_discagem(digitos)
    if len(digitos) not in (8, 9):
        return _telefone(entrada, _formas_nacionais(digitos))
    # Sem DDD: não dá para montar o E.164; a busca usa os 8 dígitos finais.
    if len(digitos) == 9 and digitos[0] != "9":
        return None
    return Telefone(entrada, None, (), sufixo=digitos[-8:])


def separar(texto: str) -> list[str]:
    """Separa um campo com vários telefones ('(11) 90000-0001 / 11 3000-0000')."""
    return [p.strip() for p in _SEPARADORES.split(texto) if p and p.strip()]


def e164_do_jid(jid: str) -> str | None:
    """E.164 canônico de uma conversa 1:1 (com o nono dígito no Brasil). Grupos e @lid: None."""
    usuario, _, servidor = jid.partition("@")
    if servidor != "s.whatsapp.net" or not usuario.isdigit():
        return None
    tel = interpretar("+" + usuario)
    return tel.e164 if tel else "+" + usuario


def formato_nacional(e164: str | None) -> str:
    """+5511900000001 → (11) 90000-0001. Outros países ficam em E.164."""
    if not e164 or not e164.startswith("+" + DDI_BRASIL) or len(e164) not in (13, 14):
        return e164 or ""
    ddd, numero = e164[3:5], e164[5:]
    return f"({ddd}) {numero[:-4]}-{numero[-4:]}"
