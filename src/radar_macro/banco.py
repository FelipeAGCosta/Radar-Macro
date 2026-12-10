import psycopg
from dotenv import find_dotenv, load_dotenv


def conectar() -> psycopg.Connection:
    """Conecta com as variáveis PG* do ambiente, completadas pelo arquivo .env.

    A conexão fica em autocommit: só o que estiver dentro de `conexao.transaction()`
    é gravado junto ou desfeito junto.
    """
    load_dotenv(find_dotenv(usecwd=True))
    return psycopg.connect(autocommit=True)
