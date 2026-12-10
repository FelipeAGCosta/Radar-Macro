import os
from pathlib import Path

import pytest

DAGS = Path(__file__).parents[2] / "dags"


@pytest.fixture(scope="session")
def dagbag(tmp_path_factory):
    """Carrega os arquivos de dags/ como o Airflow faz, sem banco de metadados."""
    with pytest.MonkeyPatch.context() as ambiente:
        # Definidas antes do primeiro import: o Airflow lê a configuração ao ser importado.
        ambiente.setenv("AIRFLOW_HOME", str(tmp_path_factory.mktemp("airflow")))
        ambiente.setenv("AIRFLOW__CORE__LOAD_EXAMPLES", "False")
        try:
            from airflow.dag_processing.dagbag import DagBag
        except ImportError as erro:
            # No CI a falta do Airflow tem de reprovar: pular deixaria o check verde sem testar.
            if os.environ.get("CI"):
                raise
            pytest.skip(f"Airflow não instalado: {erro}")
        yield DagBag(dag_folder=DAGS)
