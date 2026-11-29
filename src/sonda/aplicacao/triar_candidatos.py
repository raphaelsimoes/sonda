"""Caso de uso: triar os vídeos achados na busca pela razão views ÷ inscritos."""

from collections.abc import Collection, Mapping, Sequence
from datetime import datetime

from sonda.aplicacao.portas import FonteCandidatos
from sonda.dominio.triagem import Triagem, triar


def triar_candidatos(
    fonte: FonteCandidatos,
    video_ids: Sequence[str],
    idade_minima_dias: int,
    agora: datetime,
    canais_ignorados: Collection[str] = (),
    termos_por_canal: Mapping[str, tuple[str, ...]] | None = None,
    minimo_termos: int = 1,
) -> Triagem:
    """Lê os vídeos e os inscritos dos canais deles (sem ler o histórico) e ranqueia.

    Canais já conhecidos (na lista ou com decisão) e canais que apareceram em menos termos
    que o mínimo ficam de fora antes de consultar os inscritos, para não gastar cota com eles.
    """
    termos = termos_por_canal or {}
    videos = [
        video
        for video in fonte.videos_por_ids(video_ids)
        if video.canal_id not in canais_ignorados
        and (minimo_termos <= 1 or len(termos.get(video.canal_id, ())) >= minimo_termos)
    ]
    canal_ids = list(dict.fromkeys(video.canal_id for video in videos))
    inscritos = fonte.inscritos_dos_canais(canal_ids) if canal_ids else {}
    return triar(videos, inscritos, idade_minima_dias, agora, termos, minimo_termos)
