"""Caso de uso: baixar as fontes de tráfego de um vídeo, no período que o alcance guardado cobre."""

from dataclasses import dataclass
from datetime import date

from sonda.aplicacao.escolher_video import escolher_video
from sonda.aplicacao.portas import (
    FonteTrafego,
    RepositorioAlcance,
    RepositorioDesempenho,
    RepositorioTrafego,
)
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.dominio.periodo_guardado import periodo_dos_dados


@dataclass(frozen=True)
class ResultadoTrafego:
    video_id: str
    inicio: date
    fim: date
    fontes: int


def baixar_trafego(
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    fonte: FonteTrafego,
    repositorio: RepositorioTrafego,
    dias: int,
    video_id: str | None,
) -> ResultadoTrafego:
    guardados = alcance.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados, e as fontes de tráfego usam o mesmo "
            "período. Rode: poetry run python -m sonda canal baixar-ctr"
        )
    inicio, fim = periodo_dos_dados(guardados, dias)
    escolhido = escolher_video(desempenho, inicio, fim, video_id, dias)
    trafego = fonte.trafego_do_video(escolhido, inicio, fim)
    repositorio.guardar(inicio, fim, trafego)
    return ResultadoTrafego(escolhido, inicio, fim, len(trafego.fontes))
