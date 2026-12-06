"""Caso de uso: tentar de novo só o que faltou (o botão "Tentar de novo" da Fase 2).

Olha o que já está guardado: dos vídeos mais vistos do período, baixa só a retenção ou as fontes
de tráfego que ainda não existem. Não baixa alcance nem desempenho. Como se baseia no banco, e
não na memória da última atualização, funciona também em outra sessão.
"""

from dataclasses import dataclass

from sonda.aplicacao.atualizar_canal import (
    LIMITE_DE_VIDEOS,
    Falha,
    Progresso,
    baixar_retencao_e_fontes,
)
from sonda.aplicacao.escolher_video import SemDesempenhoGuardado
from sonda.aplicacao.portas import (
    FonteAnalytics,
    RepositorioAlcance,
    RepositorioDesempenho,
    RepositorioRetencao,
    RepositorioTrafego,
)
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado
from sonda.dominio.periodo_guardado import periodo_dos_dados


@dataclass(frozen=True)
class ResultadoCompletar:
    videos: int  # vídeos com algo a baixar
    ja_completos: int  # vídeos dos mais vistos que já tinham retenção e fontes
    videos_fora_do_limite: int
    retencoes: int
    fontes: int
    falhas: list[Falha]


def completar_canal(
    analytics: FonteAnalytics,
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    retencao: RepositorioRetencao,
    trafego: RepositorioTrafego,
    dias: int,
    progresso: Progresso,
    limite: int = LIMITE_DE_VIDEOS,
) -> ResultadoCompletar:
    guardados = alcance.dias_baixados()
    if not guardados:
        raise SemAlcanceGuardado(
            "Ainda não há dados de alcance guardados. Rode: poetry run python -m sonda canal atualizar"
        )
    inicio, fim = periodo_dos_dados(guardados, dias)
    do_periodo = desempenho.carregar(inicio, fim)
    if do_periodo is None:
        raise SemDesempenhoGuardado(
            "Ainda não há desempenho baixado para esse período, então não sei quais são os vídeos "
            "mais vistos. Rode: poetry run python -m sonda canal atualizar"
            f" (ou canal baixar-desempenho --dias {dias})."
        )
    mais_vistos = sorted(do_periodo, key=lambda v: -v.views)
    escolhidos = [v.video_id for v in mais_vistos[:limite]]
    sem_retencao = {i for i in escolhidos if retencao.carregar(i, inicio, fim) is None}
    sem_fontes = {i for i in escolhidos if trafego.carregar(i, inicio, fim) is None}
    a_baixar = [i for i in escolhidos if i in sem_retencao or i in sem_fontes]
    por_video = baixar_retencao_e_fontes(
        a_baixar, alcance, desempenho, analytics, retencao, trafego, dias, progresso,
        faltam_retencao=sem_retencao, faltam_fontes=sem_fontes,
    )
    return ResultadoCompletar(
        videos=len(a_baixar),
        ja_completos=len(escolhidos) - len(a_baixar),
        videos_fora_do_limite=max(len(mais_vistos) - limite, 0),
        retencoes=por_video.retencoes,
        fontes=por_video.fontes,
        falhas=por_video.falhas,
    )
