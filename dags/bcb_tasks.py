import logging
from datetime import date
from pathlib import Path

import pendulum
import psycopg
from airflow.sdk import Connection, Variable, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException

from radar_macro.banco import conectar
from radar_macro.extract import salvar_bruto
from radar_macro.janelas import Janela
from radar_macro.load import ArquivoBruto, ErroDeCarga, gravar, ler_linhas
from radar_macro.quality import checar, ler_do_banco

logger = logging.getLogger(__name__)

FUSO = pendulum.timezone("America/Sao_Paulo")
SERIES = [1, 11, 12, 433]


def data_de_referencia() -> date:
    """Dia a que a execução se refere, no horário de Brasília.

    Vem da execução, e não do relógio: reprocessar uma execução antiga refaz o mesmo
    período e reescreve os mesmos arquivos. Execução agendada tem logical_date; uma
    disparada à mão pode não ter, e aí vale o run_after, o instante em que foi liberada.
    """
    execucao = get_current_context()["dag_run"]
    momento = execucao.logical_date or execucao.run_after
    return momento.astimezone(FUSO).date()


def conectar_ao_banco() -> psycopg.Connection:
    conexao = Connection.get("radar_postgres")
    return conectar(
        host=conexao.host,
        port=conexao.port,
        user=conexao.login,
        password=conexao.password,
        dbname=conexao.schema,
    )


@task
def save_raw(extracoes: list[dict]) -> list[dict]:
    saida = Path(Variable.get("radar_raw_dir"))
    extraido_em = data_de_referencia()

    arquivos = []
    for extracao in extracoes:
        janela = Janela(date.fromisoformat(extracao["inicio"]), date.fromisoformat(extracao["fim"]))
        caminho = salvar_bruto(
            saida, extracao["serie"], extraido_em, janela, extracao["corpo"].encode()
        )
        logger.info("série %s: %s", extracao["serie"], caminho)
        arquivos.append(
            {
                "serie": extracao["serie"],
                "extraido_em": extraido_em.isoformat(),
                "caminho": str(caminho),
            }
        )
    return arquivos


@task
def load_staging(arquivos: list[dict]) -> int:
    brutos = sorted(
        ArquivoBruto(
            arquivo["serie"], date.fromisoformat(arquivo["extraido_em"]), Path(arquivo["caminho"])
        )
        for arquivo in arquivos
    )
    try:
        linhas = ler_linhas(brutos)
        with conectar_ao_banco() as conexao:
            gravadas = gravar(conexao, linhas)
    except ErroDeCarga as erro:
        # Arquivo fora do formato ou série sem cadastro: repetir a task daria o mesmo erro.
        raise AirflowFailException(str(erro)) from erro

    logger.info(
        "%d arquivo(s), %d ponto(s) lido(s), %d inserido(s) ou alterado(s)",
        len(brutos),
        len(linhas),
        gravadas,
    )
    return gravadas


@task
def quality_checks(arquivos: list[dict]) -> None:
    series = sorted({arquivo["serie"] for arquivo in arquivos})
    with conectar_ao_banco() as conexao:
        linhas, periodicidades = ler_do_banco(conexao, series)

    problemas = checar(linhas, periodicidades, data_de_referencia())
    for problema in problemas:
        logger.error(problema)
    if problemas:
        # Dado ruim não melhora com nova tentativa: falha de uma vez, sem gastar os retries.
        raise AirflowFailException(f"{len(problemas)} problema(s) de qualidade")

    logger.info("%d série(s), %d ponto(s): nenhum problema", len(periodicidades), len(linhas))
