from datetime import date, timedelta

from airflow.sdk import Param, dag, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException

from bcb_tasks import SERIES, data_de_referencia, load_staging, quality_checks, save_raw
from radar_macro.cliente_sgs import ClienteSGS
from radar_macro.janelas import gerar_janelas


@task
def plan_windows() -> list[dict]:
    parametros = get_current_context()["params"]
    inicio = date.fromisoformat(parametros["inicio"])
    fim = date.fromisoformat(parametros["fim"]) if parametros["fim"] else data_de_referencia()
    if inicio > fim:
        raise AirflowFailException(f"início ({inicio}) depois do fim ({fim})")
    return [
        {"inicio": janela.inicio.isoformat(), "fim": janela.fim.isoformat()}
        for janela in gerar_janelas(inicio, fim)
    ]


@task(map_index_template="{{ task.op_kwargs['janela']['inicio'] }}")
def extract(janela: dict) -> dict:
    serie = get_current_context()["params"]["serie"]
    with ClienteSGS() as cliente:
        resposta = cliente.buscar(
            serie, date.fromisoformat(janela["inicio"]), date.fromisoformat(janela["fim"])
        )
    return {"serie": serie, **janela, "corpo": resposta.corpo.decode()}


@dag(
    schedule=None,
    # Uma execução por vez e duas tasks por vez: disparar as quatro séries em seguida não
    # abre dezenas de pedidos simultâneos na API nem dezenas de processos na máquina.
    max_active_runs=1,
    max_active_tasks=2,
    default_args={"retries": 3, "retry_delay": timedelta(minutes=5)},
    params={
        "serie": Param(12, type="integer", enum=SERIES, description="Código da série no SGS"),
        "inicio": Param(
            "1980-01-01", type="string", format="date", description="Primeiro dia do período"
        ),
        "fim": Param(
            None,
            type=["null", "string"],
            format="date",
            description="Último dia do período. Vazio: o dia da execução",
        ),
    },
    tags=["bcb"],
)
def bcb_backfill():
    # O número de janelas só é conhecido na execução: o Airflow cria uma task extract
    # para cada item devolvido por plan_windows.
    extracoes = extract.expand(janela=plan_windows())
    arquivos = save_raw(extracoes)
    load_staging(arquivos) >> quality_checks(arquivos)


bcb_backfill()
