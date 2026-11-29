"""Caso de uso: triar os vídeos achados na busca pela razão views ÷ inscritos."""

from collections.abc import Collection, Sequence
from datetime import datetime

from sonda.aplicacao.portas import FonteCandidatos
from sonda.dominio.triagem import Triagem, triar


def triar_candidatos(
    fonte: FonteCandidatos,
    video_ids: Sequence[str],
    idade_minima_dias: int,
    agora: datetime,
    canais_ignorados: Collection[str] = (),
) -> Triagem:
    """Lê os vídeos e os inscritos dos canais deles (sem ler o histórico) e ranqueia.

    Canais já conhecidos (na lista ou com decisão) ficam de fora antes de consultar os
    inscritos, para não gastar cota com eles.
    """
    videos = [
        video
        for video in fonte.videos_por_ids(video_ids)
        if video.canal_id not in canais_ignorados
    ]
    canal_ids = list(dict.fromkeys(video.canal_id for video in videos))
    inscritos = fonte.inscritos_dos_canais(canal_ids) if canal_ids else {}
    return triar(videos, inscritos, idade_minima_dias, agora)
