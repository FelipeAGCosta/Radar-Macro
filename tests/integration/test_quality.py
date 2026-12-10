from datetime import date
from decimal import Decimal
from pathlib import Path

from radar_macro.load import gravar
from radar_macro.modelos import ler_pontos
from radar_macro.quality import checar, ler_do_banco, main

FIXTURES = Path(__file__).parents[1] / "fixtures"
POUCO_DEPOIS_DA_FIXTURE = date(2026, 12, 5)


def carregar_fixture(conexao, serie: int, arquivo: str) -> None:
    pontos = ler_pontos((FIXTURES / arquivo).read_bytes())
    gravar(conexao, [(serie, ponto.data, ponto.valor) for ponto in pontos])


def carregar_as_quatro_series(conexao) -> None:
    carregar_fixture(conexao, 1, "sgs_1_2026-11.json")
    carregar_fixture(conexao, 11, "sgs_11_2026-11.json")
    carregar_fixture(conexao, 12, "sgs_12_2026-11.json")
    carregar_fixture(conexao, 433, "sgs_433_2026.json")


def test_fixtures_reais_carregadas_passam_em_todos_os_checks(conexao):
    carregar_as_quatro_series(conexao)

    linhas, periodicidades = ler_do_banco(conexao)

    assert len(linhas) == 19 + 19 + 19 + 10
    assert periodicidades == {1: "diária", 11: "diária", 12: "diária", 433: "mensal"}
    assert checar(linhas, periodicidades, POUCO_DEPOIS_DA_FIXTURE) == []


def test_serie_pedida_restringe_a_leitura(conexao):
    carregar_as_quatro_series(conexao)

    linhas, periodicidades = ler_do_banco(conexao, [12])

    assert periodicidades == {12: "diária"}
    assert {serie for serie, _, _ in linhas} == {12}


def test_serie_cadastrada_sem_carga_aparece_como_problema(conexao):
    carregar_fixture(conexao, 12, "sgs_12_2026-11.json")

    linhas, periodicidades = ler_do_banco(conexao)

    assert checar(linhas, periodicidades, POUCO_DEPOIS_DA_FIXTURE) == [
        "série 1: nenhum valor carregado",
        "série 11: nenhum valor carregado",
        "série 433: nenhum valor carregado",
    ]


def test_comando_sai_com_um_e_explica_o_valor_fora_da_faixa(
    conexao, banco_migrado, monkeypatch, caplog
):
    monkeypatch.setenv("PGDATABASE", banco_migrado)
    carregar_fixture(conexao, 12, "sgs_12_2026-11.json")
    gravar(conexao, [(12, date(2026, 11, 3), Decimal("13.65"))])

    codigo = main(["--serie", "12"])

    assert codigo == 1
    assert "série 12: 1 valor(es) fora da faixa de 0.001 a 0.5" in caplog.text
    assert "o primeiro é 13.65 em 2026-11-03" in caplog.text


def test_comando_sai_com_dois_para_serie_sem_cadastro(conexao, banco_migrado, monkeypatch, caplog):
    monkeypatch.setenv("PGDATABASE", banco_migrado)

    codigo = main(["--serie", "999"])

    assert codigo == 2
    assert "série 999 sem cadastro" in caplog.text
