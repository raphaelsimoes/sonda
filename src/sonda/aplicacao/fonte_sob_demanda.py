"""Fonte de detalhes de vídeos que só é montada (e só lê a chave) quando alguém pede títulos."""

from collections.abc import Callable, Sequence

from sonda.aplicacao.portas import FonteDetalhesDeVideos
from sonda.dominio.modelos import Video


class FonteDetalhesSobDemanda:
    """Implementa FonteDetalhesDeVideos.

    Montar a fonte real exige a chave da Data API. Montá-la só no primeiro pedido deixa as telas
    que usam títulos mostrarem os números mesmo sem chave, e sem gastar cota quando não há o que buscar.
    Se a montagem falhar, nada fica guardado: o próximo pedido tenta de novo.
    """

    def __init__(self, montar: Callable[[], FonteDetalhesDeVideos]) -> None:
        self._montar = montar
        self._fonte: FonteDetalhesDeVideos | None = None

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        if self._fonte is None:
            self._fonte = self._montar()
        return self._fonte.videos_por_ids(ids)
