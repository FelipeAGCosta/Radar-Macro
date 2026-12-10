import json
import re
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parents[1] / "fixtures"

RESPOSTAS_COM_DADOS = {
    "sgs_11_2026-11.json": 19,
    "sgs_12_2026-11.json": 19,
    "sgs_1_2026-11.json": 19,
    "sgs_433_2026.json": 10,
}

DATA = re.compile(r"\d{2}/\d{2}/\d{4}")
VALOR = re.compile(r"-?\d+\.\d+")


@pytest.mark.parametrize(("arquivo", "pontos"), RESPOSTAS_COM_DADOS.items())
def test_resposta_com_dados_tem_o_formato_esperado(arquivo, pontos):
    resposta = json.loads((FIXTURES / arquivo).read_text(encoding="utf-8"))

    assert len(resposta) == pontos
    for ponto in resposta:
        assert set(ponto) == {"data", "valor"}
        assert DATA.fullmatch(ponto["data"])
        assert VALOR.fullmatch(ponto["valor"])


def test_periodo_sem_valores_vem_como_erro_em_json():
    resposta = json.loads((FIXTURES / "sgs_erro_404_sem_valores.json").read_text(encoding="utf-8"))

    assert resposta["erro"]["statusCode"] == 404
    assert "Value(s) not found" in resposta["erro"]["detail"]


def test_serie_inexistente_vem_como_texto_puro():
    corpo = (FIXTURES / "sgs_erro_404_serie_inexistente.txt").read_text(encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        json.loads(corpo)


def test_janela_maior_que_10_anos_explica_o_limite():
    resposta = json.loads(
        (FIXTURES / "sgs_erro_406_janela_maior_que_10_anos.json").read_text(encoding="utf-8")
    )

    assert "10 anos" in resposta["error"]
