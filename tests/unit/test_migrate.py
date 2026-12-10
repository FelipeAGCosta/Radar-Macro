from pathlib import Path

import pytest

from radar_macro.migrate import ErroDeMigracao, listar_migracoes

MIGRACOES_DO_PROJETO = Path(__file__).parents[2] / "sql" / "migrations"


def criar(pasta: Path, *nomes: str) -> None:
    for nome in nomes:
        (pasta / nome).write_text("SELECT 1;", encoding="utf-8")


def test_migracoes_saem_em_ordem_de_numero(tmp_path):
    criar(tmp_path, "010_marts.sql", "002_staging.sql", "001_schemas.sql")

    nomes = [arquivo.name for arquivo in listar_migracoes(tmp_path)]

    assert nomes == ["001_schemas.sql", "002_staging.sql", "010_marts.sql"]


def test_arquivo_que_nao_e_sql_e_ignorado(tmp_path):
    criar(tmp_path, "001_schemas.sql", "README.md", ".gitkeep")

    assert [arquivo.name for arquivo in listar_migracoes(tmp_path)] == ["001_schemas.sql"]


def test_pasta_vazia_nao_tem_migracoes(tmp_path):
    assert listar_migracoes(tmp_path) == []


@pytest.mark.parametrize(
    "nome",
    ["1_schemas.sql", "schemas.sql", "001-schemas.sql", "001_Schemas.sql", "0001_schemas.sql"],
)
def test_nome_fora_do_padrao_e_recusado(tmp_path, nome):
    criar(tmp_path, nome)

    with pytest.raises(ErroDeMigracao, match="padrão"):
        listar_migracoes(tmp_path)


def test_numero_repetido_e_recusado(tmp_path):
    criar(tmp_path, "002_staging.sql", "002_series.sql")

    with pytest.raises(ErroDeMigracao, match="mesmo número"):
        listar_migracoes(tmp_path)


def test_migracoes_do_projeto_seguem_o_padrao():
    nomes = [arquivo.name for arquivo in listar_migracoes(MIGRACOES_DO_PROJETO)]

    assert nomes[:3] == ["001_schemas.sql", "002_staging.sql", "003_series.sql"]
