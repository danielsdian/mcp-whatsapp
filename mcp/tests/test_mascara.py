# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 danielsdian e colaboradores do mcp-whatsapp
from mascara import cnpj_valido, cpf_valido, mascarar_documentos


def test_cpf_formatado_e_cru_valido():
    assert mascarar_documentos("CPF 529.982.247-25") == "CPF ***.982.247-**"
    assert mascarar_documentos("cpf 52998224725.") == "cpf ***.982.247-**."


def test_cnpj_formatado_e_cru_valido():
    assert mascarar_documentos("11.444.777/0001-61") == "**.***.777/0001-**"
    assert mascarar_documentos("x 11444777000161 y") == "x **.***.777/0001-** y"


def test_telefone_e_numero_invalido_nao_sao_mascarados():
    assert mascarar_documentos("ligue 11900000001") == "ligue 11900000001"
    assert mascarar_documentos("5511900000001") == "5511900000001"
    assert mascarar_documentos("11111111111") == "11111111111"


def test_validadores():
    assert cpf_valido("529.982.247-25") and not cpf_valido("529.982.247-24")
    assert cnpj_valido("11.444.777/0001-61") and not cnpj_valido("11.444.777/0001-62")


def test_texto_vazio():
    assert mascarar_documentos("") == ""


def test_cnpj_alfanumerico():
    # Exemplo oficial do CNPJ alfanumérico (Receita Federal).
    assert cnpj_valido("12.ABC.345/01DE-35") and cnpj_valido("12ABC34501DE35")
    assert not cnpj_valido("12ABC34501DE36")
    assert mascarar_documentos("CNPJ 12.ABC.345/01DE-35 do locador") == "CNPJ **.***.345/01DE-** do locador"
    assert mascarar_documentos("doc 12ABC34501DE35.") == "doc **.***.345/01DE-**."
    assert mascarar_documentos("pedido 12ABC34501DE36") == "pedido 12ABC34501DE36"
    assert mascarar_documentos("11.444.777/0001-61") == "**.***.777/0001-**"


def test_codigo_de_energia_nao_e_cpf():
    # Fictícios. O final do primeiro não é um CPF válido; o do segundo é o CPF de teste.
    assert mascarar_documentos("4.001.234.567-89") == "4.001.234.567-89"
    assert mascarar_documentos("1.529.982.247-25") == "1.529.982.247-25"
    assert mascarar_documentos("UC 4.001.234.567-89 da CPFL") == "UC 4.001.234.567-89 da CPFL"
    assert mascarar_documentos("CPF no.529.982.247-25") == "CPF no.***.982.247-**"
    assert mascarar_documentos("lista 1.529.982.247-25") == "lista 1.***.982.247-**"
