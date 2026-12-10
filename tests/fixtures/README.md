# Fixtures da API SGS

Respostas reais da API SGS do Banco Central, gravadas em 10/12/2026 sem nenhuma edição. Os testes leem estes arquivos em vez de chamar a API.

Endereço consultado:

```
https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json&dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa
```

## Respostas com dados

| Arquivo | Série | Período pedido | Pontos |
|---|---|---|---|
| `sgs_11_2026-11.json` | 11, Selic diária | 01/11/2026 a 30/11/2026 | 19 |
| `sgs_12_2026-11.json` | 12, CDI diário | 01/11/2026 a 30/11/2026 | 19 |
| `sgs_1_2026-11.json` | 1, dólar comercial (venda) | 01/11/2026 a 30/11/2026 | 19 |
| `sgs_433_2026.json` | 433, IPCA mensal | 01/01/2026 a 30/11/2026 | 10 |

O que as respostas mostram:

- O corpo é uma lista de objetos com duas chaves, `data` e `valor`, as duas em texto.
- `data` vem como `dd/MM/aaaa`. Nas séries mensais é sempre o dia 1 do mês de referência.
- `valor` usa ponto como separador decimal, pode ser negativo (IPCA de 08/2026) e o número de casas muda de uma série para outra: 6 na Selic e no CDI, 4 no dólar, 2 no IPCA.
- As séries diárias só têm dias úteis. Em novembro de 2026 faltam os fins de semana e os feriados de 02/11 e 20/11.
- A série mensal só traz meses já publicados: o pedido foi até 30/11, e o último ponto é o de outubro.

## Respostas de erro

| Arquivo | Status | Quando acontece |
|---|---|---|
| `sgs_erro_404_sem_valores.json` | 404 | A série existe, mas não há nenhum valor no período (pedido: série 12, 07/11 a 08/11/2026, um fim de semana) |
| `sgs_erro_404_serie_inexistente.txt` | 404 | O código da série não existe (pedido: série 999999999). O corpo é texto puro, não JSON |
| `sgs_erro_406_janela_maior_que_10_anos.json` | 406 | O período passa de 10 anos em série diária (pedido: série 12, 01/01/2010 a 02/01/2020) |

O limite de 10 anos, medido com a série 12:

| Período | Resultado |
|---|---|
| 01/01/2010 a 01/01/2020 | 200 |
| 01/01/2010 a 02/01/2020 | 406 |
| 29/02/2016 a 28/02/2026 | 200 |
| 29/02/2016 a 01/03/2026 | 406 |
| 28/02/2014 a 29/02/2024 | 406 |

Ou seja: a data final pode ser, no máximo, o mesmo dia e mês dez anos depois da data inicial. Quando a inicial é 29/02, o máximo é 28/02.

Outras observações da mesma sessão, sem arquivo gravado:

- A série 433 (mensal) respondeu 200 para um período de 30 anos. O limite de 10 anos vale para as séries diárias.
- Data inicial depois da final devolve 400.
- Um pedido de 10 anos da série 12 devolveu 502 com uma página HTML e funcionou ao ser repetido logo depois. Falhas passageiras acontecem de verdade.

## Códigos e unidades

| Série | Nome no catálogo do BCB | Unidade | Conferido em |
|---|---|---|---|
| 11 | Taxa de juros - Selic | Percentual ao dia | Catálogo de dados abertos (`dadosabertos.bcb.gov.br`) |
| 1 | Taxa de câmbio - Livre - Dólar americano (venda) - diário | Reais por dólar | Catálogo de dados abertos |
| 12 | CDI | Percentual ao dia | Não aparece no catálogo. Unidade deduzida dos valores, iguais aos da Selic diária no período |
| 433 | IPCA | Percentual no mês | Não aparece no catálogo. Unidade deduzida dos valores |

## Como regravar

```
curl -o tests/fixtures/sgs_12_2026-11.json "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial=01/11/2026&dataFinal=30/11/2026"
```

O BCB pode revisar valores já publicados. Ao regravar um arquivo, confira os testes que citam valores dele.
