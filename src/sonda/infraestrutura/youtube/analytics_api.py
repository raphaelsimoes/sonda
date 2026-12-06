"""YouTube Analytics API (consulta direta): desempenho por vídeo.

As mensagens de erro nunca incluem a URL da chamada nem o token.
"""

from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.erros import ErroSonda
from sonda.dominio.fontes_de_trafego import FonteDeTrafego, TrafegoDoVideo
from sonda.dominio.retencao import CurvaDeRetencao, PontoDeRetencao

MOTIVOS_DE_API_DESATIVADA = frozenset({"accessNotConfigured", "SERVICE_DISABLED"})
METRICAS = (
    "views",
    "estimatedMinutesWatched",
    "averageViewDuration",
    "averageViewPercentage",
    "subscribersGained",
)
METRICAS_DE_RETENCAO = ("audienceWatchRatio", "relativeRetentionPerformance")
METRICAS_DE_TRAFEGO = ("views", "estimatedMinutesWatched")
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
        posicao = _posicoes(resposta.get("columnHeaders", []), "video", METRICAS)
        videos = [_ler_linha(linha, posicao) for linha in resposta.get("rows", [])]
        if not videos:
            return videos
        # A API não aceita `video` junto de `creatorContentType` (erro 400, conferido em
        # 06/12/2026): o tipo vem de uma segunda consulta, filtrada por Shorts.
        shorts = self._ids_dos_shorts(inicio, fim)
        if shorts is None:
            return videos
        return [
            replace(v, tipo="SHORTS" if v.video_id in shorts else "VIDEO_ON_DEMAND") for v in videos
        ]

    def _ids_dos_shorts(self, inicio: date, fim: date) -> set[str] | None:
        """Os Shorts do período; None se a API recusar a consulta (o tipo fica desconhecido)."""
        try:
            resposta = self._executar(
                lambda: self._servico.reports().query(
                    ids="channel==MINE",
                    startDate=inicio.isoformat(),
                    endDate=fim.isoformat(),
                    metrics="views",
                    dimensions="video",
                    filters="creatorContentType==SHORTS",
                    maxResults=LIMITE_DE_VIDEOS_POR_CONSULTA,
                )
            )
        except ErroAnalyticsApi:
            return None
        posicao = {c["name"]: i for i, c in enumerate(resposta.get("columnHeaders", []))}
        if "video" not in posicao:
            return None
        return {str(linha[posicao["video"]]) for linha in resposta.get("rows", [])}

    def retencao_do_video(self, video_id: str, inicio: date, fim: date) -> CurvaDeRetencao:
        """Curva de retenção de UM vídeo (a API não aceita vários por consulta)."""
        resposta = self._executar(
            lambda: self._servico.reports().query(
                ids="channel==MINE",
                startDate=inicio.isoformat(),
                endDate=fim.isoformat(),
                metrics=",".join(METRICAS_DE_RETENCAO),
                dimensions="elapsedVideoTimeRatio",
                filters=f"video=={video_id}",
            )
        )
        posicao = _posicoes(resposta.get("columnHeaders", []), "elapsedVideoTimeRatio", METRICAS_DE_RETENCAO)
        pontos = [
            PontoDeRetencao(
                float(linha[posicao["elapsedVideoTimeRatio"]]),
                float(linha[posicao["audienceWatchRatio"]]),
                _ou_none(linha[posicao["relativeRetentionPerformance"]]),
            )
            for linha in resposta.get("rows", [])
        ]
        return CurvaDeRetencao(video_id, sorted(pontos, key=lambda p: p.razao_do_video))

    def trafego_do_video(self, video_id: str, inicio: date, fim: date) -> TrafegoDoVideo:
        """Fontes de tráfego de UM vídeo, das mais vistas para as menos vistas."""
        resposta = self._executar(
            lambda: self._servico.reports().query(
                ids="channel==MINE",
                startDate=inicio.isoformat(),
                endDate=fim.isoformat(),
                metrics=",".join(METRICAS_DE_TRAFEGO),
                dimensions="insightTrafficSourceType",
                filters=f"video=={video_id}",
            )
        )
        posicao = _posicoes(
            resposta.get("columnHeaders", []), "insightTrafficSourceType", METRICAS_DE_TRAFEGO
        )
        fontes = [
            FonteDeTrafego(
                str(linha[posicao["insightTrafficSourceType"]]),
                int(linha[posicao["views"]]),
                int(linha[posicao["estimatedMinutesWatched"]]),
            )
            for linha in resposta.get("rows", [])
        ]
        return TrafegoDoVideo(video_id, sorted(fontes, key=lambda f: (-f.views, f.tipo)))

    @staticmethod
    def _executar(requisicao: Callable[[], Any]) -> dict[str, Any]:
        try:
            return requisicao().execute()
        except HttpError as erro:
            raise _traduzir(erro) from None


def _posicoes(
    cabecalhos: list[dict[str, Any]], dimensao: str, metricas: tuple[str, ...]
) -> dict[str, int]:
    posicao = {cabecalho["name"]: i for i, cabecalho in enumerate(cabecalhos)}
    faltando = [nome for nome in (dimensao, *metricas) if nome not in posicao]
    if faltando:
        raise ErroAnalyticsApi(
            f"A Analytics API respondeu sem a coluna {', '.join(faltando)}."
        )
    return posicao


def _ou_none(valor: Any) -> float | None:
    return None if valor is None else float(valor)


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
