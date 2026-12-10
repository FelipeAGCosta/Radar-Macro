from datetime import timedelta

import pytest

TASKS_COMUNS = {
    "save_raw": {"extract"},
    "load_staging": {"save_raw"},
    "quality_checks": {"save_raw", "load_staging"},
}


def dependencias(dag) -> dict[str, set[str]]:
    return {task.task_id: set(task.upstream_task_ids) for task in dag.tasks}


def test_nenhum_arquivo_de_dag_falha_ao_importar(dagbag):
    assert dagbag.import_errors == {}
    assert set(dagbag.dags) == {"bcb_daily", "bcb_backfill"}


def test_bcb_daily_tem_as_quatro_tasks_em_fila(dagbag):
    dag = dagbag.dags["bcb_daily"]

    assert dependencias(dag) == {"extract": set(), **TASKS_COMUNS}


def test_bcb_daily_roda_em_dia_util_as_20h_de_brasilia_sem_catchup(dagbag):
    dag = dagbag.dags["bcb_daily"]

    assert dag.schedule == "0 20 * * 1-5"
    assert dag.timezone.name == "America/Sao_Paulo"
    assert dag.catchup is False
    assert dag.max_active_runs == 1


def test_bcb_backfill_extrai_uma_task_por_janela(dagbag):
    dag = dagbag.dags["bcb_backfill"]

    assert dependencias(dag) == {
        "plan_windows": set(),
        "extract": {"plan_windows"},
        **TASKS_COMUNS,
    }
    assert {task.task_id for task in dag.tasks if task.is_mapped} == {"extract"}


def test_bcb_backfill_so_roda_disparada_e_com_os_tres_parametros(dagbag):
    dag = dagbag.dags["bcb_backfill"]

    assert dag.schedule is None
    assert set(dag.params) == {"serie", "inicio", "fim"}
    assert dag.max_active_runs == 1
    assert dag.max_active_tasks == 2


@pytest.mark.parametrize("dag_id", ["bcb_daily", "bcb_backfill"])
def test_toda_task_tem_tres_retries_com_cinco_minutos_de_espera(dagbag, dag_id):
    for task in dagbag.dags[dag_id].tasks:
        assert task.retries == 3, task.task_id
        assert task.retry_delay == timedelta(minutes=5), task.task_id
