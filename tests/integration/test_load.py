from datetime import date
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest

from radar_macro.load import ErroDeCarga, gravar, ler_linhas, listar_arquivos, main

FIXTURES = Path(__file__).parents[1] / "fixtures"
CDI_DE_NOVEMBRO = (FIXTURES / "sgs_12_2026-11.json").read_bytes()
TABELA_INTEIRA = "SELECT * FROM staging.valor_serie ORDER BY serie_codigo, data"


def gravar_bruto(entrada: Path, serie: int, extraido_em: str, corpo: bytes) -> None:
    pasta = entrada / "sgs" / f"serie={serie}" / f"extraido_em={extraido_em}"
    pasta.mkdir(parents=True)
    (pasta / "2026-11-01_2026-11-30.json").write_bytes(corpo)


def linhas_da_fixture(entrada: Path) -> list:
    gravar_bruto(entrada, 12, "2026-12-10", CDI_DE_NOVEMBRO)
    return ler_linhas(listar_arquivos(entrada))


def contar(conexao) -> int:
    return conexao.execute("SELECT count(*) FROM staging.valor_serie").fetchone()[0]


def test_primeira_carga_insere_todos_os_pontos(conexao, tmp_path):
    gravadas = gravar(conexao, linhas_da_fixture(tmp_path))

    primeira = conexao.execute(TABELA_INTEIRA).fetchone()
    assert gravadas == 19
    assert contar(conexao) == 19
    assert primeira[:3] == (12, date(2026, 11, 3), Decimal("0.050788"))


def test_carregar_a_mesma_fixture_duas_vezes_nao_muda_o_banco(conexao, tmp_path):
    linhas = linhas_da_fixture(tmp_path)
    gravar(conexao, linhas)
    depois_da_primeira = conexao.execute(TABELA_INTEIRA).fetchall()

    gravadas = gravar(conexao, linhas)

    assert gravadas == 0
    assert contar(conexao) == 19
    assert conexao.execute(TABELA_INTEIRA).fetchall() == depois_da_primeira


def test_valor_revisado_e_atualizado_e_os_outros_ficam_como_estavam(conexao, tmp_path):
    gravar(conexao, linhas_da_fixture(tmp_path))
    antes = {linha[1]: linha for linha in conexao.execute(TABELA_INTEIRA)}
    revisado = CDI_DE_NOVEMBRO.replace(
        b'{"data":"30/11/2026","valor":"0.050788"}', b'{"data":"30/11/2026","valor":"0.051000"}'
    )
    assert revisado != CDI_DE_NOVEMBRO
    gravar_bruto(tmp_path, 12, "2026-12-11", revisado)

    gravadas = gravar(conexao, ler_linhas(listar_arquivos(tmp_path)))

    depois = {linha[1]: linha for linha in conexao.execute(TABELA_INTEIRA)}
    dia_revisado = date(2026, 11, 30)
    assert gravadas == 1
    assert contar(conexao) == 19
    assert depois[dia_revisado][2] == Decimal("0.051000")
    assert depois[dia_revisado][3] > antes[dia_revisado][3]
    assert {dia: linha for dia, linha in depois.items() if dia != dia_revisado} == {
        dia: linha for dia, linha in antes.items() if dia != dia_revisado
    }


def test_valor_igual_com_outra_escrita_nao_conta_como_revisao(conexao):
    gravar(conexao, [(1, date(2026, 11, 10), Decimal("5.5840"))])

    assert gravar(conexao, [(1, date(2026, 11, 10), Decimal("5.584"))]) == 0


def test_serie_sem_cadastro_interrompe_sem_gravar_nada(conexao, tmp_path):
    linhas = [*linhas_da_fixture(tmp_path), (999, date(2026, 11, 3), Decimal("1"))]

    with pytest.raises(ErroDeCarga, match="999"):
        gravar(conexao, linhas)

    assert contar(conexao) == 0


def test_erro_no_meio_do_lote_desfaz_o_lote_inteiro(conexao, tmp_path):
    linhas = [*linhas_da_fixture(tmp_path), (12, None, Decimal("1"))]

    with pytest.raises(psycopg.errors.NotNullViolation):
        gravar(conexao, linhas)

    assert contar(conexao) == 0


def test_comando_completo_duas_vezes_deixa_o_banco_igual(
    conexao, banco_migrado, tmp_path, monkeypatch
):
    monkeypatch.setenv("PGDATABASE", banco_migrado)
    gravar_bruto(tmp_path, 12, "2026-12-10", CDI_DE_NOVEMBRO)

    assert main(["--entrada", str(tmp_path)]) == 0
    depois_da_primeira = conexao.execute(TABELA_INTEIRA).fetchall()
    assert main(["--entrada", str(tmp_path)]) == 0

    assert len(depois_da_primeira) == 19
    assert conexao.execute(TABELA_INTEIRA).fetchall() == depois_da_primeira
