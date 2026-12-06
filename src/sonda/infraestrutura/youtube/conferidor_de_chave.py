"""Confere uma chave da Data API com uma consulta de 1 unidade de cota."""

from collections.abc import Callable

from sonda.aplicacao.configurar_app import ChaveInvalida
from sonda.infraestrutura.youtube.data_api import TransporteDataApi
from sonda.infraestrutura.youtube.transporte import CotaEsgotada, ErroDataApi, TransporteGoogle

# Canal público e oficial (Google for Developers): existe sempre, então só a chave pode falhar.
CANAL_DE_TESTE = "UC_x5XG1OV2P6uZZ5FSM9Ttw"


class ConferidorDeChaveDataApi:
    """Implementa ConferidorDeChave: chave recusada vira orientação, sem repetir a chave."""

    def __init__(
        self, fabricar_transporte: Callable[[str], TransporteDataApi] = TransporteGoogle.com_chave
    ) -> None:
        self._fabricar_transporte = fabricar_transporte

    def conferir(self, chave: str) -> None:
        try:
            self._fabricar_transporte(chave).listar("channels", part="id", id=CANAL_DE_TESTE)
        except CotaEsgotada:
            raise  # a cota acabou: a chave pode estar boa
        except ErroDataApi as erro:
            raise ChaveInvalida(
                "A Data API recusou a chave. Confira se você copiou a chave inteira e se a "
                "YouTube Data API v3 está ativada no projeto do Google Cloud. "
                f"({_sem_a_chave(str(erro), chave)})"
            ) from None


def _sem_a_chave(texto: str, chave: str) -> str:
    return texto.replace(chave, "***")
