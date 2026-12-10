from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from radar_macro.modelos import PontoSerie, ler_pontos

FIXTURES = Path(__file__).parents[1] / "fixtures"


def ler_fixture(arquivo: str) -> list[PontoSerie]:
    return ler_pontos((FIXTURES / arquivo).read_bytes())


@pytest.mark.parametrize(
    ("arquivo", "pontos", "primeiro", "ultimo"),
    [
        (
            "sgs_11_2026-11.json",
            19,
            PontoSerie(data=date(2026, 11, 3), valor=Decimal("0.050788")),
            PontoSerie(data=date(2026, 11, 30), valor=Decimal("0.050788")),
        ),
        (
            "sgs_12_2026-11.json",
            19,
            PontoSerie(data=date(2026, 11, 3), valor=Decimal("0.050788")),
            PontoSerie(data=date(2026, 11, 30), valor=Decimal("0.050788")),
        ),
        (
            "sgs_1_2026-11.json",
            19,
            PontoSerie(data=date(2026, 11, 3), valor=Decimal("5.4935")),
            PontoSerie(data=date(2026, 11, 30), valor=Decimal("5.5501")),
        ),
        (
            "sgs_433_2026.json",
            10,
            PontoSerie(data=date(2026, 1, 1), valor=Decimal("0.33")),
            PontoSerie(data=date(2026, 10, 1), valor=Decimal("0.14")),
        ),
    ],
)
def test_fixture_real_vira_lista_de_pontos(arquivo, pontos, primeiro, ultimo):
    lidos = ler_fixture(arquivo)

    assert len(lidos) == pontos
    assert lidos[0] == primeiro
    assert lidos[-1] == ultimo


def test_tipos_sao_date_e_decimal():
    ponto = ler_fixture("sgs_12_2026-11.json")[0]

    assert type(ponto.data) is date
    assert type(ponto.valor) is Decimal


def test_dia_vem_antes_do_mes():
    ponto = PontoSerie.model_validate({"data": "03/11/2026", "valor": "1.0"})

    assert ponto.data == date(2026, 11, 3)


def test_valor_negativo():
    ipca_de_agosto = ler_fixture("sgs_433_2026.json")[7]

    assert ipca_de_agosto == PontoSerie(data=date(2026, 8, 1), valor=Decimal("-0.32"))


def test_valor_guarda_as_casas_decimais_do_texto():
    dolar = ler_fixture("sgs_1_2026-11.json")[5]

    assert str(dolar.valor) == "5.5840"


def test_soma_de_decimal_e_exata():
    taxas = [ponto.valor for ponto in ler_fixture("sgs_12_2026-11.json")]

    assert sum(taxas) == Decimal("0.964972")
    assert sum(float(taxa) for taxa in taxas) != 0.964972


@pytest.mark.parametrize(
    "data",
    ["2026-11-03", "31/02/2026", "11/2026", "", None],
)
def test_data_fora_do_formato_e_rejeitada(data):
    with pytest.raises(ValidationError):
        PontoSerie.model_validate({"data": data, "valor": "1.0"})


@pytest.mark.parametrize(
    "valor",
    ["", "abc", "1,5", "NaN", None, 0.050788],
)
def test_valor_invalido_e_rejeitado(valor):
    with pytest.raises(ValidationError):
        PontoSerie.model_validate({"data": "03/11/2026", "valor": valor})


def test_campo_faltando_e_rejeitado():
    with pytest.raises(ValidationError):
        PontoSerie.model_validate({"data": "03/11/2026"})


def test_corpo_de_erro_nao_e_lista_de_pontos():
    corpo = (FIXTURES / "sgs_erro_404_sem_valores.json").read_bytes()

    with pytest.raises(ValidationError):
        ler_pontos(corpo)


def test_lista_vazia_e_valida():
    assert ler_pontos("[]") == []
