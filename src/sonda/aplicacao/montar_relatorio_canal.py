"""Caso de uso: montar o relatório do canal só lendo o que já está guardado.

O período é o do alcance guardado. Retenção e fontes aparecem só para os vídeos já baixados;
os títulos e as durações vêm da Data API numa chamada só, e, se ela falhar, os números saem
do mesmo jeito, com o ID no lugar do título.
"""

from datetime import datetime

from sonda.aplicacao.portas import (
    FonteDetalhesDeVideos,
    RepositorioAlcance,
    RepositorioDesempenho,
    RepositorioRetencao,
    RepositorioTrafego,
)
from sonda.aplicacao.ver_alcance import SemAlcanceGuardado, buscar_videos, titulo_sem_dados
from sonda.aplicacao.ver_funil import ordem_do_funil
from sonda.dominio.periodo_guardado import periodo_dos_dados
from sonda.dominio.relatorio_canal import RelatorioCanal, VideoDoRelatorio
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS, resumir_alcance


def montar_relatorio_canal(
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    retencao: RepositorioRetencao,
    trafego: RepositorioTrafego,
    fonte_de_titulos: FonteDetalhesDeVideos,
    dias: int,
    agora: datetime,
    limite_poucos_dados: int = LIMITE_POUCOS_DADOS,
) -> RelatorioCanal:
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
    ids.sort(key=lambda i: ordem_do_funil(resumos.get(i), desempenhos.get(i), i))
    detalhes, disponiveis = buscar_videos(ids, fonte_de_titulos)
    videos = [
        VideoDoRelatorio(
            video_id=i,
            titulo=detalhes[i].titulo if i in detalhes else titulo_sem_dados(i, disponiveis),
            duracao=detalhes[i].duracao if i in detalhes else None,
            alcance=resumos.get(i),
            desempenho=desempenhos.get(i),
            retencao=retencao.carregar(i, inicio, fim),
            trafego=trafego.carregar(i, inicio, fim),
        )
        for i in ids
    ]
    primeiro = min((l.dia for l in linhas), default=None)
    return RelatorioCanal(agora, inicio, fim, videos, disponiveis, baixado is not None, primeiro)
