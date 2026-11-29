"""Portas: o que os casos de uso precisam do mundo externo.

A infraestrutura implementa estes Protocols; os testes usam versões falsas.
"""

from collections.abc import Sequence
from typing import Protocol

from sonda.dominio.modelos import Canal, Video


class FonteVideos(Protocol):
    def videos_do_canal(self, canal_id: str) -> Sequence[Video]: ...


class FonteCanais(Protocol):
    def canal(self, canal_id: str) -> Canal: ...


class RepositorioLista(Protocol):
    def carregar(self) -> list[Canal]: ...

    def salvar(self, canais: list[Canal]) -> None: ...
