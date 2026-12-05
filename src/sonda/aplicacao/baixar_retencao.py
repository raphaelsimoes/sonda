"""Caso de uso: baixar a curva de retenção de um vídeo, no período que o alcance guardado cobre."""

from dataclasses import dataclass
from datetime import date

from sonda.aplicacao.escolher_video import escolher_video
from sonda.aplicacao.portas import (
    FonteRetencao,
    RepositorioAlcance,
    RepositorioDesempenho,
    RepositorioRetencao,
)
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.dominio.periodo_guardado import periodo_dos_dados


@dataclass(frozen=True)
class ResultadoRetencao:
    video_id: str
    inicio: date
    fim: date
    pontos: int


def baixar_retencao(
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    fonte: FonteRetencao,
    repositorio: RepositorioRetencao,
    dias: int,
    video_id: str | None,
) -> ResultadoRetencao:
    guardados = alcance.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados, e a retenção usa o mesmo período. "
            "Rode: poetry run python -m sonda canal baixar-ctr"
        )
    inicio, fim = periodo_dos_dados(guardados, dias)
    escolhido = escolher_video(desempenho, inicio, fim, video_id, dias)
    curva = fonte.retencao_do_video(escolhido, inicio, fim)
    repositorio.guardar(inicio, fim, curva)
    return ResultadoRetencao(escolhido, inicio, fim, len(curva.pontos))
