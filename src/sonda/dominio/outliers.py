"""Regras puras de outlier: quanto um vídeo supera o normal do próprio canal."""

from collections.abc import Sequence
from statistics import median


def razao_outlier(views: int, views_dos_outros: Sequence[int]) -> float | None:
    """Views do vídeo ÷ mediana de views dos outros vídeos do canal.

    Retorna None quando não há base de comparação (sem outros vídeos ou mediana zero).
    """
    if not views_dos_outros:
        return None
    mediana = median(views_dos_outros)
    if mediana == 0:
        return None
    return views / mediana
