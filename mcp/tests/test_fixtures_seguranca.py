# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-imobiliarias
"""Valida a máscara e os telefones contra os casos compartilhados com o núcleo TypeScript."""

import json
from pathlib import Path

import pytest

import telefone
from mascara import mascarar_documentos

RAIZ = Path(__file__).resolve().parents[4]
FIXTURES = json.loads((RAIZ / "test-utils" / "fixtures-seguranca.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("caso", FIXTURES["documentos_em_texto"], ids=lambda c: c["entrada"] or "vazio")
def test_documentos_em_texto(caso):
    assert mascarar_documentos(caso["entrada"]) == caso["esperado"]


@pytest.mark.parametrize("caso", FIXTURES["telefones"], ids=lambda c: c["entrada"])
def test_telefones(caso):
    tel = telefone.interpretar(caso["entrada"])
    assert tel is not None
    assert tel.e164 == caso["e164"]
    assert (tel.e164 is None) == caso["semDdd"]
    if caso["semDdd"]:
        assert tel.sufixo == caso["entrada"].replace("-", "")[-8:]


@pytest.mark.parametrize("entrada", FIXTURES["telefones_nao_geograficos"])
def test_telefones_nao_geograficos(entrada):
    assert telefone.interpretar(entrada) is None


@pytest.mark.parametrize("caso", FIXTURES["telefones_separados"], ids=lambda c: c["entrada"])
def test_telefones_separados(caso):
    assert telefone.separar(caso["entrada"]) == caso["partes"]
