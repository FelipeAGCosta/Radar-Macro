# Registro de decisões

Cada decisão técnica relevante ganha uma entrada curta aqui, no mesmo PR da mudança. Decisão revista não é apagada: entra uma nova entrada dizendo qual ela substitui.

Modelo:

```
## NNN — Título (AAAA-MM-DD)

- Contexto: o problema ou a restrição.
- Decisão: o que foi escolhido.
- Alternativas: o que foi considerado e por que ficou de fora.
- Consequência: o que muda daqui para frente, inclusive o lado ruim.
```

## 001 — Custo zero na AWS (2026-12-10)

- Contexto: é um projeto de estudo, com volume pequeno, e não deve gerar conta no fim do mês.
- Decisão: usar só recursos cobertos pelo free tier. Ficam vetados NAT Gateway e Multi-AZ, que são cobrados por hora desde o primeiro minuto.
- Alternativas: aceitar um custo mensal baixo. Descartado porque o objetivo é aprender o fluxo, e nenhum dos recursos pagos é necessário para isso.
- Consequência: a rede terá de funcionar sem NAT e o banco fica em uma única zona, sem réplica. Os limites do free tier dependem da conta, então precisam ser conferidos no console de Billing antes de criar o primeiro recurso.

## 002 — Airflow local em Docker (2026-12-10)

- Contexto: o pipeline precisa de um orquestrador para agendar e encadear as etapas.
- Decisão: rodar o Airflow na própria máquina, em contêineres Docker.
- Alternativas: MWAA, o Airflow gerenciado da AWS. Descartado porque cobra por hora de ambiente ligado e não tem free tier.
- Consequência: o pipeline só roda com a máquina ligada e o Docker em execução. Para o volume e o objetivo do projeto, isso basta.

## 003 — Segredos em `.env` local (2026-12-10)

- Contexto: o projeto vai precisar de credenciais da AWS e da senha do banco.
- Decisão: guardar os valores em um arquivo `.env` local, ignorado pelo Git. O repositório leva só o `.env.example`, com os nomes das variáveis.
- Alternativas: AWS Secrets Manager. Descartado porque cobra por segredo armazenado.
- Consequência: não há rotação automática nem cofre central; quem clonar o repositório cria o próprio `.env`. O `.gitignore` também bloqueia estado e variáveis do Terraform (`*.tfstate*`, `*.tfvars`) e arquivos de chave.

## 004 — Pastas separadas por tipo de artefato (2026-12-10)

- Contexto: o repositório vai misturar Python, SQL, Terraform e DAGs.
- Decisão: uma pasta na raiz para cada tipo: `dags/`, `src/`, `tests/`, `infra/` e `sql/`.
- Alternativas: tudo dentro de um pacote Python único. Descartado porque Terraform e SQL não são código Python, e o Airflow espera encontrar as DAGs em uma pasta própria.
- Consequência: cada ferramenta aponta para a sua pasta. A organização interna de `src/` fica para quando houver código.

## 005 — Mudanças por branch e PR com squash (2026-12-10)

- Contexto: o histórico da `main` faz parte do portfólio e precisa ser fácil de ler.
- Decisão: toda mudança relevante sai de uma branch (`feat/`, `fix/`, `docs/` ou `chore/`), com commits no padrão Conventional Commits, e entra na `main` por PR com squash.
- Alternativas: commitar direto na `main`. Descartado porque mistura etapas e não deixa registro do que cada entrega continha.
- Consequência: a `main` fica com um commit por PR. Os commits intermediários continuam visíveis na página do PR.

## 006 — Python 3.12 em venv (2026-12-10)

- Contexto: o projeto precisa de uma versão de Python fixa, igual na máquina e no CI, e a versão do Airflow prevista pede 3.11 ou mais nova.
- Decisão: Python 3.12 em um ambiente virtual `.venv`, com as dependências declaradas no `pyproject.toml`.
- Alternativas: `uv`, que é mais rápido e gera arquivo de lock. Ficou de fora por ser mais uma ferramenta para instalar e aprender; o `venv` já vem com o Python.
- Consequência: sem arquivo de lock, duas instalações em datas diferentes podem pegar versões diferentes das dependências. Se isso causar problema, a decisão é revista.

## 007 — Pacote em `src/`, ruff, pytest e CI desde o início (2026-12-10)

- Contexto: a lógica do pipeline precisa ser testável fora do Airflow, e erro de estilo ou de teste deve aparecer antes do merge.
- Decisão: o código fica no pacote `radar_macro`, dentro de `src/`, instalado em modo editável. O ruff faz o lint, o pytest roda os testes, e o GitHub Actions executa os dois em todo PR e em todo push na `main`.
- Alternativas: módulos soltos na raiz, descartado porque os testes importariam a pasta e não o pacote instalado, o que esconde erro de empacotamento. flake8 com isort, descartado porque o ruff cobre os dois em uma ferramenta só.
- Consequência: é preciso rodar `pip install -e ".[dev]"` antes dos testes. O CI não tem credencial da AWS, então nada que dependa da nuvem roda nele.

## 008 — Fixtures com respostas reais da API SGS (2026-12-10)

- Contexto: os testes do extrator precisam de exemplos da resposta da API, e o formato descrito na documentação ainda não tinha sido conferido na prática.
- Decisão: chamar a API de verdade uma vez para as séries 11, 12, 433 e 1, gravar as respostas pequenas em `tests/fixtures/` sem editar e fazer os testes lerem esses arquivos. As respostas de erro (período sem valores, série inexistente, janela acima de 10 anos) também foram gravadas.
- Alternativas: escrever os exemplos à mão, descartado porque o teste passaria a conferir o que se imagina da API e não o que ela devolve. Chamar a API dentro dos testes, descartado porque o CI falharia sempre que o BCB estivesse lento ou fora do ar.
- Consequência: os testes rodam sem rede e dão sempre o mesmo resultado. Em troca, não percebem se o BCB mudar o formato; para isso é preciso regravar os arquivos. O que as chamadas mostraram está em `tests/fixtures/README.md`.

## 009 — Janelas de 10 anos, seguidas e sem sobreposição (2026-12-10)

- Contexto: a API SGS recusa, com erro 406, consultas de séries diárias que passem de 10 anos. A carga histórica do CDI cobre mais de 25 anos.
- Decisão: a função `gerar_janelas` divide o período em janelas seguidas, com as duas pontas incluídas. Cada janela vai da data inicial até a véspera do mesmo dia dez anos depois (01/01/2010 a 31/12/2019), e a seguinte começa no dia seguinte.
- Alternativas: usar o limite inteiro que a API aceita (01/01/2010 a 01/01/2020), descartado porque deixaria cada consulta encostada em um limite medido por tentativa, sem documentação. Janelas com um dia de sobreposição, descartado porque o mesmo ponto viria duas vezes. Dividir por ano civil, descartado porque faria 27 consultas onde 3 bastam.
- Consequência: um período de 10 anos e um dia vira duas consultas, embora a API aceitasse uma só. A mesma divisão é usada para séries mensais, que não têm o limite: custa algumas consultas a mais e evita uma regra por tipo de série.

## 010 — Ponto da série com Pydantic, `date` e `Decimal` (2026-12-10)

- Contexto: a API SGS devolve data e valor como texto (`"03/11/2026"`, `"0.050788"`). O resto do pipeline precisa de tipos de verdade, e uma resposta fora do formato deve parar a carga em vez de entrar no banco.
- Decisão: o modelo `PontoSerie`, em Pydantic 2, converte a data `dd/MM/aaaa` em `date` e o valor em `Decimal`. A função `ler_pontos` valida o corpo inteiro de uma resposta. Valor que chegue como número de ponto flutuante é recusado.
- Alternativas: `float` para o valor, descartado porque não representa exatamente a maioria das frações decimais, e o erro cresce ao acumular taxas diárias por anos. Converter à mão com `dict` e `strptime`, descartado porque cada erro de formato exigiria um `if` próprio e a mensagem de erro ficaria por minha conta. `dataclass` da biblioteca padrão, descartada porque não valida nem converte os campos.
- Consequência: o Pydantic passa a ser a primeira dependência de execução do projeto. O formato de data aceito é só o brasileiro; data em outro formato é erro, não tentativa de adivinhar. Campos extras que o BCB venha a incluir são ignorados.

## 011 — Cliente da API SGS com httpx e nova tentativa só em falha passageira (2026-12-10)

- Contexto: a API SGS falha de vez em quando sem que o pedido esteja errado. Nas chamadas de conferência, um pedido devolveu 502 e funcionou ao ser repetido. Ela também usa 404 para duas situações diferentes: série inexistente e período sem nenhum valor.
- Decisão: o `ClienteSGS` usa httpx com timeout de 30 segundos e até 4 tentativas. Só repete em 429, em status 5xx e em falha de rede ou timeout, esperando 1, 2 e 4 segundos entre as tentativas (ou o que o cabeçalho `Retry-After` pedir, até 60 segundos). Qualquer outro 4xx vira `ErroSGS` na hora. O 404 com a mensagem "Value(s) not found" é tratado como período sem valores e devolve lista vazia. Uma resposta 200 que não seja uma lista de pontos também vira erro.
- Alternativas: `requests`, descartado porque o httpx já é conhecido e tem o respx para simular respostas nos testes. A biblioteca `tenacity` para as novas tentativas, descartada porque a regra cabe em um laço curto e não justifica mais uma dependência. Repetir em qualquer erro, descartado porque um pedido errado (406 por janela grande demais) continuaria errado nas quatro tentativas. Sortear um desvio na espera (jitter), descartado porque só existe um cliente fazendo um pedido por vez.
- Consequência: uma janela que falha de forma passageira custa no máximo 7 segundos de espera antes de desistir. O período sem valores é reconhecido pelo texto da mensagem do BCB: se o texto mudar, o caso passa a dar erro em vez de devolver lista vazia, o que é o lado seguro. As novas tentativas aparecem no log como aviso.

## 012 — Extrator por linha de comando, um arquivo bruto por janela (2026-12-10)

- Contexto: o extrator precisa rodar sozinho, antes de existir Airflow, e o que ele baixa tem de ficar guardado como veio da API para poder ser recarregado depois.
- Decisão: o módulo `radar_macro.extract` é chamado com `python -m` e recebe série, início, fim e pasta de saída. Cada janela é gravada em um arquivo com o corpo da resposta sem alteração, em `sgs/serie={codigo}/extraido_em={aaaa-mm-dd}/{inicio}_{fim}.json`, o mesmo desenho de pastas previsto para o S3. Janela sem valores grava `[]`. A pasta `data/` fica fora do Git.
- Alternativas: juntar tudo em um arquivo só, descartado porque deixaria de existir a correspondência entre um arquivo e uma resposta da API, e uma falha no meio perderia as janelas já baixadas. Gravar os pontos já convertidos, descartado porque o dado bruto serve justamente para refazer a conversão se a regra mudar. `click` ou `typer` no lugar do `argparse`, descartados porque quatro opções não justificam uma dependência.
- Consequência: rodar o mesmo comando duas vezes no mesmo dia reescreve os mesmos arquivos; em outro dia, cria outra pasta `extraido_em`, o que mantém o histórico de extrações e ocupa mais espaço (cerca de 280 KB para 25 anos de CDI). Se uma janela falhar, as anteriores ficam gravadas e o comando termina com código 1. As janelas são baixadas uma depois da outra, sem paralelismo.

## 013 — PostgreSQL 16 local em Docker, configurado pelas variáveis `PG*` (2026-12-10)

- Contexto: a carga precisa de um banco antes de existir qualquer recurso na AWS, e ele tem de ser igual para quem clonar o repositório.
- Decisão: um serviço `postgres:16` no `docker-compose.yaml`, publicado só em `127.0.0.1`, na porta 5433, com os dados em um volume nomeado. Usuário, senha, banco e porta vêm do `.env`, com os nomes `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` e `PGDATABASE`. O Compose se recusa a subir se faltar usuário, senha ou banco.
- Alternativas: instalar o PostgreSQL direto no Windows, descartado porque cada máquina ficaria com uma versão e uma configuração. SQLite, descartado porque o destino final é PostgreSQL e o `INSERT ... ON CONFLICT` e os tipos se comportam de outro jeito. Nomes próprios para as variáveis (`RADAR_DB_...`), descartados porque os nomes `PG*` já são lidos sozinhos pelo psycopg e pelo `psql`, sem código de configuração. Senha fixa no arquivo do Compose, descartada porque o arquivo é público.
- Consequência: a porta 5433 deixa a 5432 livre para outro PostgreSQL, inclusive o do Airflow mais adiante. O banco só aceita conexão da própria máquina. As variáveis `POSTGRES_*` da imagem só valem na criação do volume: trocar a senha no `.env` depois não muda a senha de um banco que já existe. A etiqueta `postgres:16` acompanha as correções da versão 16, então duas máquinas podem ter versões menores diferentes.

## 014 — Migrações em SQL puro, aplicadas por um script próprio com psycopg 3 (2026-12-10)

- Contexto: os schemas e as tabelas precisam ser criados do mesmo jeito em qualquer banco (o local, o do CI e, mais adiante, o RDS), e é preciso saber o que já foi aplicado em cada um.
- Decisão: arquivos numerados em `sql/migrations/` (`001_schemas.sql`, `002_staging.sql`, `003_series.sql`). O módulo `radar_macro.migrate` aplica, em ordem, os que ainda não constam na tabela `public.schema_migrations`. Cada arquivo roda em uma transação junto com o seu registro. A conexão usa psycopg 3 e as variáveis `PG*`, que o python-dotenv carrega do `.env`.
- Alternativas: Alembic, descartado porque é feito para acompanhar modelos do SQLAlchemy, que o projeto não usa, e esconderia o SQL atrás de Python. Flyway, descartado porque exige Java. Um único arquivo `schema.sql` recriado do zero, descartado porque apagaria os dados a cada mudança. `CREATE ... IF NOT EXISTS` em tudo, sem registro, descartado porque não cobre alteração de tabela já existente.
- Consequência: não há migração de volta (down); desfazer uma mudança é escrever uma migração nova. O script não confere se um arquivo já aplicado foi editado depois, então a regra é não editar. Duas execuções ao mesmo tempo podem disputar a mesma migração; como só uma pessoa roda o comando, não há trava. `staging.valor_serie.valor` é `numeric` sem escala fixa, porque o número de casas decimais muda de uma série para outra. A coluna `periodicidade` só aceita `diária` ou `mensal`.

## 015 — Carga por upsert, em lote e em uma transação (2026-12-10)

- Contexto: a carga vai rodar muitas vezes sobre os mesmos arquivos, e o BCB pode revisar um valor já publicado. Rodar de novo não pode duplicar linhas nem deixar o banco pela metade.
- Decisão: o módulo `radar_macro.load` lê todos os JSONs de `data/raw/`, valida com o `PontoSerie` e grava com `INSERT ... ON CONFLICT (serie_codigo, data) DO UPDATE`, em um único lote (`executemany`) dentro de uma transação. A atualização só acontece quando o valor é diferente do que está no banco. Quando a mesma data aparece em mais de uma extração, vale a da pasta `extraido_em` mais nova.
- Alternativas: apagar tudo e inserir de novo, descartado porque o banco ficaria vazio durante a carga e toda linha mudaria a cada execução. `INSERT` simples, descartado porque a segunda execução falharia na chave primária. `ON CONFLICT DO NOTHING`, descartado porque ignoraria os valores revisados. Atualizar sempre, sem comparar o valor, descartado porque a coluna `carregado_em` mudaria em todas as linhas e duas cargas seguidas não deixariam o banco igual. `COPY` para uma tabela temporária, descartado porque o volume (milhares de linhas) não justifica o passo a mais.
- Consequência: `carregado_em` passa a significar "quando este valor entrou ou mudou pela última vez". A carga relê todos os arquivos a cada execução, o que é barato neste volume e deixaria de ser com muitas extrações acumuladas. Um ponto que o BCB remova de uma série continua no banco, porque a carga não apaga nada. O valor antigo de uma linha revisada não fica guardado no banco, só nos arquivos brutos.

## 016 — Checks de qualidade em Python, com faixas medidas no histórico (2026-12-10)

- Contexto: um dado pode passar pela validação de formato e ainda estar errado: uma taxa anual no lugar da diária, uma série que parou de ser atualizada. Isso precisa ser percebido logo depois da carga, e por um comando que um orquestrador consiga interpretar.
- Decisão: o módulo `radar_macro.quality` lê `staging.valor_serie` e roda quatro checks escritos como funções puras: duplicatas, nulos, faixa plausível por série e última data recente. Cada problema vira uma linha de erro com a série e o primeiro ponto afetado. O comando sai com 0 sem problemas, 1 com algum problema e 2 quando não conseguiu conferir. As faixas foram medidas no histórico completo da API em 10/12/2026 e valem para pontos de 1995 em diante: 0,001 a 0,5 para as séries 11 e 12, -2 a 5 para a 433 e 0,5 a 15 para a 1. O atraso máximo é de 10 dias corridos nas séries diárias e 75 nas mensais.
- Alternativas: escrever os checks em SQL, descartado porque funções em Python são testadas sem banco e o volume cabe na memória com folga. Great Expectations ou Soda, descartados por serem ferramentas grandes para quatro regras. Guardar as faixas em colunas de `staging.serie`, descartado para não abrir uma migração a cada ajuste de faixa. Uma faixa única para todo o histórico, descartada porque antes de 1995 os valores tinham outra ordem de grandeza (dólar a 71.153 em 1993, IPCA de 82,39% em março de 1990) e a faixa teria de ser tão larga que não reprovaria nada.
- Consequência: os checks de duplicatas e de nulos não têm como reprovar hoje, porque a chave primária e o `NOT NULL` da tabela já impedem os dois casos; eles ficam como segunda camada, para o caso de a tabela mudar. Pontos anteriores a 1995 não passam pelo check de faixa. As faixas são fixas no código: um valor real fora delas (o dólar acima de 15, por exemplo) reprova até a faixa ser ajustada. O limite de 10 dias foi escolhido com folga sobre o maior intervalo entre dois pontos diários desde 2000, que é de 5 dias. Uma série nova precisa de faixa definida, ou o check reprova.

## 017 — Testes de integração em banco temporário, com PostgreSQL de serviço no CI (2026-12-10)

- Contexto: migrações, upsert e transação só podem ser conferidos contra um PostgreSQL de verdade. Esses testes não podem depender do que já está no banco de quem os roda, nem alterar esses dados.
- Decisão: os testes de `tests/integration/` criam um banco com nome sorteado (`radar_teste_...`), aplicam as migrações nele e o apagam no fim. O banco de `PGDATABASE` só serve de porta de entrada para criar o temporário. No GitHub Actions, o job ganhou um contêiner de serviço `postgres:16` que aceita conexão sem senha (`POSTGRES_HOST_AUTH_METHOD: trust`). Sem banco disponível, os testes são pulados na máquina local e reprovam no CI.
- Alternativas: `testcontainers`, descartado porque sobe um contêiner por conta própria e seria mais uma dependência, quando o Compose local e o serviço do CI já entregam o banco. Simular o banco com mocks, descartado porque o que se quer conferir é o comportamento do próprio PostgreSQL no `ON CONFLICT`. Rodar os testes no banco de trabalho dentro de uma transação desfeita no fim, descartado porque o código testado abre e confirma as próprias transações. Senha fixa no arquivo do CI, descartada para não deixar senha escrita em repositório público, mesmo sendo de um banco descartável.
- Consequência: o usuário do banco precisa ter permissão para criar bancos, o que vale para o usuário criado pelo Compose. Se um teste for interrompido à força, o banco temporário pode sobrar e precisa ser apagado à mão. O modo sem senha só é aceitável porque o banco do CI nasce vazio e some ao fim do job. No Windows, o `.env` deve usar `PGHOST=127.0.0.1`: com `localhost`, cada conexão tenta primeiro o IPv6, onde o banco não está publicado, e leva cerca de 2 segundos (medido: 61 segundos para os 17 testes com `localhost`, menos de 2 com `127.0.0.1`).

## 018 — Airflow 3.4.0 no Compose, com LocalExecutor e imagem estendida (2026-12-10)

- Contexto: a decisão 002 pôs o Airflow na própria máquina, em Docker. Faltava definir a versão, quais serviços sobem e como o código do projeto chega aos contêineres. A versão estável conferida no site oficial e no PyPI em 2026-12-10 é a 3.4.0, de 06/11/2026. O Docker Desktop tinha 7,76 GiB de memória nessa data.
- Decisão: os serviços vêm do `docker-compose.yaml` oficial da 3.4.0, adaptados dentro do mesmo arquivo do banco do Marco 2. O executor é o LocalExecutor, em que o scheduler roda as tasks em processos filhos; saíram o Redis, o worker Celery e o Flower. Os metadados do Airflow ficam em um PostgreSQL próprio (`airflow-db`), sem porta publicada. A imagem é a `apache/airflow:3.4.0-python3.12`, estendida por um `Dockerfile` que instala o pacote `radar_macro` em modo editável, sob as constraints oficiais do Airflow. As pastas `dags/` e `src/` são montadas somente para leitura, e os logs ficam em um volume nomeado. A interface é publicada só em `127.0.0.1`. Senhas e segredos vêm do `.env`, e o Compose se recusa a subir sem eles. Os serviços têm `restart: unless-stopped`.
- Alternativas: CeleryExecutor, o padrão do arquivo oficial, descartado porque existe para distribuir tasks entre várias máquinas, e aqui há uma só. Guardar os metadados no mesmo servidor do banco do projeto, descartado porque no Marco 4 esse banco vai para o RDS e os metadados continuam locais. Instalar o pacote a cada subida com `_PIP_ADDITIONAL_REQUIREMENTS`, descartado porque o próprio arquivo oficial desaconselha: repete a instalação toda vez que um contêiner inicia. Só apontar o `PYTHONPATH` para `src/`, sem instalar, descartado porque as dependências do pacote ficariam fora da imagem por acaso, e não por declaração. Manter as senhas padrão do arquivo oficial (`airflow`/`airflow` e um segredo JWT fixo), descartado para não deixar senha escrita em repositório público. Tirar também o triggerer, descartado: ele ocupa 246 MiB (medido), mas sem ele o endpoint de saúde do Airflow passa a acusar um componente parado.
- Consequência: são seis contêineres ligados e cerca de 1,3 GiB de memória com o Airflow parado (medido em 2026-12-10). O `.env` ganhou quatro variáveis obrigatórias, e sem elas nem o banco do projeto sobe pelo Compose. A senha do banco de metadados entra em uma URL e por isso só pode ter letras e números. A versão do Airflow está escrita em dois lugares, o `Dockerfile` e a tag da imagem no Compose, e os dois mudam juntos. Mudar dependências no `pyproject.toml` exige reconstruir a imagem. Os contêineres voltam sozinhos quando o Docker Desktop abre, o que mantém o agendamento sem intervenção, mas ocupa memória mesmo sem uso. O serviço `postgres` recebeu a mesma política de reinício, para o banco estar no ar quando uma DAG agendada rodar: o contêiner é recriado no próximo `up`, e os dados continuam no volume.

## 019 — Conexão e variável do Airflow por variável de ambiente (2026-12-10)

- Contexto: as DAGs precisam alcançar o banco do projeto e saber em que pasta gravar o dado bruto. Endereço, senha e pasta não podem ficar no código das DAGs.
- Decisão: usar o mecanismo do próprio Airflow, que lê `AIRFLOW_CONN_<id>` como uma conexão e `AIRFLOW_VAR_<nome>` como uma variável. A conexão `radar_postgres` é escrita em JSON no Compose, com usuário, senha e banco vindos das variáveis `PG*` que o `.env` já tem, e com o endereço `postgres:5432`, o do serviço dentro da rede do Compose. A variável `radar_raw_dir` aponta para `/opt/airflow/data/raw`, e a pasta `data/` do projeto passou a ser montada nos contêineres, com escrita.
- Alternativas: criar a conexão pela interface ou pelo comando `airflow connections add`, descartado porque ela ficaria guardada no banco de metadados, sumiria ao recriar o volume e seria um passo manual a mais. Pedir no `.env` uma linha com a conexão inteira, descartado porque repetiria a senha do banco em dois lugares do mesmo arquivo. Escrever a conexão como URL, descartado porque uma senha com `@`, `:` ou `/` quebra a URL; o JSON só quebra com aspas duplas e barra invertida. Entregar as variáveis `PG*` direto aos contêineres e deixar o código se conectar como já faz na linha de comando, descartado porque as DAGs ficariam presas a um banco fixo, sem passar pelo cadastro de conexões do Airflow.
- Consequência: nenhuma linha nova no `.env`. Conexão e variável definidas por variável de ambiente não aparecem nas telas da interface, só valem na execução. A senha do banco não pode ter aspas duplas nem barra invertida. Endereço e porta do banco ficam no Compose: apontar as DAGs para outro banco é mudar esse arquivo. O que as DAGs gravarem em `data/` aparece na máquina, no mesmo lugar usado pelo extrator de linha de comando. A escrita em `data/` foi conferida no Windows com Docker Desktop; em Linux, o usuário do contêiner (uid 50000) precisaria de permissão na pasta.

## 020 — `bcb_daily`: quatro tasks em fila, janela de 60 dias e dia de referência vindo da execução (2026-12-10)

- Contexto: extração, carga e checks já existiam como comandos manuais. Faltava o Airflow rodar isso todo dia útil, podendo repetir uma execução sem mudar o resultado.
- Decisão: uma DAG com a TaskFlow API (tasks escritas como funções Python) e quatro tasks em fila. `extract` busca as quatro séries e devolve o JSON de cada uma pelo XCom, o mecanismo do Airflow para passar valores pequenos entre tasks. `save_raw` grava os arquivos, `load_staging` carrega só os arquivos daquela execução e `quality_checks` confere as quatro séries. A janela é de 60 dias terminando no dia de referência, que é o `logical_date` da execução ou, quando ele não existe, o `run_after`. Agenda `0 20 * * 1-5` no fuso de Brasília, sem catchup e com uma execução por vez. Cada task tem 3 retries com 5 minutos de espera; erro que não muda com nova tentativa (check reprovado, arquivo fora do formato, série sem cadastro) falha de uma vez. As tasks que a DAG da carga histórica também vai usar ficam em `dags/bcb_tasks.py`. A lógica continua no pacote: a DAG só chama as funções dos Marcos 1 e 2.
- Alternativas: janela de 10 dias, o exemplo do documento de arquitetura, descartada pelo IPCA. A API devolve o ponto mensal de cada mês que a janela toca (medido em 2026-12-10: a janela de 20 a 25/10 devolveu o ponto de 01/10), e nessa data o IPCA de novembro ainda não tinha sido publicado; depois do dia 10, uma janela de 10 dias já não toca o mês anterior. Uma janela por periodicidade, descartada porque 60 dias das quatro séries somam 123 pontos e cerca de 5 KB. Uma task por série com dynamic task mapping, deixada para a carga histórica, em que o número de janelas varia; aqui quatro tasks em fila são mais fáceis de ler. `extract` gravar o arquivo direto, sem XCom, descartado porque juntaria duas tasks que o roteiro quer separadas, para o `save_raw` poder trocar de destino no Marco 4. Usar a data do relógio, descartado porque reprocessar uma execução antiga buscaria outro período e gravaria em outra pasta. Ligar o catchup, descartado porque cada execução já refaz 60 dias: rodar os dias perdidos um a um repetiria o mesmo trabalho.
- Consequência: o JSON bruto passa pelo banco de metadados do Airflow, o que serve para este volume e não para respostas grandes. Mais de 60 dias com a máquina desligada deixam um buraco que só a carga histórica fecha. Erro definitivo da API também gasta os 3 retries, porque o cliente não o distingue de falha passageira. Uma execução disparada à mão pode vir sem `logical_date` no Airflow 3.4.0 (medido), por isso o `run_after` entra como reserva. `dags/bcb_tasks.py` é importado pelas DAGs por estar na mesma pasta; fora do Airflow, a pasta `dags/` precisa estar no caminho de busca do Python. No pacote, `conectar()` passou a aceitar parâmetros de conexão, e a gravação do bruto virou a função `salvar_bruto`, usada pelo extrator e pela DAG: com isso, uma extração que falha na primeira janela não deixa mais uma pasta vazia.

## 021 — `bcb_backfill`: uma execução por série e uma task de extração por janela (2026-12-10)

- Contexto: a carga histórica vai de 1980 até hoje, e a API aceita no máximo 10 anos por pedido (decisão 009). Quantas janelas existem depende do período pedido, então a DAG não pode ter um número fixo de tasks.
- Decisão: uma DAG sem agendamento, com os parâmetros `serie`, `inicio` e `fim`, validados pelo Airflow no disparo (série dentro da lista do projeto, datas no formato `aaaa-mm-dd`). A task `plan_windows` devolve as janelas com a mesma função `gerar_janelas` do extrator, e `extract.expand(...)` cria uma task por janela durante a execução: é o dynamic task mapping. `save_raw`, `load_staging` e `quality_checks` são as mesmas tasks da `bcb_daily`. Para isso, `quality_checks` passou a conferir as séries dos arquivos da execução, em vez de uma lista fixa. A DAG roda uma execução por vez, com no máximo duas tasks ao mesmo tempo.
- Alternativas: um laço dentro de uma única task, como faz o comando `extract`, descartado porque a falha de uma janela obrigaria a refazer todas e a interface não mostraria qual falhou; com o mapping, cada janela tem os próprios retries. Uma execução só para as quatro séries, descartada porque o problema de uma série seguraria as outras. O comando `airflow backfill` sobre a `bcb_daily`, que cria uma execução para cada dia passado, descartado porque seriam mais de dez mil execuções, cada uma refazendo 60 dias. Mapear também o `save_raw`, descartado porque gravar um arquivo local não falha por janela, e com uma task só ela continua igual à da `bcb_daily`. Rodar sem limite de concorrência, descartado porque disparar as quatro séries em seguida abriria 20 pedidos simultâneos na API.
- Consequência: o histórico completo pede quatro disparos manuais. Medido em 2026-12-10, com a API real: 20 janelas, 31.452 linhas nas quatro séries e cerca de 20 segundos por série; repetir a série 12 terminou com 0 linhas alteradas e o mesmo resumo md5 do banco. Uma janela de 10 anos de série diária tem cerca de 100 KB, e passa inteira pelo XCom: é o limite prático desse desenho. O check de última data olha a série inteira no banco, então carregar só um trecho antigo de uma série sem dados recentes termina em vermelho. A lista de séries aceitas está no código (`SERIES`, em `dags/bcb_tasks.py`) e repete o cadastro de `staging.serie`: série nova muda os dois lugares.

## 022 — Tolerância de 60 segundos no relógio dos tokens do Airflow (2026-12-10)

- Contexto: no Airflow 3, cada task fala com o api-server usando um token assinado, que traz o instante em que foi emitido. Em uma execução de verificação, uma task falhou com `Invalid auth token`; no log do api-server, o motivo era `ImmatureSignatureError: The token is not yet valid (iat)`. Os carimbos de tempo do próprio Docker mostram o relógio indo de 23:24:04 para 23:23:51 naquele instante: a máquina virtual do Docker Desktop (WSL2) teve o relógio corrigido 13 segundos para trás, e o token passou a parecer emitido no futuro. Na mesma hora, o relógio dos contêineres estava 16 segundos adiantado em relação ao do Windows.
- Decisão: subir a tolerância de relógio na validação dos tokens (`AIRFLOW__API_AUTH__JWT_LEEWAY`) do padrão de 10 para 60 segundos.
- Alternativas: deixar como está e contar com os retries, descartado porque a task só volta depois de 5 minutos e a execução fica com uma tentativa falha sem relação com os dados. Mexer na sincronização de relógio do WSL2, descartado porque é configuração da máquina, fora do repositório, e não valeria para outra pessoa que clonasse o projeto.
- Consequência: um token vencido continua aceito por até 60 segundos a mais, o que é aceitável em uma interface publicada só em `127.0.0.1`. Saltos maiores que 60 segundos ainda derrubam a tentativa, e aí os retries resolvem. O efeito não foi reproduzido de propósito, porque isso exigiria mexer no relógio da máquina virtual: depois do ajuste, as cinco execuções seguintes passaram na primeira tentativa, o que é compatível com a correção, mas não é prova dela.

## 023 — Teste de carregamento das DAGs no CI, com o Airflow instalado por pip (2026-12-10)

- Contexto: um import errado ou uma dependência montada fora de ordem em uma DAG só aparece quando o Airflow lê o arquivo. Sem teste, o erro só seria visto na interface, depois do merge.
- Decisão: os testes de `tests/dags/` usam o `DagBag`, a classe com que o Airflow lê a pasta de DAGs, e conferem que não há erro de importação e que as duas DAGs têm as tasks, as dependências, o agendamento, os parâmetros e os retries esperados. O Airflow entra como dependência opcional (`airflow`, na versão 3.4.0) e é instalado no CI com as constraints oficiais, as mesmas da imagem Docker. Sem Airflow instalado, os testes são pulados na máquina local e reprovam no CI.
- Alternativas: um job que constrói a imagem Docker e roda o teste dentro dela, descartado por ora porque baixa a imagem do Airflow a cada execução, embora tivesse a vantagem de testar também o `Dockerfile`. Pôr o Airflow na lista `dev`, descartado porque toda instalação de desenvolvimento passaria a trazê-lo, e ele não tem suporte ao Windows fora do Docker. Executar as DAGs de verdade no CI, descartado porque pediria banco de metadados, api-server e acesso à API do Banco Central; a execução real foi conferida à mão em cada PR do marco.
- Consequência: o teste lê as DAGs, mas não roda as tasks: um erro dentro de uma task, como o nome de uma conexão escrito errado, passa por ele. O `Dockerfile` não é construído no CI. A versão do Airflow agora está em quatro lugares (`Dockerfile`, Compose, `pyproject.toml` e CI), que mudam juntos. O job do CI foi de cerca de 30 para 51 segundos (medido). No Windows, quem quiser rodar esses testes precisa fazê-lo dentro de um contêiner.
