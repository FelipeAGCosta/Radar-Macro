import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest
from dotenv import find_dotenv, load_dotenv
from psycopg import sql

from radar_macro.migrate import aplicar_migracoes

MIGRACOES = Path(__file__).parents[2] / "sql" / "migrations"


@contextmanager
def banco_temporario() -> Iterator[str]:
    """Cria um banco vazio com nome sorteado e o apaga na saída.

    Os testes nunca usam o banco de PGDATABASE: só passam por ele para criar o temporário.
    """
    nome = f"radar_teste_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(autocommit=True) as administracao:
        administracao.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nome)))
        try:
            yield nome
        finally:
            administracao.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(nome))
            )


@pytest.fixture(scope="session", autouse=True)
def postgres_disponivel() -> None:
    load_dotenv(find_dotenv(usecwd=True))
    try:
        psycopg.connect(connect_timeout=5).close()
    except psycopg.OperationalError as erro:
        # No CI a falta do banco tem de reprovar: pular deixaria o check verde sem testar nada.
        if os.environ.get("CI"):
            raise
        pytest.skip(f"PostgreSQL indisponível: {erro}")


@pytest.fixture
def banco_vazio() -> Iterator[psycopg.Connection]:
    with banco_temporario() as nome, psycopg.connect(dbname=nome, autocommit=True) as conexao:
        yield conexao


@pytest.fixture(scope="session")
def banco_migrado() -> Iterator[str]:
    with banco_temporario() as nome:
        with psycopg.connect(dbname=nome, autocommit=True) as conexao:
            aplicar_migracoes(conexao, MIGRACOES)
        yield nome


@pytest.fixture
def conexao(banco_migrado: str) -> Iterator[psycopg.Connection]:
    with psycopg.connect(dbname=banco_migrado, autocommit=True) as conexao:
        conexao.execute("TRUNCATE staging.valor_serie")
        yield conexao
