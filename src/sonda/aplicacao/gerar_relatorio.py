"""Casos de uso: montar o relatório de outliers e mandar gravá-lo."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sonda.aplicacao.calcular_outliers import calcular_outliers
from sonda.aplicacao.portas import FonteVideos, GravadorRelatorios, RepositorioLeituraOutliers
from sonda.dominio.modelos import Canal
from sonda.dominio.outliers import Limiares
from sonda.dominio.relatorio import RelatorioOutliers


@dataclass(frozen=True)
class ResultadoRelatorio:
    caminhos: list[Path]
    quantidade: int


def montar_relatorio_outliers(
    fonte: FonteVideos,
    canais: Sequence[Canal],
    limiares: Limiares,
    agora: datetime,
) -> RelatorioOutliers:
    """Calcula os outliers dos canais (da maior razão para a menor) e junta os parâmetros."""
    outliers = calcular_outliers(fonte, [canal.id for canal in canais], limiares, agora)
    return RelatorioOutliers(agora, limiares, list(canais), outliers)


def ler_outliers(
    fonte: FonteVideos,
    canais: Sequence[Canal],
    limiares: Limiares,
    agora: datetime,
    leituras: RepositorioLeituraOutliers | None = None,
) -> RelatorioOutliers:
    """Lê os canais na API e calcula os outliers; com `leituras`, guarda como a última leitura."""
    leitura = montar_relatorio_outliers(fonte, canais, limiares, agora)
    if leituras is not None:
        leituras.salvar(leitura)
    return leitura


def gerar_relatorio_outliers(
    fonte: FonteVideos,
    gravador: GravadorRelatorios,
    canais: Sequence[Canal],
    limiares: Limiares,
    agora: datetime,
    leituras: RepositorioLeituraOutliers | None = None,
) -> ResultadoRelatorio:
    relatorio = ler_outliers(fonte, canais, limiares, agora, leituras)
    return ResultadoRelatorio(gravador.gravar_outliers(relatorio), len(relatorio.outliers))
