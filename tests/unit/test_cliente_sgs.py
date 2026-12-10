from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import respx

from radar_macro.cliente_sgs import ClienteSGS, ErroSGS

FIXTURES = Path(__file__).parents[1] / "fixtures"
URL_CDI = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados"
INICIO = date(2026, 11, 1)
FIM = date(2026, 11, 30)

CDI_DE_NOVEMBRO = (FIXTURES / "sgs_12_2026-11.json").read_bytes()
SEM_VALORES = (FIXTURES / "sgs_erro_404_sem_valores.json").read_bytes()
SERIE_INEXISTENTE = (FIXTURES / "sgs_erro_404_serie_inexistente.txt").read_bytes()
JANELA_GRANDE_DEMAIS = (FIXTURES / "sgs_erro_406_janela_maior_que_10_anos.json").read_bytes()


def resposta_ok() -> httpx.Response:
    return httpx.Response(200, content=CDI_DE_NOVEMBRO)


@pytest.fixture
def esperas():
    return []


@pytest.fixture
def cliente(esperas):
    with ClienteSGS(dormir=esperas.append) as cliente:
        yield cliente


@pytest.fixture
def api():
    with respx.mock(assert_all_called=False) as api:
        yield api


def test_sucesso_devolve_os_pontos_e_o_corpo_original(api, cliente, esperas):
    rota = api.get(URL_CDI).mock(return_value=resposta_ok())

    resposta = cliente.buscar(12, INICIO, FIM)

    assert resposta.corpo == CDI_DE_NOVEMBRO
    assert len(resposta.pontos) == 19
    assert resposta.pontos[0].data == date(2026, 11, 3)
    assert resposta.pontos[0].valor == Decimal("0.050788")
    assert rota.call_count == 1
    assert esperas == []


def test_pedido_leva_as_datas_no_formato_brasileiro(api, cliente):
    rota = api.get(URL_CDI).mock(return_value=resposta_ok())

    cliente.buscar(12, INICIO, FIM)

    assert dict(rota.calls.last.request.url.params) == {
        "formato": "json",
        "dataInicial": "01/11/2026",
        "dataFinal": "30/11/2026",
    }


def test_pedido_sai_com_timeout():
    with respx.mock as api, ClienteSGS(timeout=12.5) as cliente:
        rota = api.get(URL_CDI).mock(return_value=resposta_ok())

        cliente.buscar(12, INICIO, FIM)

    assert rota.calls.last.request.extensions["timeout"] == {
        "connect": 12.5,
        "read": 12.5,
        "write": 12.5,
        "pool": 12.5,
    }


def test_periodo_sem_valores_devolve_lista_vazia(api, cliente, esperas):
    rota = api.get(URL_CDI).mock(return_value=httpx.Response(404, content=SEM_VALORES))

    resposta = cliente.buscar(12, date(2026, 11, 7), date(2026, 11, 8))

    assert resposta.pontos == []
    assert resposta.corpo == b"[]"
    assert rota.call_count == 1
    assert esperas == []


@pytest.mark.parametrize(
    ("status", "corpo", "trecho"),
    [
        (404, SERIE_INEXISTENTE, "A serie nao existe"),
        (406, JANELA_GRANDE_DEMAIS, "10 anos"),
        (400, b'{"erro":"DataFinal deve ser maior ou igual a dataInicial."}', "DataFinal"),
        (403, b"", "HTTP 403"),
    ],
)
def test_erro_do_pedido_falha_na_hora_sem_repetir(api, cliente, esperas, status, corpo, trecho):
    rota = api.get(URL_CDI).mock(return_value=httpx.Response(status, content=corpo))

    with pytest.raises(ErroSGS, match=trecho):
        cliente.buscar(12, INICIO, FIM)

    assert rota.call_count == 1
    assert esperas == []


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_status_passageiro_e_repetido_ate_dar_certo(api, cliente, esperas, status):
    rota = api.get(URL_CDI).mock(side_effect=[httpx.Response(status), resposta_ok()])

    resposta = cliente.buscar(12, INICIO, FIM)

    assert len(resposta.pontos) == 19
    assert rota.call_count == 2
    assert esperas == [1.0]


@pytest.mark.parametrize(
    "falha",
    [
        httpx.ConnectTimeout("sem conexão a tempo"),
        httpx.ReadTimeout("sem resposta a tempo"),
        httpx.ConnectError("conexão recusada"),
        httpx.RemoteProtocolError("servidor fechou a conexão"),
    ],
)
def test_falha_de_rede_e_repetida_ate_dar_certo(api, cliente, esperas, falha):
    rota = api.get(URL_CDI).mock(side_effect=[falha, resposta_ok()])

    resposta = cliente.buscar(12, INICIO, FIM)

    assert len(resposta.pontos) == 19
    assert rota.call_count == 2
    assert esperas == [1.0]


def test_espera_dobra_a_cada_tentativa(api, cliente, esperas):
    rota = api.get(URL_CDI).mock(
        side_effect=[
            httpx.Response(500),
            httpx.ReadTimeout("sem resposta a tempo"),
            httpx.Response(429),
            resposta_ok(),
        ]
    )

    cliente.buscar(12, INICIO, FIM)

    assert rota.call_count == 4
    assert esperas == [1.0, 2.0, 4.0]


def test_desiste_quando_o_erro_passageiro_nao_passa(api, cliente, esperas):
    rota = api.get(URL_CDI).mock(return_value=httpx.Response(503))

    with pytest.raises(ErroSGS, match="HTTP 503 depois de 4 tentativas"):
        cliente.buscar(12, INICIO, FIM)

    assert rota.call_count == 4
    assert esperas == [1.0, 2.0, 4.0]


def test_desiste_quando_o_timeout_nao_passa(api, cliente, esperas):
    rota = api.get(URL_CDI).mock(side_effect=httpx.ReadTimeout("sem resposta a tempo"))

    with pytest.raises(ErroSGS, match="ReadTimeout depois de 4 tentativas"):
        cliente.buscar(12, INICIO, FIM)

    assert rota.call_count == 4
    assert esperas == [1.0, 2.0, 4.0]


def test_retry_after_maior_que_a_espera_e_respeitado(api, cliente, esperas):
    api.get(URL_CDI).mock(
        side_effect=[httpx.Response(429, headers={"Retry-After": "7"}), resposta_ok()]
    )

    cliente.buscar(12, INICIO, FIM)

    assert esperas == [7.0]


def test_espera_nunca_passa_do_maximo(api, esperas):
    api.get(URL_CDI).mock(
        side_effect=[httpx.Response(429, headers={"Retry-After": "3600"}), resposta_ok()]
    )

    with ClienteSGS(espera_maxima=10.0, dormir=esperas.append) as cliente:
        cliente.buscar(12, INICIO, FIM)

    assert esperas == [10.0]


@pytest.mark.parametrize(
    "corpo",
    [
        b"<html>Em manutencao</html>",
        b'{"data":"03/11/2026","valor":"0.050788"}',
        b'[{"data":"2026-11-03","valor":"0.050788"}]',
    ],
)
def test_resposta_200_fora_do_formato_e_erro(api, cliente, corpo):
    api.get(URL_CDI).mock(return_value=httpx.Response(200, content=corpo))

    with pytest.raises(ErroSGS, match="fora do formato"):
        cliente.buscar(12, INICIO, FIM)
