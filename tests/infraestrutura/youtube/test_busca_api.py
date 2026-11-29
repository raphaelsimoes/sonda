from datetime import UTC, datetime
from typing import Any

from sonda.dominio.aparicoes import Achado
from sonda.dominio.janelas import Janela
from sonda.dominio.palavras import Idioma
from sonda.infraestrutura.youtube.busca_api import FonteBuscaDataApi

JANELA = Janela(datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 4, 1, tzinfo=UTC))


def _item(video_id: str | None, canal_id: str) -> dict[str, Any]:
    """Item no formato da resposta de search.list (part=snippet, type=video)."""
    identificador: dict[str, Any] = {"kind": "youtube#video"}
    if video_id is not None:
        identificador["videoId"] = video_id
    return {"id": identificador, "snippet": {"channelId": canal_id, "title": "x"}}


class TransporteFalso:
    """Responde como a Data API, sem rede. Registra cada chamada (recurso, parâmetros)."""

    def __init__(self, itens: list[dict[str, Any]] | None = None, com_proxima: bool = False):
        self._itens = itens or []
        self._com_proxima = com_proxima
        self.chamadas: list[tuple[str, dict[str, Any]]] = []

    def listar(self, recurso: str, **parametros: Any) -> dict[str, Any]:
        self.chamadas.append((recurso, parametros))
        resposta: dict[str, Any] = {"items": self._itens}
        if self._com_proxima:
            resposta["nextPageToken"] = "PROXIMA"
        return resposta


def test_faz_uma_busca_de_videos_com_o_termo_e_o_idioma() -> None:
    transporte = TransporteFalso()
    FonteBuscaDataApi(transporte).buscar("horror cósmico", Idioma.PT)
    assert transporte.chamadas == [
        (
            "search",
            {
                "part": "snippet",
                "q": "horror cósmico",
                "type": "video",
                "maxResults": 50,
                "relevanceLanguage": "pt",
            },
        )
    ]


def test_o_idioma_ingles_vai_como_en() -> None:
    transporte = TransporteFalso()
    FonteBuscaDataApi(transporte).buscar("cosmic horror", Idioma.EN)
    assert transporte.chamadas[0][1]["relevanceLanguage"] == "en"


def test_a_janela_vira_publishedafter_e_publishedbefore_em_rfc3339() -> None:
    transporte = TransporteFalso()
    FonteBuscaDataApi(transporte).buscar("lovecraft", Idioma.PT, JANELA)
    parametros = transporte.chamadas[0][1]
    assert parametros["publishedAfter"] == "2025-01-01T00:00:00Z"
    assert parametros["publishedBefore"] == "2025-04-01T00:00:00Z"


def test_sem_janela_nao_manda_filtro_de_data() -> None:
    transporte = TransporteFalso()
    FonteBuscaDataApi(transporte).buscar("lovecraft", Idioma.PT)
    parametros = transporte.chamadas[0][1]
    assert "publishedAfter" not in parametros
    assert "publishedBefore" not in parametros


def test_nunca_ordena_por_visualizacoes_que_traz_so_os_gigantes() -> None:
    transporte = TransporteFalso()
    FonteBuscaDataApi(transporte).buscar("lovecraft", Idioma.PT, JANELA)
    assert "order" not in transporte.chamadas[0][1]


def test_devolve_video_e_canal_de_cada_resultado_na_ordem() -> None:
    transporte = TransporteFalso([_item("v1", "UCa"), _item("v2", "UCb"), _item("v3", "UCa")])
    achados = FonteBuscaDataApi(transporte).buscar("lovecraft", Idioma.PT)
    assert achados == [Achado("v1", "UCa"), Achado("v2", "UCb"), Achado("v3", "UCa")]


def test_resultado_sem_video_id_e_ignorado() -> None:
    transporte = TransporteFalso([_item(None, "UCa"), _item("v2", "UCb")])
    assert FonteBuscaDataApi(transporte).buscar("lovecraft", Idioma.PT) == [Achado("v2", "UCb")]


def test_le_so_a_primeira_pagina_porque_cada_pagina_extra_e_nova_busca() -> None:
    transporte = TransporteFalso([_item("v1", "UCa")], com_proxima=True)
    FonteBuscaDataApi(transporte).buscar("lovecraft", Idioma.PT)
    assert len(transporte.chamadas) == 1
    assert "pageToken" not in transporte.chamadas[0][1]


def test_busca_sem_resultado_devolve_lista_vazia() -> None:
    assert FonteBuscaDataApi(TransporteFalso()).buscar("lovecraft", Idioma.PT) == []
