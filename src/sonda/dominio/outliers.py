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
    vizinhos: int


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


def razao_no_canal(
    video: Video, videos_do_canal: Sequence[Video], vizinhos: int
) -> float | None:
    """Razão do vídeo contra os `vizinhos` vídeos do mesmo tipo publicados mais perto no tempo.

    Comparar com a própria época evita que vídeos antigos (com mais tempo para juntar views)
    ou de uma fase forte do canal pareçam outliers. O próprio vídeo fica fora da mediana.
    """
    outros = [
        outro
        for outro in videos_do_canal
        if outro.tipo == video.tipo and outro.id != video.id
    ]
    mais_proximos = sorted(outros, key=lambda outro: abs(outro.publicado_em - video.publicado_em))
    return razao_outlier(video.views, [outro.views for outro in mais_proximos[:vizinhos]])


def razao_se_outlier(
    video: Video,
    videos_do_canal: Sequence[Video],
    limiares: Limiares,
    agora: datetime,
) -> float | None:
    """Razão do vídeo se ele for outlier pelos limiares; senão, None.

    Vídeos mais novos que a idade mínima não entram nem como alvo nem como base,
    porque ainda não tiveram tempo de juntar views.
    O mínimo de vídeos conta só os maduros do mesmo tipo, incluindo o próprio vídeo.
    """
    idade_minima = timedelta(days=limiares.idade_minima_dias)
    if agora - video.publicado_em < idade_minima:
        return None
    maduros_do_tipo = [
        outro
        for outro in videos_do_canal
        if outro.tipo == video.tipo and agora - outro.publicado_em >= idade_minima
    ]
    if len(maduros_do_tipo) < limiares.videos_minimos_canal:
        return None
    razao = razao_no_canal(video, maduros_do_tipo, limiares.vizinhos)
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
