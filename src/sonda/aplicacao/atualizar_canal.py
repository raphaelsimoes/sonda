"""Caso de uso: atualizar tudo do canal de uma vez (o botão Atualizar da Fase 2).

Baixa o alcance (só os dias novos), o desempenho do período e, para os vídeos mais vistos, a
retenção e as fontes de tráfego. Tudo no mesmo período. Um vídeo que falha não derruba os outros:
a falha fica registrada. Falta de login, de job ou de rede interrompe, com a mensagem de sempre.
"""

from collections.abc import Callable
from dataclasses import dataclass

from sonda.aplicacao.baixar_alcance import ResultadoDownload, baixar_alcance
from sonda.aplicacao.baixar_desempenho import ResultadoDesempenho, baixar_desempenho
from sonda.aplicacao.baixar_retencao import baixar_retencao
from sonda.aplicacao.baixar_trafego import baixar_trafego
from sonda.aplicacao.portas import (
    FonteAnalytics,
    RelatoriosDoAlcance,
    RepositorioAlcance,
    RepositorioDesempenho,
    RepositorioRetencao,
    RepositorioTrafego,
)
from sonda.dominio.erros import ErroSonda

LIMITE_DE_VIDEOS = 10  # os mais vistos; cada vídeo custa duas consultas à Analytics API

Progresso = Callable[[str], None]


@dataclass(frozen=True)
class Falha:
    etapa: str  # "retenção" ou "fontes de tráfego"
    video_id: str
    mensagem: str


@dataclass(frozen=True)
class ResultadoAtualizacao:
    alcance: ResultadoDownload
    desempenho: ResultadoDesempenho
    videos: int  # vídeos tentados na retenção e nas fontes
    videos_fora_do_limite: int
    retencoes: int  # curvas baixadas com sucesso
    fontes: int  # relatórios de fontes baixados com sucesso
    falhas: list[Falha]


def atualizar_canal(
    relatorios: RelatoriosDoAlcance,
    analytics: FonteAnalytics,
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    retencao: RepositorioRetencao,
    trafego: RepositorioTrafego,
    dias: int,
    progresso: Progresso,
    limite: int = LIMITE_DE_VIDEOS,
) -> ResultadoAtualizacao:
    progresso("Baixando impressões e CTR (só os dias novos)...")
    baixado = baixar_alcance(relatorios, relatorios, alcance)

    progresso("Baixando views, retenção média e inscritos...")
    resultado_desempenho = baixar_desempenho(alcance, analytics, desempenho, dias)
    inicio, fim = resultado_desempenho.inicio, resultado_desempenho.fim

    do_periodo = desempenho.carregar(inicio, fim) or []
    mais_vistos = sorted(do_periodo, key=lambda v: -v.views)
    escolhidos = [v.video_id for v in mais_vistos[:limite]]
    falhas: list[Falha] = []
    retencoes = fontes = 0
    if escolhidos:
        progresso(f"Baixando retenção e fontes de tráfego de {len(escolhidos)} vídeos...")
    for posicao, video_id in enumerate(escolhidos, start=1):
        progresso(f"  {posicao}/{len(escolhidos)} {video_id}")
        try:
            baixar_retencao(alcance, desempenho, analytics, retencao, dias, video_id)
            retencoes += 1
        except ErroSonda as erro:
            falhas.append(Falha("retenção", video_id, str(erro)))
        try:
            baixar_trafego(alcance, desempenho, analytics, trafego, dias, video_id)
            fontes += 1
        except ErroSonda as erro:
            falhas.append(Falha("fontes de tráfego", video_id, str(erro)))
    return ResultadoAtualizacao(
        alcance=baixado,
        desempenho=resultado_desempenho,
        videos=len(escolhidos),
        videos_fora_do_limite=max(len(mais_vistos) - limite, 0),
        retencoes=retencoes,
        fontes=fontes,
        falhas=falhas,
    )
