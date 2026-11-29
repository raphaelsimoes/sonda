"""Fonte de busca pela YouTube Data API v3 (search.list: balde de cota próprio, 100 por dia)."""

from datetime import UTC, datetime
from typing import Any

from sonda.dominio.aparicoes import Achado
from sonda.dominio.janelas import Janela
from sonda.dominio.palavras import Idioma
from sonda.infraestrutura.youtube.data_api import ITENS_POR_CHAMADA, TransporteDataApi


class FonteBuscaDataApi:
    """Implementa a porta FonteBusca. Cada chamada é 1 busca; lê só a primeira página."""

    def __init__(self, transporte: TransporteDataApi) -> None:
        self._transporte = transporte

    def buscar(self, termo: str, idioma: Idioma, janela: Janela | None = None) -> list[Achado]:
        # Sem order: a relevância dentro de cada janela deixa canais pequenos aparecerem;
        # order=viewCount traria só os gigantes. relevanceLanguage dá preferência ao idioma,
        # sem excluir os outros (canais bilíngues continuam aparecendo).
        parametros: dict[str, Any] = {
            "part": "snippet",
            "q": termo,
            "type": "video",
            "maxResults": ITENS_POR_CHAMADA,
            "relevanceLanguage": idioma.value,
        }
        if janela is not None:
            parametros["publishedAfter"] = _rfc3339(janela.inicio)
            parametros["publishedBefore"] = _rfc3339(janela.fim)
        resposta = self._transporte.listar("search", **parametros)
        return [
            Achado(item["id"]["videoId"], item["snippet"]["channelId"])
            for item in resposta.get("items", [])
            if "videoId" in item["id"]
        ]


def _rfc3339(instante: datetime) -> str:
    return instante.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
