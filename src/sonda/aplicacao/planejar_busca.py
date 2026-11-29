"""Quantas buscas uma varredura vai gastar e se cabem no saldo do dia.

A `search.list` tem cota própria e pequena (100 por dia, conferido no Console em
29/11/2026); por isso a conta aparece antes de rodar e a varredura para antes de estourar.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sonda.dominio.erros import ErroSonda
from sonda.dominio.janelas import Janela
from sonda.dominio.palavras import Palavra


class CotaDeBuscaInsuficiente(ErroSonda):
    """A varredura gastaria mais buscas do que as que restam."""


@dataclass(frozen=True)
class PlanoBusca:
    buscas: int
    disponiveis: int | None

    @property
    def cabe(self) -> bool:
        return self.disponiveis is None or self.buscas <= self.disponiveis

    def exigir_que_caiba(self) -> None:
        if not self.cabe:
            raise CotaDeBuscaInsuficiente(
                f"A varredura gastaria {self.buscas} buscas e só restam {self.disponiveis} "
                "hoje. Reduza o período, aumente o tamanho da janela ou use menos palavras."
            )


def planejar_busca(
    palavras: Sequence[Palavra],
    janelas: Sequence[Janela],
    buscas_disponiveis: int | None,
) -> PlanoBusca:
    """Cada palavra é buscada em cada janela (ou uma vez, sem janelas): 1 busca por consulta.

    Só a primeira página de resultados é lida; página extra contaria como nova busca.
    `buscas_disponiveis=None` significa sem teto.
    """
    return PlanoBusca(len(palavras) * max(len(janelas), 1), buscas_disponiveis)
