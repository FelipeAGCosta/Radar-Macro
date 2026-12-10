# Contexto e arquitetura: Radar Macro

> Documento de referência técnica do projeto. Pesquisado em 03/12/2026: versões, preços e limites podem mudar, então confira as fontes antes de decisões que dependam deles.

## 1. A ideia em uma frase

Um pipeline de dados que coleta diariamente indicadores econômicos do Banco Central (Selic, CDI, IPCA e dólar), guarda o dado bruto no **Amazon S3**, carrega no **PostgreSQL do Amazon RDS**, transforma em uma camada analítica em SQL e mostra tudo num **dashboard do Power BI**, com orquestração no **Apache Airflow**, infraestrutura em **Terraform**, testes e **CI no GitHub Actions**.

**Por que esse projeto:** junta três lacunas do portfólio (nuvem, orquestração e pipeline de ponta a ponta) num único projeto coeso, com uma história fácil de contar em entrevista: "o dado sai de uma API pública, é versionado no S3, carregado de forma idempotente no banco e vira indicador".

## 2. Arquitetura

```
           ┌────────────────── Airflow (Docker, no meu PC) ──────────────────┐
           │                                                                  │
 API SGS   │  extract ──► save_raw ──► load_staging ──► quality_checks ──►    │
 do BCB ───┼─────────────────│──────────────│──────────────────│──── refresh_marts
           │                 │              │                  │              │
           └─────────────────┼──────────────┼──────────────────┼──────────────┘
                             ▼              ▼                  ▼
                     ┌──────────────┐   ┌───────────────────────────────┐
                     │  Amazon S3   │   │ PostgreSQL (Amazon RDS)       │
                     │ raw/ (JSON)  │   │ raw → staging → marts (views) │
                     └──────────────┘   └───────────────┬───────────────┘
                                                        ▼
                                                 Power BI Desktop
 Terraform: cria e destrói S3, RDS, security group, IAM e orçamento.
 GitHub Actions: lint, testes, teste de integridade das DAGs, terraform validate.
```

### Onde cada coisa roda, e por quê

| Componente | Onde | Por quê |
|---|---|---|
| Airflow | **Local, em Docker Compose** | O Airflow gerenciado da AWS (MWAA) custa a partir de US$ 0,49/h no ambiente small (cerca de US$ 365/mês ligado direto) e não tem free tier. Uma EC2 pequena do free tier não tem memória: a documentação pede pelo menos 4 GB (ideal 8 GB) só para o Docker do Airflow. |
| Dado bruto | **Amazon S3** | Barato, durável, e vira a "fonte da verdade": se o banco sumir, recarrego tudo a partir do S3. |
| Banco analítico | **Amazon RDS for PostgreSQL** (db.t4g.micro) | Coberto pelo plano gratuito/créditos para contas novas. Mostra banco gerenciado na nuvem, rede e segurança. |
| Infraestrutura | **Terraform** | Sobe e derruba tudo com um comando. Evita recurso esquecido gerando custo e é uma habilidade pedida em vagas. |
| Dashboard | **Power BI Desktop** (gratuito) | Já domino; o .pbix e os prints vão para o repositório. Publicar na web exige licença paga, então não é o caminho. |

**Opcional (só no fim, se sobrar crédito):** subir o mesmo docker-compose numa EC2 t3.medium (4 GB) por algumas horas para gravar uma demonstração do Airflow rodando na nuvem, e destruir em seguida. Custo da ordem de centavos de dólar por hora; confira na calculadora antes.

## 3. Fonte de dados: API do Banco Central

### SGS (Sistema Gerenciador de Séries Temporais)

- **Período:** `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json&dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa`
- **Últimos N valores:** `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados/ultimos/{N}?formato=json` (até 20).
- **Limite importante:** desde 26/03/2025 o BCB exige filtros e **limita cada consulta por período a 10 anos**; acima disso a API retorna erro. Para a carga histórica, o extrator precisa **quebrar o período em janelas de até 10 anos**. Isso é um ótimo ponto para contar na entrevista.
- **Formato esperado da resposta:** lista de objetos `{"data": "dd/MM/aaaa", "valor": "..."}`, com o valor como texto. Confirme no Marco 1 fazendo uma chamada real e salve a resposta como fixture de teste.

### Séries sugeridas (confirmar código e unidade no portal antes de usar)

| Indicador | Código SGS | Periodicidade | Unidade |
|---|---|---|---|
| Selic diária | 11 | diária (dias úteis) | % a.d. |
| Meta Selic (Copom) | 432 | diária | % a.a. |
| CDI | 12 | diária (dias úteis) | % a.d. |
| IPCA mensal | 433 | mensal | % no mês |
| IPCA acumulado 12 meses | 13522 | mensal | % |
| Dólar comercial, venda | 1 | diária (dias úteis) | R$/US$ |

O código 12 (CDI) e o 433 (IPCA) são os mesmos que o Open Finance Dashboard já usa. Para começar, quatro séries bastam (11, 12, 433 e 1); as outras entram quando a camada analítica pedir.

**Opcional depois:** a plataforma Olinda do BCB tem APIs OData para PTAX e para as expectativas do boletim Focus (`olinda.bcb.gov.br`). Só incluir se o projeto principal estiver pronto.

### Cuidados com a API

- Feriados e fins de semana não têm valor nas séries diárias: não tratar como dado faltando.
- A API pode demorar ou falhar: timeout, retry com backoff exponencial e respeito a `Retry-After` (o mesmo padrão que já usei no Open Finance).
- Valores podem ser revisados. Por isso a carga é **upsert** por (série, data), nunca "insert cego".
- Datas vêm em `dd/MM/aaaa`: converter para `date` na staging; decimal com ponto, como texto: converter para `NUMERIC`, não `float`.

## 4. Stack

| Camada | Escolha | Observação |
|---|---|---|
| Linguagem | Python 3.12 | Airflow 3.4 exige Python 3.11+. |
| Orquestração | Apache Airflow 3.x (última estável: 3.4.0, de 06/11/2026) | Fixar a versão no compose e no `requirements`. Usar TaskFlow API (`@dag`, `@task`). |
| Execução local | Docker Desktop (WSL2) + docker-compose oficial do Airflow | Variante enxuta com LocalExecutor (sem Redis/Celery) para caber na memória. |
| Cliente HTTP | httpx | Já conheço. |
| Validação | Pydantic 2 | Modelo para cada ponto da série. |
| AWS SDK | boto3 / provider Amazon do Airflow | S3Hook para gravar o bruto. |
| Banco | PostgreSQL 16+ (local em Docker no início, RDS depois) | Mesmo SQL nos dois. |
| Migrações | Alembic **ou** arquivos SQL versionados | Recomendo SQL versionado simples (`sql/migrations/001_...sql`): o projeto é de dados e o SQL fica visível para o recrutador. |
| IaC | Terraform 1.x com provider AWS | State local, fora do Git. Sem backend remoto. |
| Qualidade | ruff, pytest, testes de integridade das DAGs | |
| CI | GitHub Actions | Sem credenciais da AWS no CI. |
| BI | Power BI Desktop | Conector PostgreSQL nativo. |

**Fora do escopo de propósito:** dbt, Spark, Kafka, Kubernetes, MWAA, Glue, Athena. dbt é o candidato natural a "próximo passo" e pode entrar como marco opcional.

## 5. Modelo de dados

Três schemas no PostgreSQL:

**`raw`**: o que veio da API, sem tratamento.
- `raw.sgs_payload(id, serie_codigo, janela_inicio, janela_fim, s3_key, payload jsonb, extraido_em)`

**`staging`**: dado tipado e deduplicado.
- `staging.serie(codigo PK, nome, unidade, periodicidade, fonte)`: dimensão das séries.
- `staging.valor_serie(serie_codigo FK, data date, valor numeric, carregado_em, PK (serie_codigo, data))`: carga com `INSERT ... ON CONFLICT DO UPDATE`.

**`marts`**: views para análise e para o Power BI.
- `marts.dim_calendario`: datas, mês, ano, dia útil.
- `marts.selic_vs_ipca_12m`: juro real ex-post mensal (Selic acumulada em 12 meses contra o IPCA de 12 meses).
- `marts.cdi_acumulado`: fator acumulado do CDI com `exp(sum(ln(1 + taxa/100)))` em window function.
- `marts.decisoes_copom`: mudanças na meta Selic detectadas com `LAG`.
- `marts.dolar_mensal`: média, mínimo, máximo e variação % no mês.

Essa camada mostra SQL de nível analítico (window functions, CTEs, agregação temporal) sem precisar de ferramenta extra.

## 6. As DAGs

**`bcb_daily`** (agendada, uma vez por dia útil à noite):
1. `extract`: para cada série, busca os últimos dias (janela curta, por exemplo 10 dias, para capturar revisões).
2. `save_raw`: grava o JSON no S3 em `raw/sgs/serie={codigo}/extraido_em={aaaa-mm-dd}/{janela}.json`.
3. `load_staging`: lê do S3, valida com Pydantic e faz upsert no PostgreSQL.
4. `quality_checks`: sem datas duplicadas, sem nulos, valores dentro de faixas plausíveis, última data não muito antiga.
5. `refresh_marts`: atualiza o que for materializado (se houver).

**`bcb_backfill`** (manual, com parâmetros de série e período):
- Gera as janelas de até 10 anos e reaproveita as mesmas tasks. Usa dynamic task mapping (`.expand()`), conceito valorizado em entrevista.

Princípios: **idempotência** (rodar duas vezes dá o mesmo resultado), **retries** com espera, tasks pequenas e testáveis com a lógica em módulos Python fora da pasta `dags/`.

## 7. Estrutura do repositório

```
radar-macro/
├── dags/                  # só a definição das DAGs, finas
├── src/radar_macro/       # lógica testável: cliente BCB, janelas, parser, loader, checks
├── sql/
│   ├── migrations/        # 001_schemas.sql, 002_staging.sql ...
│   └── marts/             # uma view por arquivo
├── tests/
│   ├── unit/              # parser, janelas, validação (fixtures com JSON real)
│   ├── integration/       # loader contra Postgres em Docker
│   └── dags/              # DagBag sem erros de importação
├── infra/terraform/       # S3, RDS, SG, IAM, budget
├── powerbi/               # .pbix e prints
├── docs/
│   ├── arquitetura.png
│   └── decisoes.md        # registro curto de decisões técnicas
├── docker-compose.yaml
├── .env.example
├── .github/workflows/ci.yml
└── README.md
```

## 8. AWS: conta, free tier e custos

### Como funciona hoje (contas criadas depois de 15/07/2025)

- Na criação da conta você escolhe **plano gratuito** ou **plano pago**. Os dois começam com **US$ 100 em créditos** e dá para ganhar mais **US$ 20 por atividade** (até US$ 200 no total) em cinco atividades: criar um orçamento no AWS Budgets, lançar e encerrar uma EC2, configurar um RDS, criar uma Lambda com URL e testar um prompt no Bedrock. **As atividades de Budgets, RDS e EC2 encaixam direto neste projeto.**
- O **plano gratuito expira em 6 meses ou quando os créditos acabam**, o que vier primeiro. Depois disso há 90 dias para migrar para o plano pago e reabrir a conta, senão a conta é encerrada. **Planeje terminar o projeto dentro desses 6 meses** e baixar tudo o que importa (dados, prints) antes.
- O plano gratuito bloqueia alguns serviços "de empresa" (Reserved Instances, Savings Plans, planos de suporte), nada que este projeto use.
- RDS no plano gratuito: classes **db.t3.micro e db.t4g.micro**, PostgreSQL incluído.

Fontes: [anúncio da AWS (jul/2025)](https://aws.amazon.com/about-aws/whats-new/2025/07/aws-free-tier-credits-month-free-plan), [blog da AWS sobre o novo free tier](https://aws.amazon.com/blogs/aws/aws-free-tier-update-new-customers-can-get-started-and-explore-aws-with-up-to-200-in-credits), [RDS free tier](https://aws.amazon.com/rds/free), [preços do MWAA](https://aws.amazon.com/managed-workflows-for-apache-airflow/pricing/).

### Regras de custo do projeto

1. **Primeiro dia:** MFA na root, usuário IAM administrador para mim (sem usar root), orçamento de **US$ 5/mês** com alerta por e-mail em 50%, 80% e 100%.
2. **Região:** `us-east-1` (mais barata). Latência não importa para um pipeline diário.
3. **RDS:** db.t4g.micro, Single-AZ, 20 GB gp3, backup automático com retenção mínima, sem Performance Insights pago, `skip_final_snapshot = true` (o dado é reconstruível do S3).
4. **IP público:** a AWS cobra por endereço IPv4 público (cerca de US$ 0,005/h). Um RDS acessível da minha máquina usa um. É pouco e os créditos cobrem, mas é mais um motivo para destruir quando não estiver usando.
5. **RDS parado volta sozinho:** uma instância RDS "parada" é religada automaticamente pela AWS depois de 7 dias. Por isso o padrão é `terraform destroy`, não "stop".
6. **S3:** bucket privado (block public access ligado), sem versionamento, regra de lifecycle opcional. O volume é de kilobytes a poucos megabytes.
7. **Nada de:** NAT Gateway, Secrets Manager (US$ 0,40/segredo/mês; usar `.env` local ou SSM Parameter Store padrão), MWAA, Multi-AZ, Load Balancer.
8. **Rotina:** `terraform apply` no começo da sessão de nuvem, `terraform destroy` no fim. O S3 pode ficar (custo desprezível); se quiser zerar tudo, destrua também.
9. Conferir o **Billing / Cost Explorer** uma vez por semana e anotar o custo real no `docs/decisoes.md` (isso vira um bom dado para o README).

### Segurança

- Usuário IAM só para o pipeline, com política mínima: `s3:PutObject/GetObject/ListBucket` no bucket do projeto. As credenciais vão no `.env`, que não entra no Git.
- Security group do RDS liberando a porta 5432 **só para o meu IP** (variável do Terraform).
- `sslmode=require` na conexão com o RDS.
- `.gitignore` com `.env`, `*.tfstate*`, `.terraform/`, `terraform.tfvars`.

## 9. Testes e CI

**Testes (pytest):**
- Unitários: geração de janelas de 10 anos (bordas, ano bissexto, período curto), parser da resposta (com JSON real salvo como fixture), conversão de tipos, checks de qualidade.
- Cliente HTTP: com respostas simuladas (`respx` ou `httpx.MockTransport`) para sucesso, 429, 500 e timeout.
- Integração: loader contra um PostgreSQL em Docker (serviço do GitHub Actions ou `testcontainers`), provando que rodar duas vezes não duplica.
- DAGs: `DagBag` carrega sem erros de importação e cada DAG tem as tasks esperadas.
- SQL: um teste por view com dados pequenos e resultado esperado calculado à mão.

**CI (GitHub Actions, a cada push e PR):** `ruff check`, `ruff format --check`, pytest (com serviço Postgres), teste das DAGs, `terraform fmt -check` e `terraform validate` (sem credenciais). **Não há deploy pelo CI**: nada de chaves da AWS no GitHub. Se quiser, um marco opcional configura OIDC entre GitHub e AWS, que é o jeito certo de fazer isso.

## 10. README (o que o recrutador precisa ver em 30 segundos)

1. Uma frase do que é + diagrama de arquitetura.
2. Print do dashboard do Power BI e print do grid da DAG verde no Airflow.
3. Stack em badges.
4. "Como rodar" em poucos comandos (local sem AWS, e com AWS via Terraform).
5. Decisões técnicas e trade-offs (por que Airflow local e não MWAA, por que S3 como fonte da verdade, janelas de 10 anos, upsert).
6. Testes e CI (badge do Actions verde).
7. Custos reais medidos na AWS e como o projeto evita gastos.
8. Limitações e próximos passos, com honestidade.

## 11. Cruzamento com o Open Finance Dashboard (opcional)

O Open Finance Dashboard já compara rentabilidade com CDI e IPCA chamando o SGS diretamente. O cruzamento possível é: a camada `marts` deste projeto vira a fonte de CDI/IPCA, e um view ou notebook compara a carteira **de demonstração** do Open Finance com Selic e CDI reais. Regras: usar só os dados sintéticos de demo, nunca os dados reais, e não alterar o código do Open Finance só para isso. Fica como último marco opcional.

## 12. Como explicar o projeto em entrevista (rascunho)

"Construí um pipeline que coleta indicadores do Banco Central todo dia útil. O Airflow orquestra a extração da API, que tem limite de 10 anos por consulta, então a carga histórica é quebrada em janelas com dynamic task mapping. O JSON bruto vai para o S3, que é a fonte da verdade, e a carga no PostgreSQL do RDS é idempotente com upsert por série e data, porque o BCB pode revisar valores. Depois de checks de qualidade, views em SQL calculam juro real, CDI acumulado e decisões do Copom, que alimentam um dashboard no Power BI. A infraestrutura é toda em Terraform e eu destruo tudo depois de usar, o que manteve o custo em [valor medido]. O Airflow roda em Docker local porque o MWAA custaria centenas de dólares por mês para um projeto desse tamanho."

Só usar essa fala quando cada parte estiver realmente implementada.
