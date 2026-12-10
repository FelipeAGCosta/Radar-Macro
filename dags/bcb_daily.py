from datetime import timedelta

import pendulum
from airflow.sdk import dag, task

from bcb_tasks import (
    FUSO,
    SERIES,
    data_de_referencia,
    load_staging,
    quality_checks,
    save_raw,
)
from radar_macro.cliente_sgs import ClienteSGS

# A API devolve o ponto mensal de cada mês que a janela toca. O IPCA de um mês só é publicado
# por volta do dia 10 do mês seguinte: se sair depois disso, uma janela de 10 dias já não toca
# o mês anterior e o valor nunca seria buscado. Refazer 60 dias cobre esse caso, traz as
# revisões recentes e recupera os dias em que a máquina ficou desligada.
DIAS_DA_JANELA = 60


@task
def extract() -> list[dict]:
    fim = data_de_referencia()
    inicio = fim - timedelta(days=DIAS_DA_JANELA)
    with ClienteSGS() as cliente:
        return [
            {
                "serie": serie,
                "inicio": inicio.isoformat(),
                "fim": fim.isoformat(),
                "corpo": cliente.buscar(serie, inicio, fim).corpo.decode(),
            }
            for serie in SERIES
        ]


@dag(
    schedule="0 20 * * 1-5",
    start_date=pendulum.datetime(2026, 12, 1, tz=FUSO),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 3, "retry_delay": timedelta(minutes=5)},
    tags=["bcb"],
)
def bcb_daily():
    arquivos = save_raw(extract())
    load_staging(arquivos) >> quality_checks(arquivos)


bcb_daily()
