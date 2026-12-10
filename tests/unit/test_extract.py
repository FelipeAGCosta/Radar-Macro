from datetime import date
from pathlib import Path

import httpx
import pytest
import respx

from radar_macro.cliente_sgs import ClienteSGS, ErroSGS
from radar_macro.extract import extrair, main, salvar_bruto
from radar_macro.janelas import Janela

FIXTURES = Path(__file__).parents[1] / "fixtures"
URL_CDI = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados"
HOJE = date(2026, 12, 10)

CDI_DE_NOVEMBRO = (FIXTURES / "sgs_12_2026-11.json").read_bytes()
SEM_VALORES = (FIXTURES / "sgs_erro_404_sem_valores.json").read_bytes()
JANELA_GRANDE_DEMAIS = (FIXTURES / "sgs_erro_406_janela_maior_que_10_anos.json").read_bytes()

UM_PONTO_POR_JANELA = {
    "01/01/2000": b'[{"data":"03/01/2000","valor":"0.068318"}]',
    "01/01/2010": b'[{"data":"04/01/2010","valor":"0.032780"}]',
    "01/01/2020": b'[{"data":"02/01/2020","valor":"0.017089"}]',
}


def responder_por_janela(pedido: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=UM_PONTO_POR_JANELA[pedido.url.params["dataInicial"]])


@pytest.fixture
def api():
    with respx.mock(assert_all_called=False) as api:
        yield api


@pytest.fixture
def cliente():
    with ClienteSGS(dormir=lambda _: None) as cliente:
        yield cliente


def test_25_anos_viram_tres_pedidos_e_tres_arquivos(api, cliente, tmp_path):
    rota = api.get(URL_CDI).mock(side_effect=responder_por_janela)

    arquivos = extrair(cliente, 12, date(2000, 1, 1), date(2026, 12, 1), tmp_path, HOJE)

    pasta = tmp_path / "sgs" / "serie=12" / "extraido_em=2026-12-10"
    assert arquivos == [
        pasta / "2000-01-01_2009-12-31.json",
        pasta / "2010-01-01_2019-12-31.json",
        pasta / "2020-01-01_2026-12-01.json",
    ]
    assert [
        (pedido.request.url.params["dataInicial"], pedido.request.url.params["dataFinal"])
        for pedido in rota.calls
    ] == [
        ("01/01/2000", "31/12/2009"),
        ("01/01/2010", "31/12/2019"),
        ("01/01/2020", "01/12/2026"),
    ]
    assert [arquivo.read_bytes() for arquivo in arquivos] == list(UM_PONTO_POR_JANELA.values())


def test_arquivo_guarda_o_corpo_sem_alterar(api, cliente, tmp_path):
    api.get(URL_CDI).mock(return_value=httpx.Response(200, content=CDI_DE_NOVEMBRO))

    [arquivo] = extrair(cliente, 12, date(2026, 11, 1), date(2026, 11, 30), tmp_path, HOJE)

    assert arquivo.read_bytes() == CDI_DE_NOVEMBRO


def test_janela_sem_valores_grava_lista_vazia(api, cliente, tmp_path):
    api.get(URL_CDI).mock(return_value=httpx.Response(404, content=SEM_VALORES))

    [arquivo] = extrair(cliente, 12, date(2026, 11, 7), date(2026, 11, 8), tmp_path, HOJE)

    assert arquivo.read_bytes() == b"[]"


def test_repetir_no_mesmo_dia_reescreve_os_mesmos_arquivos(api, cliente, tmp_path):
    api.get(URL_CDI).mock(side_effect=responder_por_janela)
    periodo = (date(2000, 1, 1), date(2026, 12, 1))

    primeira = extrair(cliente, 12, *periodo, tmp_path, HOJE)
    segunda = extrair(cliente, 12, *periodo, tmp_path, HOJE)

    assert primeira == segunda
    assert sorted(tmp_path.rglob("*.json")) == sorted(primeira)


def test_erro_em_uma_janela_interrompe_e_mantem_as_anteriores(api, cliente, tmp_path):
    api.get(URL_CDI).mock(
        side_effect=[
            httpx.Response(200, content=CDI_DE_NOVEMBRO),
            httpx.Response(406, content=JANELA_GRANDE_DEMAIS),
        ]
    )

    with pytest.raises(ErroSGS):
        extrair(cliente, 12, date(2000, 1, 1), date(2026, 12, 1), tmp_path, HOJE)

    assert [arquivo.name for arquivo in tmp_path.rglob("*.json")] == ["2000-01-01_2009-12-31.json"]


def test_falha_na_primeira_janela_nao_deixa_pasta_vazia(api, cliente, tmp_path):
    api.get(URL_CDI).mock(return_value=httpx.Response(406, content=JANELA_GRANDE_DEMAIS))

    with pytest.raises(ErroSGS):
        extrair(cliente, 12, date(2026, 11, 1), date(2026, 11, 30), tmp_path, HOJE)

    assert list(tmp_path.iterdir()) == []


def test_salvar_bruto_grava_no_layout_e_devolve_o_caminho(tmp_path):
    janela = Janela(date(2026, 11, 1), date(2026, 11, 30))

    arquivo = salvar_bruto(tmp_path, 12, HOJE, janela, CDI_DE_NOVEMBRO)

    assert arquivo == (
        tmp_path / "sgs" / "serie=12" / "extraido_em=2026-12-10" / "2026-11-01_2026-11-30.json"
    )
    assert arquivo.read_bytes() == CDI_DE_NOVEMBRO


def test_salvar_bruto_de_novo_reescreve_o_mesmo_arquivo(tmp_path):
    janela = Janela(date(2026, 11, 1), date(2026, 11, 30))

    primeiro = salvar_bruto(tmp_path, 12, HOJE, janela, b"[]")
    segundo = salvar_bruto(tmp_path, 12, HOJE, janela, CDI_DE_NOVEMBRO)

    assert primeiro == segundo
    assert list(tmp_path.rglob("*.json")) == [segundo]
    assert segundo.read_bytes() == CDI_DE_NOVEMBRO


def test_comando_completo_devolve_zero_e_grava_na_saida(api, tmp_path):
    api.get(URL_CDI).mock(side_effect=responder_por_janela)

    codigo = main(
        ["--serie", "12", "--inicio", "2000-01-01", "--fim", "2026-12-01", "--saida", str(tmp_path)]
    )

    gravados = tmp_path.glob("sgs/serie=12/extraido_em=*/*.json")
    assert codigo == 0
    assert sorted(arquivo.name for arquivo in gravados) == [
        "2000-01-01_2009-12-31.json",
        "2010-01-01_2019-12-31.json",
        "2020-01-01_2026-12-01.json",
    ]


def test_comando_devolve_um_quando_a_api_recusa(api, tmp_path, caplog):
    api.get(URL_CDI).mock(return_value=httpx.Response(406, content=JANELA_GRANDE_DEMAIS))

    codigo = main(
        ["--serie", "12", "--inicio", "2026-11-01", "--fim", "2026-11-30", "--saida", str(tmp_path)]
    )

    assert codigo == 1
    assert "extração interrompida" in caplog.text
    assert list(tmp_path.rglob("*.json")) == []


@pytest.mark.parametrize(
    "argumentos",
    [
        ["--serie", "12", "--inicio", "2026-12-02", "--fim", "2026-12-01", "--saida", "x"],
        ["--serie", "12", "--inicio", "01/11/2026", "--fim", "2026-12-01", "--saida", "x"],
        ["--serie", "cdi", "--inicio", "2026-11-01", "--fim", "2026-12-01", "--saida", "x"],
        ["--serie", "12", "--inicio", "2026-11-01", "--fim", "2026-12-01"],
    ],
)
def test_argumento_invalido_sai_com_codigo_dois_sem_chamar_a_api(api, argumentos):
    rota = api.get(URL_CDI).mock(return_value=httpx.Response(200, content=CDI_DE_NOVEMBRO))

    with pytest.raises(SystemExit) as saida:
        main(argumentos)

    assert saida.value.code == 2
    assert rota.call_count == 0
