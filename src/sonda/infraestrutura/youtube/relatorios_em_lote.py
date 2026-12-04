"""YouTube Reporting API (relatórios em lote): tipos de relatório e jobs.

As mensagens de erro nunca incluem a URL da chamada nem o token.
"""

from collections.abc import Callable
from datetime import datetime
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from sonda.dominio.erros import ErroSonda
from sonda.dominio.relatorio_lote import RelatorioGerado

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

    def relatorios_do_job(self, job_id: str) -> list[RelatorioGerado]:
        def listar(**parametros: Any) -> Any:
            return self._servico.jobs().reports().list(jobId=job_id, **parametros)

        itens = self._todas_as_paginas(listar, "reports")
        return [
            RelatorioGerado(
                inicio=datetime.fromisoformat(item["startTime"]),
                fim=datetime.fromisoformat(item["endTime"]),
                pronto_em=datetime.fromisoformat(item["createTime"]),
            )
            for item in itens
        ]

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
