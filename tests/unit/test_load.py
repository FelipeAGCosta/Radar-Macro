from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from radar_macro.load import ErroDeCarga, ler_linhas, listar_arquivos, main

FIXTURES = Path(__file__).parents[1] / "fixtures"
CDI_DE_NOVEMBRO = (FIXTURES / "sgs_12_2026-11.json").read_bytes()
IPCA_DE_2026 = (FIXTURES / "sgs_433_2026.json").read_bytes()


def gravar_bruto(entrada: Path, serie: int, extraido_em: str, nome: str, corpo: bytes) -> Path:
    pasta = entrada / "sgs" / f"serie={serie}" / f"extraido_em={extraido_em}"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / nome
    arquivo.write_bytes(corpo)
    return arquivo


def test_arquivos_saem_por_serie_e_da_extracao_mais_antiga_para_a_mais_nova(tmp_path):
    gravar_bruto(tmp_path, 433, "2026-12-10", "2026-01-01_2026-11-30.json", IPCA_DE_2026)
    gravar_bruto(tmp_path, 12, "2026-12-11", "2026-11-01_2026-11-30.json", CDI_DE_NOVEMBRO)
    gravar_bruto(tmp_path, 12, "2026-12-10", "2026-11-01_2026-11-30.json", CDI_DE_NOVEMBRO)
    gravar_bruto(tmp_path, 12, "2026-12-10", "2016-11-01_2026-10-31.json", b"[]")

    arquivos = listar_arquivos(tmp_path)

    assert [(a.serie, a.extraido_em, a.caminho.name) for a in arquivos] == [
        (12, date(2026, 12, 10), "2016-11-01_2026-10-31.json"),
        (12, date(2026, 12, 10), "2026-11-01_2026-11-30.json"),
        (12, date(2026, 12, 11), "2026-11-01_2026-11-30.json"),
        (433, date(2026, 12, 10), "2026-01-01_2026-11-30.json"),
    ]


def test_pasta_sem_extracoes_nao_tem_arquivos(tmp_path):
    (tmp_path / "outra_coisa.json").write_bytes(b"[]")

    assert listar_arquivos(tmp_path) == []


@pytest.mark.parametrize(
    ("serie", "extraido_em"),
    [("cdi", "2026-12-10"), ("12", "10-12-2026"), ("12", "ontem")],
)
def test_pasta_fora_do_padrao_e_erro(tmp_path, serie, extraido_em):
    gravar_bruto(tmp_path, serie, extraido_em, "x.json", b"[]")

    with pytest.raises(ErroDeCarga, match="fora do padrão"):
        listar_arquivos(tmp_path)


def test_linhas_trazem_serie_data_e_valor(tmp_path):
    gravar_bruto(tmp_path, 12, "2026-12-10", "2026-11-01_2026-11-30.json", CDI_DE_NOVEMBRO)
    gravar_bruto(tmp_path, 433, "2026-12-10", "2026-01-01_2026-11-30.json", IPCA_DE_2026)

    linhas = ler_linhas(listar_arquivos(tmp_path))

    assert len(linhas) == 19 + 10
    assert linhas[0] == (12, date(2026, 11, 3), Decimal("0.050788"))
    assert linhas[-1] == (433, date(2026, 10, 1), Decimal("0.14"))


def test_arquivo_vazio_nao_gera_linhas(tmp_path):
    gravar_bruto(tmp_path, 12, "2026-12-10", "2026-11-07_2026-11-08.json", b"[]")

    assert ler_linhas(listar_arquivos(tmp_path)) == []


def test_mesma_data_em_duas_extracoes_fica_com_o_valor_da_mais_nova(tmp_path):
    antigo = b'[{"data":"01/10/2026","valor":"0.14"},{"data":"01/09/2026","valor":"0.82"}]'
    revisado = b'[{"data":"01/10/2026","valor":"0.15"}]'
    gravar_bruto(tmp_path, 433, "2026-12-11", "2026-10-01_2026-10-31.json", revisado)
    gravar_bruto(tmp_path, 433, "2026-12-10", "2026-09-01_2026-10-31.json", antigo)

    linhas = ler_linhas(listar_arquivos(tmp_path))

    assert sorted(linhas) == [
        (433, date(2026, 9, 1), Decimal("0.82")),
        (433, date(2026, 10, 1), Decimal("0.15")),
    ]


def test_arquivo_fora_do_formato_interrompe_e_diz_qual_e(tmp_path):
    gravar_bruto(tmp_path, 12, "2026-12-10", "2026-11-01_2026-11-30.json", CDI_DE_NOVEMBRO)
    ruim = gravar_bruto(tmp_path, 12, "2026-12-11", "ruim.json", b'[{"data":"x","valor":"1"}]')

    with pytest.raises(ErroDeCarga, match="ruim.json") as erro:
        ler_linhas(listar_arquivos(tmp_path))

    assert str(ruim) in str(erro.value)


def test_comando_sem_arquivos_devolve_um_sem_abrir_conexao(tmp_path, monkeypatch, caplog):
    def conexao_proibida():
        raise AssertionError("não deveria conectar")

    monkeypatch.setattr("radar_macro.load.conectar", conexao_proibida)

    codigo = main(["--entrada", str(tmp_path)])

    assert codigo == 1
    assert "nenhum arquivo" in caplog.text
