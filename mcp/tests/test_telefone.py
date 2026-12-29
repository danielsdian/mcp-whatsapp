# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
import pytest
import telefone


@pytest.mark.parametrize(
    "entrada",
    [
        "(11) 90000-0001",
        "11900000001",
        "11 9 0000-0001",
        "+55 11 90000-0001",
        "+5511900000001",
        "005511900000001",
        "5511900000001",
        "011 90000-0001",
        "0 15 11 90000-0001",  # código de operadora
    ],
)
def test_celular_em_varios_formatos(entrada):
    tel = telefone.interpretar(entrada)
    assert tel is not None
    assert tel.e164 == "+5511900000001"
    assert set(tel.variantes) == {"5511900000001", "551100000001"}


def test_celular_antigo_ganha_nono_digito():
    tel = telefone.interpretar("(21) 9000-0003")
    assert tel.e164 == "+5521990000003"
    assert tel.variantes == ("5521990000003", "552190000003")


def test_fixo_nao_ganha_nono_digito():
    tel = telefone.interpretar("(11) 3000-0004")
    assert tel.e164 == "+551130000004" and tel.variantes == ("551130000004",)


def test_sem_ddd_usa_sufixo():
    tel = telefone.interpretar("90000-0001")
    assert tel.e164 is None and tel.sufixo == "00000001"


@pytest.mark.parametrize("entrada", ["+1 202 555 0100", "00 1 202 555 0100"])
def test_outro_pais_respeita_ddi(entrada):
    tel = telefone.interpretar(entrada)
    assert tel.e164 == "+12025550100" and tel.variantes == ("12025550100",)


@pytest.mark.parametrize(
    "entrada",
    ["", "abc", "123", "(10) 90000-0001", "+55 11 123", "12345678901234567", "800000001", "0800 000 0000"],
)
def test_invalidos(entrada):
    assert telefone.interpretar(entrada) is None


def test_separar_campo_com_varios():
    assert telefone.separar("(11) 90000-0001 / 11 3000-0004; 21 9000-0003 ou 0000") == [
        "(11) 90000-0001",
        "11 3000-0004",
        "21 9000-0003",
        "0000",
    ]


def test_jid_e_formato_nacional():
    assert telefone.e164_do_jid("552190000003@s.whatsapp.net") == "+5521990000003"
    assert telefone.e164_do_jid("120363000000000000@g.us") is None
    assert telefone.e164_do_jid("123@lid") is None
    assert telefone.formato_nacional("+5511900000001") == "(11) 90000-0001"
    assert telefone.formato_nacional("+551130000004") == "(11) 3000-0004"
    assert telefone.formato_nacional("+12025550100") == "+12025550100"
