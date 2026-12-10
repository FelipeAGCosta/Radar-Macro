import psycopg
from dotenv import find_dotenv, load_dotenv


def conectar(**parametros: str | int | None) -> psycopg.Connection:
    """Conecta com as variáveis PG* do ambiente, completadas pelo arquivo .env.

    Parâmetros passados aqui (host, port, user, password, dbname) valem mais que o ambiente.
    A conexão fica em autocommit: só o que estiver dentro de `conexao.transaction()`
    é gravado junto ou desfeito junto.
    """
    load_dotenv(find_dotenv(usecwd=True))
    return psycopg.connect(autocommit=True, **parametros)
