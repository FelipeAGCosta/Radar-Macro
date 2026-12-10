import argparse
import logging
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

import psycopg

from radar_macro.banco import conectar

logger = logging.getLogger(__name__)

Linha = tuple[int, date, Decimal | None]

# Medidas no histórico da API em 10/12/2026, com folga. Antes de 1995 a moeda e a inflação
# tinham outra ordem de grandeza (dólar a 71.153, IPCA de 82% no mês), então a faixa não vale.
FAIXAS_VALEM_DESDE = date(1995, 1, 1)
FAIXAS = {
    1: (Decimal("0.5"), Decimal("15")),
    11: (Decimal("0.001"), Decimal("0.5")),
    12: (Decimal("0.001"), Decimal("0.5")),
    433: (Decimal("-2"), Decimal("5")),
}

# Dias corridos entre hoje e o último ponto. O IPCA de um mês sai por volta do dia 10 do mês
# seguinte e é datado no dia 1 do mês de referência.
ATRASO_MAXIMO = {"diária": 10, "mensal": 75}


def checar_duplicatas(linhas: Sequence[Linha]) -> list[str]:
    vezes = Counter((serie, data) for serie, data, _ in linhas)
    repetidas = [chave for chave, quantas in vezes.items() if quantas > 1]
    return [
        f"série {serie}: {len(datas)} data(s) repetida(s), a primeira é {min(datas)}"
        for serie, datas in _por_serie(repetidas).items()
    ]


def checar_nulos(linhas: Sequence[Linha]) -> list[str]:
    nulas = [(serie, data) for serie, data, valor in linhas if valor is None]
    return [
        f"série {serie}: {len(datas)} valor(es) nulo(s), o primeiro em {min(datas)}"
        for serie, datas in _por_serie(nulas).items()
    ]


def checar_faixas(linhas: Sequence[Linha]) -> list[str]:
    problemas = [
        f"série {serie}: sem faixa plausível definida"
        for serie in sorted({serie for serie, _, _ in linhas} - FAIXAS.keys())
    ]

    fora: dict[int, list[tuple[date, Decimal]]] = defaultdict(list)
    for serie, data, valor in linhas:
        if serie not in FAIXAS or valor is None or data < FAIXAS_VALEM_DESDE:
            continue
        minimo, maximo = FAIXAS[serie]
        if not minimo <= valor <= maximo:
            fora[serie].append((data, valor))

    for serie, pontos in sorted(fora.items()):
        minimo, maximo = FAIXAS[serie]
        data, valor = min(pontos)
        problemas.append(
            f"série {serie}: {len(pontos)} valor(es) fora da faixa de {minimo} a {maximo}, "
            f"o primeiro é {valor} em {data}"
        )
    return problemas


def checar_atualidade(
    linhas: Sequence[Linha], periodicidades: Mapping[int, str], hoje: date
) -> list[str]:
    ultima: dict[int, date] = {}
    for serie, data, _ in linhas:
        ultima[serie] = max(data, ultima.get(serie, data))

    problemas = []
    for serie, periodicidade in sorted(periodicidades.items()):
        if serie not in ultima:
            problemas.append(f"série {serie}: nenhum valor carregado")
            continue
        atraso = (hoje - ultima[serie]).days
        limite = ATRASO_MAXIMO[periodicidade]
        if atraso > limite:
            problemas.append(
                f"série {serie}: último valor é de {ultima[serie]}, há {atraso} dias "
                f"(limite para série {periodicidade}: {limite})"
            )
    return problemas


def checar(linhas: Sequence[Linha], periodicidades: Mapping[int, str], hoje: date) -> list[str]:
    """Roda todos os checks e devolve a lista de problemas; lista vazia quer dizer tudo certo."""
    return [
        *checar_duplicatas(linhas),
        *checar_nulos(linhas),
        *checar_faixas(linhas),
        *checar_atualidade(linhas, periodicidades, hoje),
    ]


def ler_do_banco(
    conexao: psycopg.Connection, series: Sequence[int] | None = None
) -> tuple[list[Linha], dict[int, str]]:
    """Lê o cadastro e os valores das séries pedidas; sem pedido, lê todas as cadastradas."""
    periodicidades = dict(conexao.execute("SELECT codigo, periodicidade FROM staging.serie"))
    if series:
        periodicidades = {serie: periodicidades[serie] for serie in series}
    linhas = conexao.execute(
        "SELECT serie_codigo, data, valor FROM staging.valor_serie WHERE serie_codigo = ANY(%s)",
        (list(periodicidades),),
    ).fetchall()
    return linhas, periodicidades


def _por_serie(chaves: Sequence[tuple[int, date]]) -> dict[int, list[date]]:
    datas: dict[int, list[date]] = defaultdict(list)
    for serie, data in sorted(chaves):
        datas[serie].append(data)
    return datas


def main(argumentos: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m radar_macro.quality",
        description="Confere os dados de staging.valor_serie. Sai com 1 se achar problema.",
    )
    parser.add_argument(
        "--serie",
        type=int,
        action="append",
        help="código da série; repita a opção para mais de uma (padrão: todas as cadastradas)",
    )
    opcoes = parser.parse_args(argumentos)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        with conectar() as conexao:
            linhas, periodicidades = ler_do_banco(conexao, opcoes.serie)
    except KeyError as erro:
        logger.error("série %s sem cadastro em staging.serie", erro)
        return 2
    except psycopg.Error as erro:
        logger.error("não foi possível ler o banco: %s", erro)
        return 2

    problemas = checar(linhas, periodicidades, date.today())
    for problema in problemas:
        logger.error(problema)
    if problemas:
        logger.error("%d problema(s) de qualidade", len(problemas))
        return 1

    logger.info("%d série(s), %d ponto(s): nenhum problema", len(periodicidades), len(linhas))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
