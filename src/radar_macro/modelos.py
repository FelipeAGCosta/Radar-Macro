from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, TypeAdapter, field_validator


class PontoSerie(BaseModel):
    model_config = ConfigDict(frozen=True)

    data: date
    valor: Decimal

    @field_validator("data", mode="before")
    @classmethod
    def _ler_data_brasileira(cls, bruto):
        if isinstance(bruto, str):
            return datetime.strptime(bruto, "%d/%m/%Y").date()
        return bruto

    @field_validator("valor", mode="before")
    @classmethod
    def _exigir_valor_em_texto(cls, bruto):
        # Um número JSON chegaria aqui como float, já arredondado em binário.
        if isinstance(bruto, float):
            raise ValueError("valor veio como número; a API SGS manda texto")
        return bruto


_LISTA_DE_PONTOS = TypeAdapter(list[PontoSerie])


def ler_pontos(corpo: str | bytes) -> list[PontoSerie]:
    """Valida o corpo JSON de uma resposta da API SGS e devolve os pontos tipados."""
    return _LISTA_DE_PONTOS.validate_json(corpo)
