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


def e_outlier(
    video: Video,
    videos_do_canal: Sequence[Video],
    limiares: Limiares,
    agora: datetime,
) -> bool:
    """Diz se o vídeo supera o próprio canal, respeitando os limiares.

    `videos_do_canal` inclui o próprio vídeo; ele é excluído da mediana.
    Só entram na comparação os vídeos do mesmo tipo (Short com Short, longo com longo).
    """
    mesmo_tipo = [outro for outro in videos_do_canal if outro.tipo == video.tipo]
    if len(mesmo_tipo) < limiares.videos_minimos_canal:
        return False
    if agora - video.publicado_em < timedelta(days=limiares.idade_minima_dias):
        return False
    views_dos_outros = [outro.views for outro in mesmo_tipo if outro.id != video.id]
    razao = razao_outlier(video.views, views_dos_outros)
    return razao is not None and razao >= limiares.razao_minima
