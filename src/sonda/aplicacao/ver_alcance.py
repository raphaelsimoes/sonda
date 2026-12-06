"""Caso de uso: resumo do alcance (impressões, cliques, CTR) por vídeo, só lendo o que já está guardado.

A janela termina no último dia guardado (os relatórios chegam com atraso), não em "hoje".
Os títulos vêm da Data API; se ela falhar, os números aparecem do mesmo jeito.
"""

from dataclasses import dataclass
from datetime import date

from sonda.aplicacao.portas import FonteDetalhesDeVideos, RepositorioAlcance
from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Video
from sonda.dominio.periodo_guardado import periodo_dos_dados
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS, ResumoAlcance, resumir_alcance


class SemAlcanceGuardado(ErroSonda):
    """Ainda não há nenhum dia de alcance guardado."""


@dataclass(frozen=True)
class VideoComAlcance:
    titulo: str
    resumo: ResumoAlcance


@dataclass(frozen=True)
class PainelAlcance:
    inicio: date  # primeiro dia realmente coberto (pode ser depois do pedido, se o histórico for curto)
    fim: date  # último dia guardado
    videos: list[VideoComAlcance]  # dos mais vistos para os menos vistos
    titulos_disponiveis: bool
    primeiro_dia_com_impressoes: date | None  # None quando a janela não teve nenhuma

    @property
    def dias_cobertos(self) -> int:
        return (self.fim - self.inicio).days + 1


def ver_alcance(
    repositorio: RepositorioAlcance,
    fonte: FonteDetalhesDeVideos,
    dias: int,
    limite_poucos_dados: int = LIMITE_POUCOS_DADOS,
) -> PainelAlcance:
    guardados = repositorio.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados. Rode: poetry run python -m sonda canal baixar-ctr"
        )
    inicio, fim = periodo_dos_dados(guardados, dias)
    linhas = [l for l in repositorio.carregar() if inicio <= l.dia <= fim]
    resumos = resumir_alcance(linhas, limite_poucos_dados)
    titulos, disponiveis = buscar_titulos([r.video_id for r in resumos], fonte)
    videos = [
        VideoComAlcance(titulos.get(r.video_id, titulo_sem_dados(r.video_id, disponiveis)), r)
        for r in resumos
    ]
    primeiro = min((l.dia for l in linhas), default=None)
    return PainelAlcance(inicio, fim, videos, disponiveis, primeiro)


def buscar_videos(ids: list[str], fonte: FonteDetalhesDeVideos) -> tuple[dict[str, Video], bool]:
    """Dados públicos pelo ID; se a fonte falhar, devolve ({}, False) em vez de interromper."""
    if not ids:
        return {}, True
    try:
        return {video.id: video for video in fonte.videos_por_ids(ids)}, True
    except ErroSonda:
        return {}, False


def buscar_titulos(ids: list[str], fonte: FonteDetalhesDeVideos) -> tuple[dict[str, str], bool]:
    videos, disponiveis = buscar_videos(ids, fonte)
    return {i: video.titulo for i, video in videos.items()}, disponiveis


def titulo_sem_dados(video_id: str, titulos_disponiveis: bool) -> str:
    return f"Vídeo indisponível ({video_id})" if titulos_disponiveis else video_id
