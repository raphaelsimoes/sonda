"""YouTube Reporting API (relatórios em lote): tipos de relatório e jobs.

As mensagens de erro nunca incluem a URL da chamada nem o token.
"""

import gzip
from collections.abc import Callable
from datetime import datetime
from typing import Any

from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from sonda.dominio.alcance import AlcanceDiario
from sonda.dominio.erros import ErroSonda
from sonda.dominio.relatorio_lote import RelatorioGerado
from sonda.infraestrutura.youtube.csv_alcance import ler_csv_alcance

MOTIVOS_DE_API_DESATIVADA = frozenset({"accessNotConfigured", "SERVICE_DISABLED"})
PRAZO_DO_DOWNLOAD_EM_SEGUNDOS = 60
INICIO_DE_GZIP = b"\x1f\x8b"

Baixador = Callable[[str], bytes]


class ErroReportingApi(ErroSonda):
    """Falha numa chamada à YouTube Reporting API."""


class RelatoriosEmLote:
    """Implementa GerenciadorJobs sobre um serviço `youtubereporting` do googleapiclient."""

    def __init__(self, servico: Any, baixador: Baixador | None = None) -> None:
        self._servico = servico
        self._baixador = baixador

    @classmethod
    def com_credenciais(cls, credenciais: Credentials) -> "RelatoriosEmLote":
        # A definição da API vem embutida na biblioteca: montar o serviço não usa rede.
        servico = build("youtubereporting", "v1", credentials=credenciais, cache_discovery=False)
        return cls(servico, baixador_da_sessao(AuthorizedSession(credenciais)))

    def baixar(self, relatorio: RelatorioGerado) -> list[AlcanceDiario]:
        """Implementa a porta FonteAlcance: baixa o arquivo do relatório e lê as linhas."""
        if self._baixador is None:
            raise ErroReportingApi("Este serviço foi criado sem um jeito de baixar arquivos.")
        conteudo = self._baixador(relatorio.endereco)
        if conteudo.startswith(INICIO_DE_GZIP):
            conteudo = gzip.decompress(conteudo)
        return ler_csv_alcance(conteudo.decode("utf-8"))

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
                endereco=item.get("downloadUrl", ""),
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


def baixador_da_sessao(sessao: Any) -> Baixador:
    """Baixa pelo endereço usando uma sessão já autenticada (a mensagem nunca traz o endereço)."""

    def baixar(endereco: str) -> bytes:
        resposta = sessao.get(endereco, timeout=PRAZO_DO_DOWNLOAD_EM_SEGUNDOS)
        if resposta.status_code != 200:
            raise ErroReportingApi(
                f"Erro {resposta.status_code} ao baixar o relatório da Reporting API."
            )
        return bytes(resposta.content)

    return baixar


def _traduzir(erro: HttpError) -> ErroReportingApi:
    detalhes = erro.error_details if isinstance(erro.error_details, list) else []
    motivos = {detalhe.get("reason") for detalhe in detalhes}
    if motivos & MOTIVOS_DE_API_DESATIVADA:
        return ErroReportingApi(
            "A YouTube Reporting API não está ativada no projeto. No Google Cloud Console: "
            "APIs e serviços, Biblioteca, YouTube Reporting API, Ativar."
        )
    return ErroReportingApi(f"Erro {erro.status_code} na Reporting API: {erro.reason}")
