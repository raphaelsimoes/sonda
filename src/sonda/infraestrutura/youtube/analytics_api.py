"""YouTube Analytics API (consulta direta): desempenho por vídeo.

As mensagens de erro nunca incluem a URL da chamada nem o token.
"""

from collections.abc import Callable
from datetime import date
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda

MOTIVOS_DE_API_DESATIVADA = frozenset({"accessNotConfigured", "SERVICE_DISABLED"})
METRICAS = (
    "views",
    "estimatedMinutesWatched",
    "averageViewDuration",
    "averageViewPercentage",
    "subscribersGained",
)
LIMITE_DE_VIDEOS_POR_CONSULTA = 200


class ErroAnalyticsApi(ErroSonda):
    """Falha numa chamada à YouTube Analytics API."""


class AnalyticsApi:
    """Implementa FonteDesempenho sobre um serviço `youtubeAnalytics` do googleapiclient."""

    def __init__(self, servico: Any) -> None:
        self._servico = servico

    @classmethod
    def com_credenciais(cls, credenciais: Credentials) -> "AnalyticsApi":
        # A definição da API vem embutida na biblioteca: montar o serviço não usa rede.
        return cls(build("youtubeAnalytics", "v2", credentials=credenciais, cache_discovery=False))

    def desempenho_por_video(self, inicio: date, fim: date) -> list[DesempenhoVideo]:
        resposta = self._executar(
            lambda: self._servico.reports().query(
                ids="channel==MINE",
                startDate=inicio.isoformat(),
                endDate=fim.isoformat(),
                metrics=",".join(METRICAS),
                dimensions="video",
                sort="-views",
                maxResults=LIMITE_DE_VIDEOS_POR_CONSULTA,
            )
        )
        posicao = _posicoes(resposta.get("columnHeaders", []))
        return [_ler_linha(linha, posicao) for linha in resposta.get("rows", [])]

    @staticmethod
    def _executar(requisicao: Callable[[], Any]) -> dict[str, Any]:
        try:
            return requisicao().execute()
        except HttpError as erro:
            raise _traduzir(erro) from None


def _posicoes(cabecalhos: list[dict[str, Any]]) -> dict[str, int]:
    posicao = {cabecalho["name"]: i for i, cabecalho in enumerate(cabecalhos)}
    faltando = [nome for nome in ("video", *METRICAS) if nome not in posicao]
    if faltando:
        raise ErroAnalyticsApi(
            f"A Analytics API respondeu sem a coluna {', '.join(faltando)}."
        )
    return posicao


def _ler_linha(linha: list[Any], posicao: dict[str, int]) -> DesempenhoVideo:
    return DesempenhoVideo(
        video_id=str(linha[posicao["video"]]),
        views=int(linha[posicao["views"]]),
        minutos_assistidos=int(linha[posicao["estimatedMinutesWatched"]]),
        duracao_media=float(linha[posicao["averageViewDuration"]]),
        percentual_medio=float(linha[posicao["averageViewPercentage"]]),
        inscritos_ganhos=int(linha[posicao["subscribersGained"]]),
    )


def _traduzir(erro: HttpError) -> ErroAnalyticsApi:
    detalhes = erro.error_details if isinstance(erro.error_details, list) else []
    motivos = {detalhe.get("reason") for detalhe in detalhes}
    if motivos & MOTIVOS_DE_API_DESATIVADA:
        return ErroAnalyticsApi(
            "A YouTube Analytics API não está ativada no projeto. No Google Cloud Console: "
            "APIs e serviços, Biblioteca, YouTube Analytics API, Ativar."
        )
    return ErroAnalyticsApi(f"Erro {erro.status_code} na Analytics API: {erro.reason}")
