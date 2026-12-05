"""Escolha do vídeo para olhar em detalhe: o pedido, ou o mais visto do funil do período."""

from datetime import date

from sonda.aplicacao.portas import RepositorioDesempenho
from sonda.dominio.erros import ErroSonda


class SemDesempenhoGuardado(ErroSonda):
    """Não há desempenho baixado para o período, então não dá para saber o vídeo mais visto."""


def escolher_video(
    desempenho: RepositorioDesempenho, inicio: date, fim: date, video_id: str | None, dias: int
) -> str:
    if video_id is not None:
        return video_id
    videos = desempenho.carregar(inicio, fim)
    if not videos:
        raise SemDesempenhoGuardado(
            "Não sei qual é o vídeo mais visto: ainda não há desempenho baixado para esse período. "
            f"Rode: poetry run python -m sonda canal baixar-desempenho --dias {dias} "
            "(ou diga o vídeo com --video ID)."
        )
    return max(videos, key=lambda v: v.views).video_id
