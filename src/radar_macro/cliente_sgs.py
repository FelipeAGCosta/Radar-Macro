import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

import httpx
from pydantic import ValidationError

from radar_macro.modelos import PontoSerie, ler_pontos

logger = logging.getLogger(__name__)

URL_DA_SERIE = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
FORMATO_DA_DATA = "%d/%m/%Y"
SEM_VALORES_NO_PERIODO = "Value(s) not found"
FALHAS_DE_REDE = (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)


class ErroSGS(Exception):
    pass


@dataclass(frozen=True)
class RespostaSGS:
    corpo: bytes
    pontos: list[PontoSerie]


class ClienteSGS:
    def __init__(
        self,
        *,
        timeout: float = 30.0,
        tentativas: int = 4,
        espera_inicial: float = 1.0,
        espera_maxima: float = 60.0,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        self._http = httpx.Client(timeout=timeout)
        self._tentativas = tentativas
        self._espera_inicial = espera_inicial
        self._espera_maxima = espera_maxima
        self._dormir = dormir

    def __enter__(self) -> "ClienteSGS":
        return self

    def __exit__(self, *_: object) -> None:
        self._http.close()

    def buscar(self, codigo: int, inicio: date, fim: date) -> RespostaSGS:
        """Busca uma janela da série. Período sem nenhum valor devolve lista vazia."""
        url = URL_DA_SERIE.format(codigo=codigo)
        parametros = {
            "formato": "json",
            "dataInicial": inicio.strftime(FORMATO_DA_DATA),
            "dataFinal": fim.strftime(FORMATO_DA_DATA),
        }

        for tentativa in range(1, self._tentativas + 1):
            espera = self._espera_inicial * 2 ** (tentativa - 1)
            try:
                resposta = self._http.get(url, params=parametros)
            except FALHAS_DE_REDE as erro:
                falha = type(erro).__name__
            else:
                if not _vale_repetir(resposta.status_code):
                    return _interpretar(codigo, resposta)
                falha = f"HTTP {resposta.status_code}"
                espera = max(espera, _retry_after(resposta))

            if tentativa < self._tentativas:
                espera = min(espera, self._espera_maxima)
                logger.warning(
                    "série %s: %s na tentativa %d de %d; nova tentativa em %.1fs",
                    codigo,
                    falha,
                    tentativa,
                    self._tentativas,
                    espera,
                )
                self._dormir(espera)

        raise ErroSGS(f"série {codigo}: {falha} depois de {self._tentativas} tentativas")


def _vale_repetir(status: int) -> bool:
    return status == 429 or status >= 500


def _retry_after(resposta: httpx.Response) -> float:
    segundos = resposta.headers.get("Retry-After", "")
    return float(segundos) if segundos.isdigit() else 0.0


def _interpretar(codigo: int, resposta: httpx.Response) -> RespostaSGS:
    if resposta.status_code == 200:
        try:
            return RespostaSGS(corpo=resposta.content, pontos=ler_pontos(resposta.content))
        except ValidationError as erro:
            raise ErroSGS(f"série {codigo}: resposta 200 fora do formato esperado") from erro

    if _periodo_sem_valores(resposta):
        return RespostaSGS(corpo=b"[]", pontos=[])

    raise ErroSGS(f"série {codigo}: HTTP {resposta.status_code}: {resposta.text[:200]}")


def _periodo_sem_valores(resposta: httpx.Response) -> bool:
    # A API usa 404 tanto para "série não existe" quanto para "nenhum valor no período".
    # Só o segundo caso traz esta mensagem em JSON.
    if resposta.status_code != 404:
        return False
    try:
        detalhe = resposta.json()["erro"]["detail"]
    except (ValueError, KeyError, TypeError):
        return False
    return isinstance(detalhe, str) and SEM_VALORES_NO_PERIODO in detalhe
