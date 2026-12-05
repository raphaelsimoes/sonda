"""Caso de uso: resumo do alcance (impressões, cliques, CTR) por vídeo, só lendo o que já está guardado.

A janela termina no último dia guardado (os relatórios chegam com atraso), não em "hoje".
Os títulos vêm da Data API; se ela falhar, os números aparecem do mesmo jeito.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sonda.aplicacao.portas import FonteDetalhesDeVideos, RepositorioAlcance
from sonda.dominio.erros import ErroSonda
from sonda.dominio.resumo_alcance import ResumoAlcance, resumir_alcance


class SemAlcanceGuardado(ErroSonda):
    """Ainda não há nenhum dia de alcance guardado."""


@dataclass(frozen=True)
class VideoComAlcance:
    titulo: str
    resumo: ResumoAlcance


@dataclass(frozen=True)
class PainelAlcance:
    inicio: date
    fim: date  # último dia guardado
    videos: list[VideoComAlcance]  # dos mais vistos para os menos vistos
    titulos_disponiveis: bool


def ver_alcance(
    repositorio: RepositorioAlcance, fonte: FonteDetalhesDeVideos, dias: int
) -> PainelAlcance:
    guardados = repositorio.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados. Rode: poetry run python -m sonda canal baixar-ctr"
        )
    fim = max(guardados)
    inicio = fim - timedelta(days=dias - 1)
    resumos = resumir_alcance(l for l in repositorio.carregar() if inicio <= l.dia <= fim)
    titulos, disponiveis = _titulos([r.video_id for r in resumos], fonte)
    videos = [
        VideoComAlcance(titulos.get(r.video_id, _sem_titulo(r.video_id, disponiveis)), r)
        for r in resumos
    ]
    return PainelAlcance(inicio, fim, videos, disponiveis)


def _titulos(ids: list[str], fonte: FonteDetalhesDeVideos) -> tuple[dict[str, str], bool]:
    if not ids:
        return {}, True
    try:
        return {video.id: video.titulo for video in fonte.videos_por_ids(ids)}, True
    except ErroSonda:
        return {}, False


def _sem_titulo(video_id: str, titulos_disponiveis: bool) -> str:
    return f"Vídeo indisponível ({video_id})" if titulos_disponiveis else video_id
