"""Caso de uso: baixar o desempenho por vídeo do mesmo período que o alcance guardado cobre.

Usar o mesmo período garante que o funil (impressões, cliques, views, retenção) compare
números da mesma janela.
"""

from dataclasses import dataclass
from datetime import date

from sonda.aplicacao.portas import FonteDesempenho, RepositorioAlcance, RepositorioDesempenho
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.dominio.periodo_guardado import periodo_dos_dados


@dataclass(frozen=True)
class ResultadoDesempenho:
    inicio: date
    fim: date
    videos: int


def baixar_desempenho(
    alcance: RepositorioAlcance,
    fonte: FonteDesempenho,
    repositorio: RepositorioDesempenho,
    dias: int,
) -> ResultadoDesempenho:
    guardados = alcance.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados, e o desempenho usa o mesmo período. "
            "Rode: poetry run python -m sonda canal baixar-ctr"
        )
    inicio, fim = periodo_dos_dados(guardados, dias)
    videos = fonte.desempenho_por_video(inicio, fim)
    repositorio.guardar(inicio, fim, videos)
    return ResultadoDesempenho(inicio, fim, len(videos))
