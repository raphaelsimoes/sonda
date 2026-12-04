"""YouTube Reporting API (relatórios em lote): tipos de relatório e jobs.

As mensagens de erro nunca incluem a URL da chamada nem o token.
"""

from collections.abc import Callable
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from sonda.dominio.erros import ErroSonda

MOTIVOS_DE_API_DESATIVADA = frozenset({"accessNotConfigured", "SERVICE_DISABLED"})


class ErroReportingApi(ErroSonda):
    """Falha numa chamada à YouTube Reporting API."""


class RelatoriosEmLote:
    """Implementa GerenciadorJobs sobre um serviço `youtubereporting` do googleapiclient."""

    def __init__(self, servico: Any) -> None:
        self._servico = servico

    @classmethod
    def com_credenciais(cls, credenciais: Credentials) -> "RelatoriosEmLote":
        # A definição da API vem embutida na biblioteca: montar o serviço não usa rede.
        return cls(build("youtubereporting", "v1", credentials=credenciais, cache_discovery=False))

    def tipos_disponiveis(self) -> list[str]:
        itens = self._todas_as_paginas(self._servico.reportTypes().list, "reportTypes")
        return [item["id"] for item in itens]

    def jobs_do_tipo(self, tipo: str) -> list[str]:
        itens = self._todas_as_paginas(self._servico.jobs().list, "jobs")
        return [item["id"] for item in itens if item.get("reportTypeId") == tipo]

    def criar_job(self, tipo: str, nome: str) -> str:
        corpo = {"reportTypeId": tipo, "name": nome}
        return str(self._executar(lambda: self._servico.jobs().create(body=corpo))["id"])

    def _todas_as_paginas(self, listar: Callable[..., Any], chave: str) -> list[dict[str, Any]]:
        itens: list[dict[str, Any]] = []
        parametros: dict[str, Any] = {}
        while True:
            resposta = self._executar(lambda: listar(**parametros))
            itens.extend(resposta.get(chave, []))
            proxima = resposta.get("nextPageToken")
            if not proxima:
                return itens
            parametros = {"pageToken": proxima}

    @staticmethod
    def _executar(requisicao: Callable[[], Any]) -> dict[str, Any]:
        try:
            return requisicao().execute()
        except HttpError as erro:
            raise _traduzir(erro) from None


def _traduzir(erro: HttpError) -> ErroReportingApi:
    detalhes = erro.error_details if isinstance(erro.error_details, list) else []
    motivos = {detalhe.get("reason") for detalhe in detalhes}
    if motivos & MOTIVOS_DE_API_DESATIVADA:
        return ErroReportingApi(
            "A YouTube Reporting API não está ativada no projeto. No Google Cloud Console: "
            "APIs e serviços, Biblioteca, YouTube Reporting API, Ativar."
        )
    return ErroReportingApi(f"Erro {erro.status_code} na Reporting API: {erro.reason}")
