"""Controle do consumo diário da cota de busca, entre uma execução e outra."""

from collections.abc import Callable
from datetime import datetime

from sonda.aplicacao.portas import FonteBusca, RegistroConsumo
from sonda.dominio.aparicoes import Achado
from sonda.dominio.dia_da_cota import dia_da_cota
from sonda.dominio.janelas import Janela
from sonda.dominio.palavras import Idioma


def buscas_disponiveis(
    registro: RegistroConsumo,
    limite_diario: int,
    margem_seguranca: float,
    agora: datetime,
) -> int:
    """Buscas que ainda podem ser feitas hoje, guardando a margem de segurança.

    Com limite 100 e margem 0,10, o teto é 90. O dia é o da cota (horário do Pacífico).
    """
    teto = limite_diario - round(limite_diario * margem_seguranca)
    return max(0, teto - registro.buscas_do_dia(dia_da_cota(agora)))


class FonteBuscaContada:
    """Decorador de FonteBusca que registra cada busca no consumo do dia.

    Conta mesmo a chamada que falha, porque ela também gasta cota.
    """

    def __init__(
        self,
        fonte: FonteBusca,
        registro: RegistroConsumo,
        relogio: Callable[[], datetime],
    ) -> None:
        self._fonte = fonte
        self._registro = registro
        self._relogio = relogio

    def buscar(self, termo: str, idioma: Idioma, janela: Janela | None = None) -> list[Achado]:
        try:
            return self._fonte.buscar(termo, idioma, janela)
        finally:
            self._registro.somar_buscas(dia_da_cota(self._relogio()), 1)
