ARG AIRFLOW_VERSION=3.4.0
ARG PYTHON_VERSION=3.12

FROM apache/airflow:${AIRFLOW_VERSION}-python${PYTHON_VERSION}

ARG AIRFLOW_VERSION
ARG PYTHON_VERSION

COPY --chown=airflow:0 pyproject.toml README.md /opt/radar-macro/
COPY --chown=airflow:0 src /opt/radar-macro/src

# As constraints do Airflow travam as versões das bibliotecas que ele usa: sem elas,
# instalar o pacote poderia trocar uma dependência do próprio Airflow.
# Instalação editável: o Python lê o código de /opt/radar-macro/src, que o Compose
# cobre com a pasta src/ da máquina. Editar o código não exige reconstruir a imagem.
RUN pip install --no-cache-dir \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt" \
    --editable /opt/radar-macro
