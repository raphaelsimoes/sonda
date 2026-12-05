"""Caso de uso: curva de retenção de um vídeo, só lendo o guardado.

O título e a duração (para converter a fração do vídeo em segundos) vêm da Data API; se ela
falhar, a curva aparece do mesmo jeito, em porcentagem do vídeo.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sonda.aplicacao.escolher_video import escolher_video
from sonda.aplicacao.portas import (
    FonteDetalhesDeVideos,
    RepositorioAlcance,
    RepositorioDesempenho,
    RepositorioRetencao,
)
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado, titulo_sem_dados
from sonda.dominio.erros import ErroSonda
from sonda.dominio.periodo_guardado import periodo_dos_dados
from sonda.dominio.retencao import CurvaDeRetencao


@dataclass(frozen=True)
class PainelRetencao:
    video_id: str
    titulo: str
    duracao: timedelta | None  # None: sem Data API, ou vídeo que ela não conhece
    inicio: date
    fim: date
    curva: CurvaDeRetencao | None  # None: ainda não baixada
    titulos_disponiveis: bool


def ver_retencao(
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    retencao: RepositorioRetencao,
    fonte_de_titulos: FonteDetalhesDeVideos,
    dias: int,
    video_id: str | None,
) -> PainelRetencao:
    guardados = alcance.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados. Rode: poetry run python -m sonda canal baixar-ctr"
        )
    inicio, fim = periodo_dos_dados(guardados, dias)
    escolhido = escolher_video(desempenho, inicio, fim, video_id, dias)
    curva = retencao.carregar(escolhido, inicio, fim)
    try:
        encontrados = fonte_de_titulos.videos_por_ids([escolhido])
        disponiveis = True
    except ErroSonda:
        encontrados, disponiveis = [], False
    video = encontrados[0] if encontrados else None
    titulo = video.titulo if video else titulo_sem_dados(escolhido, disponiveis)
    return PainelRetencao(
        escolhido, titulo, video.duracao if video else None, inicio, fim, curva, disponiveis
    )
