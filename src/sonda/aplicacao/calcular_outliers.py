"""Caso de uso: achar os outliers dos canais da lista de acompanhamento."""

from collections.abc import Sequence
from datetime import datetime

from sonda.aplicacao.portas import FonteVideos
from sonda.dominio.modelos import Outlier
from sonda.dominio.outliers import Limiares, razao_se_outlier


def calcular_outliers(
    fonte: FonteVideos,
    canais: Sequence[str],
    limiares: Limiares,
    agora: datetime,
) -> list[Outlier]:
    """Outliers de todos os canais pedidos, da maior para a menor razão."""
    outliers: list[Outlier] = []
    for canal_id in canais:
        videos = fonte.videos_do_canal(canal_id)
        for video in videos:
            razao = razao_se_outlier(video, videos, limiares, agora)
            if razao is not None:
                outliers.append(Outlier(video, razao))
    return sorted(outliers, key=lambda outlier: outlier.razao, reverse=True)
