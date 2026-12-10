from datetime import date, timedelta
from itertools import pairwise

import pytest

from radar_macro.janelas import Janela, gerar_janelas


def test_periodo_curto_vira_uma_janela_igual_ao_periodo():
    janelas = gerar_janelas(date(2026, 11, 1), date(2026, 11, 30))

    assert janelas == [Janela(date(2026, 11, 1), date(2026, 11, 30))]


def test_um_unico_dia_vira_uma_janela():
    janelas = gerar_janelas(date(2026, 12, 1), date(2026, 12, 1))

    assert janelas == [Janela(date(2026, 12, 1), date(2026, 12, 1))]


def test_exatamente_10_anos_cabe_em_uma_janela():
    janelas = gerar_janelas(date(2010, 1, 1), date(2019, 12, 31))

    assert janelas == [Janela(date(2010, 1, 1), date(2019, 12, 31))]


def test_10_anos_e_um_dia_abre_a_segunda_janela():
    janelas = gerar_janelas(date(2010, 1, 1), date(2020, 1, 1))

    assert janelas == [
        Janela(date(2010, 1, 1), date(2019, 12, 31)),
        Janela(date(2020, 1, 1), date(2020, 1, 1)),
    ]


def test_25_anos_viram_tres_janelas():
    janelas = gerar_janelas(date(2000, 1, 1), date(2026, 12, 1))

    assert janelas == [
        Janela(date(2000, 1, 1), date(2009, 12, 31)),
        Janela(date(2010, 1, 1), date(2019, 12, 31)),
        Janela(date(2020, 1, 1), date(2026, 12, 1)),
    ]


def test_inicio_no_meio_do_ano_mantem_o_dia_nas_janelas_seguintes():
    janelas = gerar_janelas(date(1995, 7, 15), date(2020, 3, 10))

    assert janelas == [
        Janela(date(1995, 7, 15), date(2005, 7, 14)),
        Janela(date(2005, 7, 15), date(2015, 7, 14)),
        Janela(date(2015, 7, 15), date(2020, 3, 10)),
    ]


def test_inicio_em_29_de_fevereiro():
    janelas = gerar_janelas(date(2016, 2, 29), date(2026, 3, 1))

    assert janelas == [
        Janela(date(2016, 2, 29), date(2026, 2, 27)),
        Janela(date(2026, 2, 28), date(2026, 3, 1)),
    ]


@pytest.mark.parametrize(
    ("inicio", "fim"),
    [
        (date(1986, 6, 4), date(2026, 12, 10)),
        (date(2000, 2, 29), date(2026, 12, 1)),
        (date(1999, 12, 31), date(2020, 1, 1)),
    ],
)
def test_janelas_cobrem_o_periodo_sem_buraco_nem_repeticao(inicio, fim):
    janelas = gerar_janelas(inicio, fim)

    assert janelas[0].inicio == inicio
    assert janelas[-1].fim == fim
    for anterior, seguinte in pairwise(janelas):
        assert seguinte.inicio == anterior.fim + timedelta(days=1)


@pytest.mark.parametrize(
    ("inicio", "fim"),
    [
        (date(1986, 6, 4), date(2026, 12, 10)),
        (date(2000, 2, 29), date(2026, 12, 1)),
        (date(2016, 2, 29), date(2026, 3, 1)),
    ],
)
def test_nenhuma_janela_passa_do_limite_aceito_pela_api(inicio, fim):
    # Medido na API: 29/02/2016 a 28/02/2026 passa, 28/02/2014 a 29/02/2024 não.
    for janela in gerar_janelas(inicio, fim):
        dez_anos_depois = (janela.inicio.year + 10, janela.inicio.month, janela.inicio.day)
        assert (janela.fim.year, janela.fim.month, janela.fim.day) < dez_anos_depois


def test_inicio_depois_do_fim_e_erro():
    with pytest.raises(ValueError, match="depois do fim"):
        gerar_janelas(date(2026, 12, 2), date(2026, 12, 1))
