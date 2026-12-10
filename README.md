# Radar Macro

Pipeline de dados de estudo com indicadores públicos do Banco Central do Brasil: Selic, CDI, IPCA e câmbio.

> **Em construção.** Hoje existem a fundação do repositório (Marco 0), o extrator da API do Banco Central (Marco 1), que baixa uma série e salva o JSON bruto em uma pasta local, e a carga desses arquivos em um PostgreSQL local, com checks de qualidade (Marco 2). Cada etapa pode ser rodada à mão, por comando. No Airflow local em Docker (Marco 3), a DAG `bcb_daily` encadeia as quatro etapas em dia útil e a `bcb_backfill` faz a carga histórica de uma série. AWS, camada analítica e painel ainda não foram implementados. Este README separa o que é plano do que já funciona.

## Objetivo

Projeto de portfólio para praticar engenharia de dados de ponta a ponta: buscar dados em uma API pública, guardar o dado bruto, carregar em um banco relacional, modelar uma camada analítica e mostrar o resultado em um painel.

O volume é pequeno (algumas séries temporais) e o projeto é tratado como tal.

## Fluxo planejado

```
API SGS (Banco Central)
        │
        ▼
Airflow local em Docker ──► Amazon S3 (dado bruto)
                                   │
                                   ▼
                          PostgreSQL no Amazon RDS
                                   │
                                   ▼
                          Camada analítica em SQL
                                   │
                                   ▼
                               Power BI
```

## O que existe hoje

| Etapa | Estado |
|---|---|
| Estrutura do repositório | Implementado |
| Pacote Python `radar_macro`, ruff e pytest | Implementado |
| CI no GitHub Actions (`ruff check` e `pytest`, com um PostgreSQL descartável para os testes de integração e o Airflow instalado para o teste das DAGs) | Implementado |
| Extração da API SGS | Implementado: comando de linha que baixa uma série em janelas de até 10 anos e salva o JSON bruto em pasta local |
| Banco local e carga idempotente | Implementado: PostgreSQL local em Docker, migrações SQL, carga dos JSONs brutos por upsert e checks de qualidade, com testes de integração no CI |
| Orquestração com Airflow em Docker | Implementado: Airflow 3.4.0 em Docker com LocalExecutor, a DAG `bcb_daily` (extração, dado bruto em pasta local, carga e checks, em dia útil às 20h), a DAG `bcb_backfill` (carga histórica de uma série, com uma task de extração por janela de 10 anos) e o teste de carregamento das DAGs no CI |
| Dado bruto no S3 e PostgreSQL no RDS, via Terraform | Planejado |
| Camada analítica em SQL | Planejado |
| Painel no Power BI | Planejado |

A tabela é atualizada no mesmo PR que entrega cada etapa.

## Estrutura de pastas

| Pasta | Para que serve |
|---|---|
| `dags/` | Definição das DAGs do Airflow |
| `src/radar_macro/` | Código Python do pipeline |
| `sql/migrations/` | Scripts SQL que criam schemas e tabelas |
| `sql/marts/` | Views da camada analítica, uma por arquivo |
| `tests/unit/` | Testes unitários |
| `tests/fixtures/` | Respostas reais da API SGS usadas nos testes |
| `tests/integration/` | Testes contra um PostgreSQL de verdade |
| `tests/dags/` | Testes de carregamento das DAGs |
| `infra/terraform/` | Infraestrutura na AWS |
| `powerbi/` | Arquivo `.pbix` e capturas do painel |
| `docs/` | Contexto, arquitetura e registro de decisões |

As pastas `sql/marts/`, `infra/terraform/` e `powerbi/` ainda estão vazias.

## Limites do projeto

- **Custo zero na AWS.** Só recursos do free tier. Por isso o projeto não usa MWAA, NAT Gateway, Secrets Manager nem Multi-AZ.
- **Segredos fora do repositório.** Credenciais ficam em um `.env` local, que o Git ignora, assim como o estado e as variáveis do Terraform.
- **Um marco de cada vez.** Cada etapa entra em um PR próprio.

Os motivos estão em [docs/decisoes.md](docs/decisoes.md). A arquitetura completa está em [docs/02-contexto-e-arquitetura.md](docs/02-contexto-e-arquitetura.md).

## Como rodar

Ainda não há pipeline completo. O que dá para executar hoje é o lint, os testes, o extrator e a carga no banco local, com Python 3.12 (PowerShell):

```
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
ruff check .
pytest
```

Os testes não acessam a internet: usam respostas gravadas em `tests/fixtures/`.

Os testes de `tests/integration/` precisam do banco local no ar (seção "Banco local", abaixo). Cada execução cria um banco temporário com nome sorteado, aplica as migrações nele e o apaga no fim, sem tocar nos seus dados. Sem banco disponível, esses testes são pulados na sua máquina; no CI, a falta do banco reprova.

Os testes de `tests/dags/` pedem ao Airflow para ler a pasta `dags/` e conferem que as duas DAGs carregam sem erro, com as tasks, a ordem, o agendamento, os parâmetros e os retries esperados. O Airflow não tem suporte ao Windows fora do Docker, então ele não entra no `.venv`: na sua máquina esses testes são pulados, e no CI, onde o Airflow é instalado, a falta dele reprova.

### Extrator da API SGS

Baixa uma série do Banco Central para o período pedido. Este comando acessa a API de verdade:

```
python -m radar_macro.extract --serie 12 --inicio 2000-01-01 --fim 2026-12-01 --saida data/raw/
```

| Opção | O que é |
|---|---|
| `--serie` | Código da série no SGS. As do projeto: 11 (Selic), 12 (CDI), 433 (IPCA) e 1 (dólar comercial, venda) |
| `--inicio` e `--fim` | Período, em `aaaa-mm-dd`, com as duas datas incluídas |
| `--saida` | Pasta onde os arquivos são gravados |

A API aceita no máximo 10 anos por consulta em séries diárias, então o período é dividido em janelas. Cada janela vira um arquivo, com o JSON exatamente como a API devolveu:

```
data/raw/sgs/serie=12/extraido_em=2026-12-10/2000-01-01_2009-12-31.json
data/raw/sgs/serie=12/extraido_em=2026-12-10/2010-01-01_2019-12-31.json
data/raw/sgs/serie=12/extraido_em=2026-12-10/2020-01-01_2026-12-01.json
```

A pasta `data/` fica fora do Git. Erro passageiro da API (429, 5xx ou timeout) é tentado até 4 vezes, com espera crescente entre as tentativas. Se a extração falhar, o comando termina com código de saída 1.

### Banco local

Um PostgreSQL 16 em Docker, na porta 5433 da própria máquina. Precisa do Docker Desktop aberto.

Crie um arquivo `.env` na raiz do projeto com as variáveis abaixo e escolha uma senha. O arquivo fica fora do Git.

```
PGHOST=127.0.0.1
PGPORT=5433
PGUSER=radar
PGPASSWORD=
PGDATABASE=radar_macro
```

Use `127.0.0.1` e não `localhost`: no Windows, `localhost` tenta primeiro o endereço IPv6, onde o banco não está, e cada conexão demora cerca de 2 segundos a mais.

O mesmo `docker-compose.yaml` descreve o Airflow, e o Compose confere as variáveis do arquivo inteiro antes de subir qualquer serviço. Por isso o `.env` também precisa das quatro variáveis da seção "Airflow local", abaixo, mesmo para subir só o banco.

Depois:

```
docker compose up -d --wait postgres
docker compose ps
```

O `ps` deve mostrar o serviço `postgres` como `healthy`. Sem o nome do serviço no fim, o `up` sobe também o Airflow. Para parar, `docker compose down`: os dados ficam guardados em um volume do Docker e voltam no próximo `up`.

Usuário, senha e nome do banco valem só na primeira vez que o banco é criado. Mudar esses valores depois não altera um banco que já existe.

### Migrações

Com o banco no ar, este comando cria os schemas e as tabelas:

```
python -m radar_macro.migrate
```

Ele lê os arquivos de `sql/migrations/` em ordem de número, aplica os que faltam e anota cada um na tabela `schema_migrations`. Rodar de novo não faz nada: a saída é `nenhuma migração pendente`.

| Arquivo | O que cria |
|---|---|
| `001_schemas.sql` | Os schemas `raw`, `staging` e `marts` |
| `002_staging.sql` | `staging.serie` e `staging.valor_serie`, com chave primária `(serie_codigo, data)` |
| `003_series.sql` | As quatro séries do projeto em `staging.serie` |

Migração já aplicada não é editada: uma mudança no banco entra como um arquivo novo, com o número seguinte.

### Carga

Lê os JSONs que o extrator gravou e os coloca em `staging.valor_serie`:

```
python -m radar_macro.load --entrada data/raw/
```

A saída diz quantos arquivos e pontos foram lidos e quantas linhas foram inseridas ou alteradas:

```
INFO 3 arquivo(s), 6759 ponto(s) lido(s), 6759 inserido(s) ou alterado(s)
```

Repetir o comando não muda o banco: a segunda execução termina com `0 inserido(s) ou alterado(s)`. Se o BCB revisar um valor e ele vier diferente em uma extração mais nova, só essa linha é atualizada.

Todos os arquivos são validados antes de qualquer gravação, e a gravação acontece em uma única transação. Um arquivo fora do formato ou uma série sem cadastro em `staging.serie` interrompe a carga com código de saída 1, sem gravar nada.

### Checks de qualidade

Confere o que está em `staging.valor_serie`:

```
python -m radar_macro.quality
python -m radar_macro.quality --serie 12
```

Sem `--serie`, confere todas as séries cadastradas. A opção pode ser repetida.

| Check | O que reprova |
|---|---|
| Duplicatas | Mais de uma linha para a mesma série e data |
| Nulos | Linha sem valor |
| Faixa plausível | Valor de 1995 em diante fora da faixa da série: 0,001 a 0,5 para Selic e CDI (% ao dia), -2 a 5 para o IPCA (% no mês), 0,5 a 15 para o dólar |
| Última data | Série sem nenhum valor, ou com o último valor há mais de 10 dias (diária) ou 75 dias (mensal) |

Cada problema sai em uma linha, com a série e o primeiro ponto afetado:

```
ERROR série 12: 1 valor(es) fora da faixa de 0.001 a 0.5, o primeiro é 13.65 em 2026-11-03
ERROR 1 problema(s) de qualidade
```

Código de saída: 0 sem problemas, 1 com algum problema, 2 quando não foi possível conferir (banco fora do ar ou série sem cadastro).

### Airflow local

O Airflow é o orquestrador: o programa que agenda e encadeia as etapas acima. Cada fluxo é descrito em uma DAG, um arquivo Python da pasta `dags/`. Hoje existem a `bcb_daily` e a `bcb_backfill`.

Roda em Docker, na versão 3.4.0, com os serviços adaptados do `docker-compose.yaml` oficial dessa versão. A variante é a do LocalExecutor, em que as tasks rodam na mesma máquina do agendador: saíram o Redis, o worker Celery e o Flower. O Docker Desktop precisa de pelo menos 4 GB de memória.

Acrescente ao `.env` as quatro variáveis abaixo:

```
AIRFLOW_DB_PASSWORD=
AIRFLOW_JWT_SECRET=
AIRFLOW_FERNET_KEY=
AIRFLOW_ADMIN_PASSWORD=
```

| Variável | Para que serve |
|---|---|
| `AIRFLOW_DB_PASSWORD` | Senha do banco de metadados do Airflow. Só letras e números, porque ela entra em uma URL |
| `AIRFLOW_JWT_SECRET` | Segredo que assina os tokens trocados entre os contêineres do Airflow e os do login na interface |
| `AIRFLOW_FERNET_KEY` | Chave que cifra as senhas que o Airflow guarda no banco de metadados |
| `AIRFLOW_ADMIN_PASSWORD` | Senha do usuário `admin` da interface |

Este comando sorteia os quatro valores e imprime as linhas prontas para colar no arquivo:

```
python -c "import base64, os, secrets; print('AIRFLOW_DB_PASSWORD=' + secrets.token_hex(16)); print('AIRFLOW_JWT_SECRET=' + secrets.token_urlsafe(48)); print('AIRFLOW_FERNET_KEY=' + base64.urlsafe_b64encode(os.urandom(32)).decode()); print('AIRFLOW_ADMIN_PASSWORD=' + secrets.token_urlsafe(12))"
```

Duas variáveis são opcionais: `AIRFLOW_ADMIN_USER` (padrão `admin`) e `AIRFLOW_PORT` (padrão `8080`). A senha do banco de metadados e o usuário da interface valem só na primeira subida: mudar o `.env` depois não altera o que já foi criado.

Depois:

```
docker compose up -d --build --wait
docker compose ps
```

A primeira vez baixa a imagem do Airflow e leva alguns minutos. O `ps` deve mostrar seis serviços como `healthy`. A interface fica em http://127.0.0.1:8080, com o usuário `admin` e a senha que você definiu. A lista mostra as duas DAGs, pausadas. Um arquivo novo em `dags/` pode levar até 5 minutos para aparecer.

| Serviço | Papel |
|---|---|
| `airflow-apiserver` | Interface web e API, publicada só na própria máquina |
| `airflow-scheduler` | Decide o que roda e quando. Com o LocalExecutor, é ele que executa as tasks |
| `airflow-dag-processor` | Lê os arquivos de `dags/` e registra as DAGs |
| `airflow-triggerer` | Acompanha tasks que esperam um evento externo. As DAGs do projeto não usam |
| `airflow-init` | Roda uma vez e termina: cria as tabelas de metadados e o usuário da interface |
| `airflow-db` | PostgreSQL com os metadados do Airflow, separado do banco de dados do projeto |
| `postgres` | O banco de dados do projeto, da seção "Banco local" |

A imagem do Airflow é estendida pelo `Dockerfile`, que instala o pacote `radar_macro`. As pastas `dags/`, `src/` e `data/` são montadas nos contêineres: editar uma DAG ou o código do pacote não exige reconstruir a imagem, e o que uma DAG gravar em `data/` aparece na sua máquina. Mudar as dependências no `pyproject.toml` exige (`docker compose build`).

As DAGs não conhecem endereço, senha nem pasta. Elas pedem ao Airflow, pelo nome, uma conexão e uma variável, que o Compose entrega aos contêineres como variáveis de ambiente:

| Nome no Airflow | Variável de ambiente | O que é |
|---|---|---|
| Conexão `radar_postgres` | `AIRFLOW_CONN_RADAR_POSTGRES` | O banco de dados do projeto. É montada com `PGUSER`, `PGPASSWORD` e `PGDATABASE` do `.env`. O endereço é `postgres:5432`, o do banco dentro da rede do Compose, e não `127.0.0.1:5433`, que é o visto pela sua máquina |
| Variável `radar_raw_dir` | `AIRFLOW_VAR_RADAR_RAW_DIR` | A pasta do dado bruto dentro do contêiner: `/opt/airflow/data/raw`, que é a `data/raw/` do projeto |

Isso não pede nenhuma linha nova no `.env`. A senha do banco não pode ter aspas duplas nem barra invertida, porque a conexão é escrita em JSON. Conexão e variável definidas assim não aparecem nas telas de conexões e de variáveis da interface: essas telas só listam o que está guardado no banco de metadados.

Os serviços voltam sozinhos quando o Docker Desktop é aberto. Para parar tudo, `docker compose down`.

### DAG `bcb_daily`

Roda de segunda a sexta, às 20h de Brasília, e tem quatro tasks (etapas) em fila:

| Task | O que faz |
|---|---|
| `extract` | Busca na API SGS os últimos 60 dias das quatro séries |
| `save_raw` | Grava cada resposta, sem alterar, em `data/raw/sgs/serie=N/extraido_em=data/` |
| `load_staging` | Lê esses arquivos, valida e faz o upsert em `staging.valor_serie` |
| `quality_checks` | Roda os checks de qualidade nas quatro séries |

Ela precisa das migrações já aplicadas no banco (seção "Migrações").

A DAG nasce pausada. Para ligar, use o botão ao lado do nome na interface ou:

```
docker compose exec airflow-scheduler airflow dags unpause bcb_daily
```

Ao ser ligada, ela roda uma vez, referente ao último horário agendado que já passou, e depois segue o agendamento. Com a DAG ligada, o botão de disparo da interface roda uma execução na hora.

O período buscado termina no dia a que a execução se refere, e não no dia em que ela de fato roda: reprocessar uma execução antiga refaz o mesmo período e reescreve os mesmos arquivos. Repetir não muda o banco, porque o upsert só altera a linha cujo valor veio diferente.

Uma task que falha é tentada mais 3 vezes, com 5 minutos de espera. Check de qualidade reprovado e arquivo fora do formato são exceção: falham de uma vez, porque repetir daria o mesmo resultado.

### DAG `bcb_backfill`

Faz a carga histórica de uma série. Não tem agendamento: roda quando é disparada, com três parâmetros.

| Parâmetro | O que é | Padrão |
|---|---|---|
| `serie` | Código da série: 1, 11, 12 ou 433 | 12 |
| `inicio` | Primeiro dia do período, em `aaaa-mm-dd` | `1980-01-01` |
| `fim` | Último dia do período, em `aaaa-mm-dd` | O dia da execução |

O período é dividido em janelas de até 10 anos, e o Airflow cria uma task `extract` para cada janela (dynamic task mapping). De 1980 até 2026 são 5. Depois vêm as mesmas `save_raw`, `load_staging` e `quality_checks` da `bcb_daily`.

```
plan_windows ──► extract (uma por janela) ──► save_raw ──► load_staging ──► quality_checks
```

Para carregar o histórico completo, ligue a DAG na interface e dispare uma execução para cada série. O botão de disparo abre um formulário com os três parâmetros: basta trocar a série e deixar as datas como estão. As execuções entram em fila e rodam uma de cada vez, com no máximo duas tasks ao mesmo tempo.

Série fora da lista ou data fora do formato são recusadas já no disparo. Início depois do fim falha na primeira task, sem novas tentativas.

O `quality_checks` confere a série inteira que está no banco, e não só o período carregado. Carregar apenas um trecho antigo de uma série que ainda não tem dados recentes reprova no check de última data.

## Licença

[MIT](LICENSE)
