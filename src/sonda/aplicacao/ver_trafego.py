"""Caso de uso: fontes de tráfego de um vídeo, só lendo o guardado.

O título vem da Data API; se ela falhar, as fontes aparecem do mesmo jeito, com o ID do vídeo.
"""

from dataclasses import dataclass
from datetime import date

from sonda.aplicacao.escolher_video import escolher_video
from sonda.aplicacao.portas import (
    FonteDetalhesDeVideos,
    RepositorioAlcance,
    RepositorioDesempenho,
    RepositorioTrafego,
)
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado, buscar_titulos, titulo_sem_dados
from sonda.dominio.fontes_de_trafego import TrafegoDoVideo
from sonda.dominio.periodo_guardado import periodo_dos_dados


@dataclass(frozen=True)
class PainelTrafego:
    video_id: str
    titulo: str
    inicio: date
    fim: date
    trafego: TrafegoDoVideo | None  # None: ainda não baixado
    titulos_disponiveis: bool


def ver_trafego(
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    repositorio: RepositorioTrafego,
    fonte_de_titulos: FonteDetalhesDeVideos,
    dias: int,
    video_id: str | None,
) -> PainelTrafego:
    guardados = alcance.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados. Rode: poetry run python -m sonda canal baixar-ctr"
        )
    inicio, fim = periodo_dos_dados(guardados, dias)
    escolhido = escolher_video(desempenho, inicio, fim, video_id, dias)
    trafego = repositorio.carregar(escolhido, inicio, fim)
    titulos, disponiveis = buscar_titulos([escolhido], fonte_de_titulos)
    titulo = titulos.get(escolhido, titulo_sem_dados(escolhido, disponiveis))
    return PainelTrafego(escolhido, titulo, inicio, fim, trafego, disponiveis)
