"""Caso de uso: funil por vídeo (impressões, cliques, views, retenção, inscritos), só lendo o guardado.

O período é o do alcance guardado. Sem desempenho baixado para esse período, o funil mostra só o
alcance e avisa; os títulos vêm da Data API e, se ela falhar, os números aparecem do mesmo jeito.
"""

from dataclasses import dataclass
from datetime import date

from sonda.aplicacao.portas import FonteDetalhesDeVideos, RepositorioAlcance, RepositorioDesempenho
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado, buscar_titulos, titulo_sem_dados
from sonda.dominio.desempenho import DesempenhoVideo
from sonda.dominio.periodo_guardado import periodo_dos_dados
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS, ResumoAlcance, resumir_alcance


@dataclass(frozen=True)
class VideoNoFunil:
    titulo: str
    alcance: ResumoAlcance | None  # None: nenhuma impressão no período
    desempenho: DesempenhoVideo | None  # None: sem desempenho baixado, ou sem views no período


@dataclass(frozen=True)
class PainelFunil:
    inicio: date
    fim: date
    videos: list[VideoNoFunil]  # dos mais vistos para os menos vistos
    titulos_disponiveis: bool
    desempenho_baixado: bool
    primeiro_dia_com_impressoes: date | None

    @property
    def dias_cobertos(self) -> int:
        return (self.fim - self.inicio).days + 1


def ver_funil(
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    fonte_de_titulos: FonteDetalhesDeVideos,
    dias: int,
    limite_poucos_dados: int = LIMITE_POUCOS_DADOS,
) -> PainelFunil:
    guardados = alcance.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados. Rode: poetry run python -m sonda canal baixar-ctr"
        )
    inicio, fim = periodo_dos_dados(guardados, dias)
    linhas = [l for l in alcance.carregar() if inicio <= l.dia <= fim]
    resumos = {r.video_id: r for r in resumir_alcance(linhas, limite_poucos_dados)}
    baixado = desempenho.carregar(inicio, fim)
    desempenhos = {d.video_id: d for d in baixado or []}

    ids = [*desempenhos, *(i for i in resumos if i not in desempenhos)]
    titulos, disponiveis = buscar_titulos(ids, fonte_de_titulos)
    videos = [
        VideoNoFunil(
            titulos.get(i, titulo_sem_dados(i, disponiveis)), resumos.get(i), desempenhos.get(i)
        )
        for i in sorted(ids, key=lambda i: ordem_do_funil(resumos.get(i), desempenhos.get(i), i))
    ]
    primeiro = min((l.dia for l in linhas), default=None)
    return PainelFunil(inicio, fim, videos, disponiveis, baixado is not None, primeiro)


def ordem_do_funil(
    alcance: ResumoAlcance | None, desempenho: DesempenhoVideo | None, video_id: str
) -> tuple[int, int, str]:
    views = desempenho.views if desempenho else 0
    impressoes = alcance.impressoes if alcance else 0
    return (-views, -impressoes, video_id)
