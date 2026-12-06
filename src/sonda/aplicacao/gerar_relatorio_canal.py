"""Caso de uso: montar o relatório do canal e mandar gravá-lo (.md e .csv)."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sonda.aplicacao.montar_relatorio_canal import montar_relatorio_canal
from sonda.aplicacao.portas import (
    FonteDetalhesDeVideos,
    GravadorRelatorioDoCanal,
    RepositorioAlcance,
    RepositorioDesempenho,
    RepositorioRetencao,
    RepositorioTrafego,
)
from sonda.dominio.relatorio_canal import RelatorioCanal
from sonda.dominio.resumo_alcance import LIMITE_POUCOS_DADOS


@dataclass(frozen=True)
class ResultadoRelatorioCanal:
    caminhos: list[Path]
    videos: int
    pendencias: int  # dados ainda não baixados, listados no próprio relatório


def gerar_relatorio_canal(
    alcance: RepositorioAlcance,
    desempenho: RepositorioDesempenho,
    retencao: RepositorioRetencao,
    trafego: RepositorioTrafego,
    fonte_de_titulos: FonteDetalhesDeVideos,
    gravador: GravadorRelatorioDoCanal,
    dias: int,
    agora: datetime,
    limite_poucos_dados: int = LIMITE_POUCOS_DADOS,
) -> ResultadoRelatorioCanal:
    relatorio = montar_relatorio_canal(
        alcance, desempenho, retencao, trafego, fonte_de_titulos, dias, agora, limite_poucos_dados
    )
    caminhos = gravador.gravar_canal(relatorio)
    return ResultadoRelatorioCanal(caminhos, len(relatorio.videos), _pendencias(relatorio))


def _pendencias(relatorio: RelatorioCanal) -> int:
    faltando = 0 if relatorio.desempenho_baixado else 1
    for video in relatorio.videos:
        faltando += relatorio.retencao_pendente(video) + relatorio.trafego_pendente(video)
    return faltando
