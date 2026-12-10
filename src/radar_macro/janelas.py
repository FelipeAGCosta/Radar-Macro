from datetime import date, timedelta
from typing import NamedTuple

ANOS_POR_JANELA = 10


class Janela(NamedTuple):
    inicio: date
    fim: date


def gerar_janelas(inicio: date, fim: date) -> list[Janela]:
    """Divide o período em janelas seguidas de até 10 anos, com as duas pontas incluídas."""
    if inicio > fim:
        raise ValueError(f"início ({inicio}) depois do fim ({fim})")

    janelas = []
    atual = inicio
    while atual <= fim:
        proxima = _somar_anos(atual, ANOS_POR_JANELA)
        fim_da_janela = min(proxima - timedelta(days=1), fim)
        janelas.append(Janela(atual, fim_da_janela))
        atual = fim_da_janela + timedelta(days=1)
    return janelas


def _somar_anos(dia: date, anos: int) -> date:
    try:
        return dia.replace(year=dia.year + anos)
    except ValueError:
        # 29/02 somado a um número de anos que não cai em ano bissexto
        return dia.replace(year=dia.year + anos, day=28)
