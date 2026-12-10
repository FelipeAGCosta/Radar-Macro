import pytest

from radar_macro.migrate import ErroDeMigracao, aplicar_migracoes

from .conftest import MIGRACOES

VERSOES = ["001_schemas", "002_staging", "003_series"]


def versoes_registradas(conexao) -> list[str]:
    return [v for (v,) in conexao.execute("SELECT versao FROM schema_migrations ORDER BY versao")]


def test_banco_vazio_recebe_todas_as_migracoes_em_ordem(banco_vazio):
    novas = aplicar_migracoes(banco_vazio, MIGRACOES)

    assert novas == VERSOES
    assert versoes_registradas(banco_vazio) == VERSOES


def test_migracoes_criam_os_schemas_e_as_tabelas(banco_vazio):
    aplicar_migracoes(banco_vazio, MIGRACOES)

    schemas = {
        nome
        for (nome,) in banco_vazio.execute(
            "SELECT schema_name FROM information_schema.schemata"
            " WHERE schema_name IN ('raw', 'staging', 'marts')"
        )
    }
    chave_primaria = [
        coluna
        for (coluna,) in banco_vazio.execute(
            "SELECT a.attname FROM pg_index i"
            " JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)"
            " WHERE i.indrelid = 'staging.valor_serie'::regclass AND i.indisprimary"
            " ORDER BY array_position(i.indkey, a.attnum)"
        )
    ]
    tipo_do_valor = banco_vazio.execute(
        "SELECT data_type FROM information_schema.columns"
        " WHERE table_schema = 'staging' AND table_name = 'valor_serie' AND column_name = 'valor'"
    ).fetchone()
    series = banco_vazio.execute(
        "SELECT codigo, periodicidade FROM staging.serie ORDER BY codigo"
    ).fetchall()

    assert schemas == {"raw", "staging", "marts"}
    assert chave_primaria == ["serie_codigo", "data"]
    assert tipo_do_valor == ("numeric",)
    assert series == [(1, "diária"), (11, "diária"), (12, "diária"), (433, "mensal")]


def test_segunda_execucao_nao_aplica_nada(banco_vazio):
    aplicar_migracoes(banco_vazio, MIGRACOES)

    assert aplicar_migracoes(banco_vazio, MIGRACOES) == []
    assert versoes_registradas(banco_vazio) == VERSOES


def test_migracao_nova_entra_sem_repetir_as_antigas(banco_vazio, tmp_path):
    (tmp_path / "001_primeira.sql").write_text("CREATE TABLE a (id int);", encoding="utf-8")
    aplicar_migracoes(banco_vazio, tmp_path)
    (tmp_path / "002_segunda.sql").write_text("CREATE TABLE b (id int);", encoding="utf-8")

    assert aplicar_migracoes(banco_vazio, tmp_path) == ["002_segunda"]


def test_migracao_com_erro_e_desfeita_por_inteiro(banco_vazio, tmp_path):
    (tmp_path / "001_boa.sql").write_text("CREATE TABLE boa (id int);", encoding="utf-8")
    (tmp_path / "002_quebrada.sql").write_text(
        "CREATE TABLE pela_metade (id int); SELECT * FROM tabela_que_nao_existe;",
        encoding="utf-8",
    )

    with pytest.raises(ErroDeMigracao, match="002_quebrada.sql"):
        aplicar_migracoes(banco_vazio, tmp_path)

    assert versoes_registradas(banco_vazio) == ["001_boa"]
    assert banco_vazio.execute("SELECT to_regclass('boa')").fetchone() != (None,)
    assert banco_vazio.execute("SELECT to_regclass('pela_metade')").fetchone() == (None,)
