# Radar Macro

Pipeline de dados de estudo com indicadores públicos do Banco Central do Brasil: Selic, CDI, IPCA e câmbio.

> **Em construção.** Hoje existem a fundação do repositório (Marco 0), o extrator da API do Banco Central (Marco 1), que baixa uma série e salva o JSON bruto em uma pasta local, e a carga desses arquivos em um PostgreSQL local, com checks de qualidade (Marco 2). Cada etapa é um comando rodado à mão. Airflow, AWS, camada analítica e painel ainda não foram implementados. Este README separa o que é plano do que já funciona.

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
| CI no GitHub Actions (`ruff check` e `pytest`, com um PostgreSQL descartável para os testes de integração) | Implementado |
| Extração da API SGS | Implementado: comando de linha que baixa uma série em janelas de até 10 anos e salva o JSON bruto em pasta local |
| Banco local e carga idempotente | Implementado: PostgreSQL local em Docker, migrações SQL, carga dos JSONs brutos por upsert e checks de qualidade, com testes de integração no CI |
| Orquestração com Airflow em Docker | Planejado |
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

Fora `src/radar_macro/`, `sql/migrations/`, `tests/unit/`, `tests/integration/` e `tests/fixtures/`, as pastas ainda estão vazias.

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

Depois:

```
docker compose up -d --wait
docker compose ps
```

O `ps` deve mostrar o serviço `postgres` como `healthy`. Para parar, `docker compose down`: os dados ficam guardados em um volume do Docker e voltam no próximo `up`.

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

## Licença

[MIT](LICENSE)
