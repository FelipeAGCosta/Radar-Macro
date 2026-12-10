# Radar Macro

Pipeline de dados de estudo com indicadores públicos do Banco Central do Brasil: Selic, CDI, IPCA e câmbio.

> **Em construção.** Hoje existe a fundação do repositório (Marco 0): estrutura de pastas, pacote Python, lint, um teste trivial e CI. Nenhuma etapa do pipeline foi implementada ainda. Este README separa o que é plano do que já funciona.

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
| Pacote Python `radar_macro`, ruff e pytest | Implementado (só um teste trivial) |
| CI no GitHub Actions (`ruff check` e `pytest`) | Implementado |
| Extração da API SGS | Planejado |
| Banco local e carga idempotente | Planejado |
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
| `tests/integration/` | Testes contra um PostgreSQL de verdade |
| `tests/dags/` | Testes de carregamento das DAGs |
| `infra/terraform/` | Infraestrutura na AWS |
| `powerbi/` | Arquivo `.pbix` e capturas do painel |
| `docs/` | Contexto, arquitetura e registro de decisões |

Fora `src/radar_macro/` e `tests/unit/`, as pastas ainda estão vazias.

## Limites do projeto

- **Custo zero na AWS.** Só recursos do free tier. Por isso o projeto não usa MWAA, NAT Gateway, Secrets Manager nem Multi-AZ.
- **Segredos fora do repositório.** Credenciais ficam em um `.env` local, que o Git ignora, assim como o estado e as variáveis do Terraform.
- **Um marco de cada vez.** Cada etapa entra em um PR próprio.

Os motivos estão em [docs/decisoes.md](docs/decisoes.md). A arquitetura completa está em [docs/02-contexto-e-arquitetura.md](docs/02-contexto-e-arquitetura.md).

## Como rodar

Ainda não há pipeline para rodar. O que dá para executar hoje é o lint e o teste, com Python 3.12 (PowerShell):

```
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
ruff check .
pytest
```

## Licença

[MIT](LICENSE)
