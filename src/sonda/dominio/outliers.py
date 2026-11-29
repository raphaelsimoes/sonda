"""Regras puras de outlier: quanto um vídeo supera o normal do próprio canal."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median

from sonda.dominio.modelos import Video


@dataclass(frozen=True)
class Limiares:
    razao_minima: float
    idade_minima_dias: int
    videos_minimos_canal: int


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


def razao_no_canal(video: Video, videos_do_canal: Sequence[Video]) -> float | None:
    """Razão do vídeo contra os outros vídeos do mesmo tipo no canal.

    `videos_do_canal` pode incluir o próprio vídeo; ele é excluído da mediana.
    """
    views_dos_outros = [
        outro.views
        for outro in videos_do_canal
        if outro.tipo == video.tipo and outro.id != video.id
    ]
    return razao_outlier(video.views, views_dos_outros)


def razao_se_outlier(
    video: Video,
    videos_do_canal: Sequence[Video],
    limiares: Limiares,
    agora: datetime,
) -> float | None:
    """Razão do vídeo se ele for outlier pelos limiares; senão, None.

    O mínimo de vídeos conta só os do mesmo tipo, incluindo o próprio vídeo.
    """
    total_do_tipo = sum(1 for outro in videos_do_canal if outro.tipo == video.tipo)
    if total_do_tipo < limiares.videos_minimos_canal:
        return None
    if agora - video.publicado_em < timedelta(days=limiares.idade_minima_dias):
        return None
    razao = razao_no_canal(video, videos_do_canal)
    if razao is None or razao < limiares.razao_minima:
        return None
    return razao


def e_outlier(
    video: Video,
    videos_do_canal: Sequence[Video],
    limiares: Limiares,
    agora: datetime,
) -> bool:
    """Diz se o vídeo supera o próprio canal, respeitando os limiares."""
    return razao_se_outlier(video, videos_do_canal, limiares, agora) is not None
