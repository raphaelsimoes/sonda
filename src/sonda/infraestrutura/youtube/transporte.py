"""Transporte real da Data API pelo googleapiclient, com erros traduzidos.

As mensagens nunca incluem a URL da chamada, porque ela carrega a chave.
"""

from typing import Any

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from sonda.dominio.erros import ErroSonda

MOTIVOS_DE_COTA = frozenset({"quotaExceeded", "dailyLimitExceeded"})


class ErroDataApi(ErroSonda):
    """Falha numa chamada à Data API."""


class CotaEsgotada(ErroDataApi):
    """A cota diária da Data API acabou."""


class TransporteGoogle:
    """Implementa TransporteDataApi sobre um serviço do googleapiclient."""

    def __init__(self, servico: Any) -> None:
        self._servico = servico

    @classmethod
    def com_chave(cls, chave: str) -> "TransporteGoogle":
        # A definição da API vem embutida na biblioteca: montar o serviço não usa rede.
        return cls(build("youtube", "v3", developerKey=chave, cache_discovery=False))

    def listar(self, recurso: str, **parametros: Any) -> dict[str, Any]:
        try:
            return getattr(self._servico, recurso)().list(**parametros).execute()
        except HttpError as erro:
            raise _traduzir(erro) from None


def _traduzir(erro: HttpError) -> ErroDataApi:
    # error_details é uma lista de dicts quando o corpo é JSON, e texto quando não é (ex.: HTML).
    detalhes = erro.error_details if isinstance(erro.error_details, list) else []
    motivos = {detalhe.get("reason") for detalhe in detalhes}
    if motivos & MOTIVOS_DE_COTA:
        return CotaEsgotada("A cota diária da Data API acabou. Tente de novo amanhã.")
    return ErroDataApi(f"Erro {erro.status_code} na Data API: {erro.reason}")
