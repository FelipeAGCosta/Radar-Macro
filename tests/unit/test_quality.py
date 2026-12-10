from datetime import date
from decimal import Decimal

import pytest

from radar_macro.quality import (
    checar,
    checar_atualidade,
    checar_duplicatas,
    checar_faixas,
    checar_nulos,
)

HOJE = date(2026, 12, 10)
DIARIA = {12: "diária"}
MENSAL = {433: "mensal"}


def cdi(dia: int, valor: str | None = "0.050788", mes: int = 12) -> tuple:
    return (12, date(2026, mes, dia), None if valor is None else Decimal(valor))


def test_dados_bons_nao_tem_problema():
    linhas = [cdi(7), cdi(8), cdi(9), (433, date(2026, 10, 1), Decimal("0.14"))]

    assert checar(linhas, DIARIA | MENSAL, HOJE) == []


def test_duplicata_e_apontada_com_a_serie_e_a_primeira_data():
    linhas = [cdi(7), cdi(8), cdi(8), cdi(9), cdi(9), cdi(9)]

    assert checar_duplicatas(linhas) == ["série 12: 2 data(s) repetida(s), a primeira é 2026-12-08"]


def test_mesma_data_em_series_diferentes_nao_e_duplicata():
    linhas = [(11, date(2026, 12, 9), Decimal("0.05")), (12, date(2026, 12, 9), Decimal("0.05"))]

    assert checar_duplicatas(linhas) == []


def test_nulo_e_apontado_com_a_serie_e_a_primeira_data():
    linhas = [cdi(7), cdi(9, None), cdi(8, None)]

    assert checar_nulos(linhas) == ["série 12: 2 valor(es) nulo(s), o primeiro em 2026-12-08"]


@pytest.mark.parametrize(
    ("serie", "valor"),
    [
        (12, "13.65"),
        (12, "0"),
        (11, "-0.05"),
        (1, "71153.0000"),
        (1, "0.05"),
        (433, "82.39"),
        (433, "-3"),
    ],
)
def test_valor_fora_da_faixa_e_apontado(serie, valor):
    linhas = [(serie, date(2026, 12, 9), Decimal(valor))]

    [problema] = checar_faixas(linhas)

    assert problema.startswith(f"série {serie}: 1 valor(es) fora da faixa")
    assert f"o primeiro é {valor} em 2026-12-09" in problema


@pytest.mark.parametrize(
    ("serie", "valor"),
    [
        (12, "0.007469"),
        (12, "0.249333"),
        (11, "0.092855"),
        (1, "0.8340"),
        (1, "6.2086"),
        (433, "-0.68"),
        (433, "3.02"),
    ],
)
def test_extremos_reais_desde_1995_estao_dentro_da_faixa(serie, valor):
    assert checar_faixas([(serie, date(2020, 8, 6), Decimal(valor))]) == []


def test_faixa_nao_vale_antes_de_1995():
    linhas = [
        (1, date(1993, 7, 30), Decimal("71153.0000")),
        (433, date(1990, 3, 1), Decimal("82.39")),
        (12, date(1994, 2, 11), Decimal("3.970667")),
    ]

    assert checar_faixas(linhas) == []


def test_serie_sem_faixa_definida_e_problema():
    linhas = [(432, date(2026, 12, 9), Decimal("15.00"))]

    assert checar_faixas(linhas) == ["série 432: sem faixa plausível definida"]


@pytest.mark.parametrize(
    ("ultima", "periodicidades", "problemas"),
    [
        (date(2026, 11, 30), DIARIA, 0),
        (date(2026, 11, 29), DIARIA, 1),
        (date(2026, 9, 26), MENSAL, 0),
        (date(2026, 9, 25), MENSAL, 1),
    ],
)
def test_ultima_data_antiga_demais_e_apontada(ultima, periodicidades, problemas):
    [serie] = periodicidades
    linhas = [(serie, date(2026, 1, 2), Decimal("0.05")), (serie, ultima, Decimal("0.05"))]

    assert len(checar_atualidade(linhas, periodicidades, HOJE)) == problemas


def test_mensagem_de_atraso_diz_a_data_e_o_limite():
    linhas = [cdi(20, mes=11)]

    assert checar_atualidade(linhas, DIARIA, HOJE) == [
        "série 12: último valor é de 2026-11-20, há 20 dias (limite para série diária: 10)"
    ]


def test_serie_cadastrada_sem_nenhum_valor_e_problema():
    linhas = [cdi(9)]

    assert checar_atualidade(linhas, {11: "diária", 12: "diária"}, HOJE) == [
        "série 11: nenhum valor carregado"
    ]


def test_todos_os_problemas_saem_juntos():
    linhas = [cdi(1, mes=11), cdi(1, mes=11), cdi(2, None, mes=11), cdi(3, "13.65", mes=11)]

    problemas = checar(linhas, DIARIA, HOJE)

    assert len(problemas) == 4
    assert "repetida" in problemas[0]
    assert "nulo" in problemas[1]
    assert "fora da faixa" in problemas[2]
    assert "último valor" in problemas[3]
