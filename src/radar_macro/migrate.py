import argparse
import logging
import re
from collections.abc import Sequence
from pathlib import Path

import psycopg

from radar_macro.banco import conectar

logger = logging.getLogger(__name__)

NOME_VALIDO = re.compile(r"(\d{3})_[a-z0-9_]+\.sql")

CRIAR_REGISTRO = """
    CREATE TABLE IF NOT EXISTS public.schema_migrations (
        versao      text PRIMARY KEY,
        aplicada_em timestamptz NOT NULL DEFAULT now()
    )
"""


class ErroDeMigracao(Exception):
    pass


def listar_migracoes(pasta: Path) -> list[Path]:
    """Devolve os arquivos .sql da pasta em ordem de número, recusando nome fora do padrão."""
    arquivos = sorted(pasta.glob("*.sql"))
    numeros: dict[str, str] = {}
    for arquivo in arquivos:
        nome = NOME_VALIDO.fullmatch(arquivo.name)
        if nome is None:
            raise ErroDeMigracao(f"{arquivo.name}: o nome deve seguir o padrão 001_descricao.sql")
        numero = nome.group(1)
        if numero in numeros:
            raise ErroDeMigracao(f"{arquivo.name} e {numeros[numero]} usam o mesmo número")
        numeros[numero] = arquivo.name
    return arquivos


def aplicar_migracoes(conexao: psycopg.Connection, pasta: Path) -> list[str]:
    """Aplica as migrações que ainda não estão em schema_migrations e devolve as versões novas."""
    conexao.execute(CRIAR_REGISTRO)
    aplicadas = {versao for (versao,) in conexao.execute("SELECT versao FROM schema_migrations")}

    novas = []
    for arquivo in listar_migracoes(pasta):
        versao = arquivo.stem
        if versao in aplicadas:
            continue
        # O SQL e o registro entram juntos: se o arquivo falhar no meio, nada dele fica aplicado.
        try:
            with conexao.transaction():
                conexao.execute(arquivo.read_text(encoding="utf-8"))
                conexao.execute("INSERT INTO schema_migrations (versao) VALUES (%s)", (versao,))
        except psycopg.Error as erro:
            raise ErroDeMigracao(f"{arquivo.name}: {erro}") from erro
        logger.info("migração aplicada: %s", versao)
        novas.append(versao)
    return novas


def main(argumentos: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m radar_macro.migrate",
        description="Aplica, em ordem, as migrações SQL que ainda não foram aplicadas.",
    )
    parser.add_argument("--pasta", type=Path, default=Path("sql/migrations"))
    opcoes = parser.parse_args(argumentos)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        with conectar() as conexao:
            novas = aplicar_migracoes(conexao, opcoes.pasta)
    except (ErroDeMigracao, psycopg.Error) as erro:
        logger.error("migração interrompida: %s", erro)
        return 1

    if not novas:
        logger.info("nenhuma migração pendente")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
