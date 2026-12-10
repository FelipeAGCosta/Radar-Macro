import argparse
import logging
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import psycopg
from pydantic import ValidationError

from radar_macro.banco import conectar
from radar_macro.modelos import ler_pontos

logger = logging.getLogger(__name__)

Linha = tuple[int, date, Decimal]

# O WHERE deixa intacta a linha cujo valor não mudou: repetir a carga não altera nada.
UPSERT = """
    INSERT INTO staging.valor_serie (serie_codigo, data, valor)
    VALUES (%s, %s, %s)
    ON CONFLICT (serie_codigo, data) DO UPDATE
        SET valor = EXCLUDED.valor, carregado_em = now()
        WHERE staging.valor_serie.valor IS DISTINCT FROM EXCLUDED.valor
"""


class ErroDeCarga(Exception):
    pass


class ArquivoBruto(NamedTuple):
    serie: int
    extraido_em: date
    caminho: Path


def listar_arquivos(entrada: Path) -> list[ArquivoBruto]:
    """Acha os JSONs gravados pelo extrator, da extração mais antiga para a mais nova."""
    arquivos = []
    for caminho in entrada.glob("sgs/serie=*/extraido_em=*/*.json"):
        pasta_da_extracao = caminho.parent
        try:
            serie = int(pasta_da_extracao.parent.name.removeprefix("serie="))
            extraido_em = date.fromisoformat(pasta_da_extracao.name.removeprefix("extraido_em="))
        except ValueError as erro:
            raise ErroDeCarga(f"{caminho}: pasta fora do padrão serie=N/extraido_em=data") from erro
        arquivos.append(ArquivoBruto(serie, extraido_em, caminho))
    return sorted(arquivos)


def ler_linhas(arquivos: Sequence[ArquivoBruto]) -> list[Linha]:
    """Valida os arquivos e devolve uma linha por (série, data).

    Quando a mesma data aparece em mais de um arquivo, vale o que foi lido por último.
    Com os arquivos em ordem de extração, é o valor mais recente publicado pelo BCB.
    """
    valores: dict[tuple[int, date], Decimal] = {}
    for arquivo in arquivos:
        try:
            pontos = ler_pontos(arquivo.caminho.read_bytes())
        except ValidationError as erro:
            raise ErroDeCarga(
                f"{arquivo.caminho}: {erro.error_count()} erro(s) de formato"
            ) from erro
        for ponto in pontos:
            valores[(arquivo.serie, ponto.data)] = ponto.valor
    return [(serie, data, valor) for (serie, data), valor in valores.items()]


def gravar(conexao: psycopg.Connection, linhas: Sequence[Linha]) -> int:
    """Grava todas as linhas em uma transação e devolve quantas foram inseridas ou alteradas."""
    cadastradas = {codigo for (codigo,) in conexao.execute("SELECT codigo FROM staging.serie")}
    desconhecidas = sorted({serie for serie, _, _ in linhas} - cadastradas)
    if desconhecidas:
        raise ErroDeCarga(f"série(s) sem cadastro em staging.serie: {desconhecidas}")

    with conexao.transaction(), conexao.cursor() as cursor:
        cursor.executemany(UPSERT, linhas)
        return cursor.rowcount


def main(argumentos: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m radar_macro.load",
        description="Carrega no PostgreSQL os JSONs brutos gravados pelo extrator.",
    )
    parser.add_argument("--entrada", type=Path, required=True, help="pasta usada em --saida")
    opcoes = parser.parse_args(argumentos)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        arquivos = listar_arquivos(opcoes.entrada)
        if not arquivos:
            raise ErroDeCarga(f"nenhum arquivo em {opcoes.entrada / 'sgs'}")
        linhas = ler_linhas(arquivos)
        with conectar() as conexao:
            gravadas = gravar(conexao, linhas)
    except (ErroDeCarga, psycopg.Error) as erro:
        logger.error("carga interrompida: %s", erro)
        return 1

    logger.info(
        "%d arquivo(s), %d ponto(s) lido(s), %d inserido(s) ou alterado(s)",
        len(arquivos),
        len(linhas),
        gravadas,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
