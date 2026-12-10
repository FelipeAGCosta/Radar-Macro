import argparse
import logging
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from radar_macro.cliente_sgs import ClienteSGS, ErroSGS
from radar_macro.janelas import Janela, gerar_janelas

logger = logging.getLogger(__name__)


def salvar_bruto(saida: Path, serie: int, extraido_em: date, janela: Janela, corpo: bytes) -> Path:
    """Grava o corpo de uma janela em sgs/serie=N/extraido_em=data/ e devolve o caminho."""
    pasta = saida / "sgs" / f"serie={serie}" / f"extraido_em={extraido_em.isoformat()}"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f"{janela.inicio.isoformat()}_{janela.fim.isoformat()}.json"
    arquivo.write_bytes(corpo)
    return arquivo


def extrair(
    cliente: ClienteSGS, serie: int, inicio: date, fim: date, saida: Path, extraido_em: date
) -> list[Path]:
    """Baixa a série janela por janela e grava o JSON bruto de cada uma em um arquivo."""
    arquivos = []
    for janela in gerar_janelas(inicio, fim):
        resposta = cliente.buscar(serie, janela.inicio, janela.fim)
        arquivo = salvar_bruto(saida, serie, extraido_em, janela, resposta.corpo)
        arquivos.append(arquivo)
        logger.info(
            "série %s, %s a %s: %d pontos em %s",
            serie,
            janela.inicio,
            janela.fim,
            len(resposta.pontos),
            arquivo,
        )
    return arquivos


def main(argumentos: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m radar_macro.extract",
        description="Baixa uma série da API SGS do Banco Central e salva o JSON bruto.",
    )
    parser.add_argument("--serie", type=int, required=True, help="código da série no SGS")
    parser.add_argument("--inicio", type=date.fromisoformat, required=True, help="aaaa-mm-dd")
    parser.add_argument("--fim", type=date.fromisoformat, required=True, help="aaaa-mm-dd")
    parser.add_argument("--saida", type=Path, required=True, help="pasta onde salvar")
    opcoes = parser.parse_args(argumentos)

    if opcoes.inicio > opcoes.fim:
        parser.error("--inicio não pode ser depois de --fim")

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # O httpx registra cada pedido em INFO; aqui só interessam as linhas do extrator.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    try:
        with ClienteSGS() as cliente:
            extrair(cliente, opcoes.serie, opcoes.inicio, opcoes.fim, opcoes.saida, date.today())
    except ErroSGS as erro:
        logger.error("extração interrompida: %s", erro)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
