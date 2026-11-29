"""Dados de um relatório de outliers, prontos para virar Markdown e CSV."""

from dataclasses import dataclass
from datetime import datetime

from sonda.dominio.modelos import Canal, Outlier
from sonda.dominio.outliers import Limiares


@dataclass(frozen=True)
class RelatorioOutliers:
    gerado_em: datetime
    limiares: Limiares
    canais: list[Canal]
    outliers: list[Outlier]
