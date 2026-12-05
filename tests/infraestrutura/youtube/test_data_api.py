from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from sonda.dominio.modelos import Canal, Video
from sonda.dominio.tipo_video import TipoVideo
from sonda.infraestrutura.youtube.data_api import (
    CanalNaoEncontrado,
    FonteDataApi,
    converter_duracao,
    converter_video,
)


def _item_da_api(
    id: str = "abc123",
    duracao: str = "PT12M3S",
    ao_vivo: str = "none",
) -> dict[str, Any]:
    """Item no formato da resposta de videos.list (part=snippet,contentDetails,statistics)."""
    return {
        "kind": "youtube#video",
        "id": id,
        "snippet": {
            "publishedAt": "2026-10-01T15:30:00Z",
            "channelId": "UCcanal",
            "channelTitle": "Arquivo Proibido",
            "title": "O Necronomicon existe?",
            "liveBroadcastContent": ao_vivo,
        },
        "contentDetails": {"duration": duracao},
        "statistics": {"viewCount": "15230", "likeCount": "900", "commentCount": "45"},
    }


@pytest.mark.parametrize(
    ("iso", "esperado"),
    [
        ("PT45S", timedelta(seconds=45)),
        ("PT12M3S", timedelta(minutes=12, seconds=3)),
        ("PT1H2M3S", timedelta(hours=1, minutes=2, seconds=3)),
        ("PT1H", timedelta(hours=1)),
        ("P1DT2H", timedelta(days=1, hours=2)),
        ("P0D", timedelta(0)),
    ],
)
def test_converte_duracao_iso_8601(iso: str, esperado: timedelta) -> None:
    assert converter_duracao(iso) == esperado


def test_duracao_invalida_levanta_erro() -> None:
    with pytest.raises(ValueError, match="12 minutos"):
        converter_duracao("12 minutos")


def test_converte_item_da_api_em_video() -> None:
    assert converter_video(_item_da_api()) == Video(
        id="abc123",
        canal_id="UCcanal",
        views=15230,
        publicado_em=datetime(2026, 10, 1, 15, 30, tzinfo=UTC),
        tipo=TipoVideo.LONGO,
        titulo="O Necronomicon existe?",
        canal_nome="Arquivo Proibido",
        duracao=timedelta(minutes=12, seconds=3),
    )


def test_video_curto_vira_short() -> None:
    video = converter_video(_item_da_api(duracao="PT45S"))
    assert video is not None
    assert video.tipo is TipoVideo.SHORT


@pytest.mark.parametrize("ao_vivo", ["live", "upcoming"])
def test_transmissao_ao_vivo_ou_agendada_fica_de_fora(ao_vivo: str) -> None:
    assert converter_video(_item_da_api(duracao="P0D", ao_vivo=ao_vivo)) is None


class TransporteFalso:
    """Responde como a Data API, sem rede. Registra cada chamada (recurso, parâmetros)."""

    def __init__(
        self,
        ids_por_pagina: list[list[str]],
        ids_ao_vivo: frozenset[str] = frozenset(),
        inscritos: dict[str, int | None] | None = None,
    ):
        self._ids_por_pagina = ids_por_pagina
        self._ids_ao_vivo = ids_ao_vivo
        self._inscritos = inscritos or {}
        self.chamadas: list[tuple[str, dict[str, Any]]] = []

    def listar(self, recurso: str, **parametros: Any) -> dict[str, Any]:
        self.chamadas.append((recurso, parametros))
        return getattr(self, f"_{recurso}")(parametros)

    def _channels(self, parametros: dict[str, Any]) -> dict[str, Any]:
        if parametros["part"] == "statistics":
            return self._canais_com_estatisticas(parametros["id"].split(","))
        uploads = {"relatedPlaylists": {"uploads": "UUcanal"}}
        canal = {
            "id": parametros["id"],
            "snippet": {"title": "Arquivo Proibido"},
            "contentDetails": uploads,
        }
        return {"items": [canal]}

    def _canais_com_estatisticas(self, ids: list[str]) -> dict[str, Any]:
        """Canal fora do mapa não volta (como na API); inscritos None = contagem oculta."""
        itens = []
        for id in ids:
            if id not in self._inscritos:
                continue
            inscritos = self._inscritos[id]
            estatisticas: dict[str, Any] = {"hiddenSubscriberCount": inscritos is None}
            if inscritos is not None:
                estatisticas["subscriberCount"] = str(inscritos)
            itens.append({"id": id, "statistics": estatisticas})
        return {"items": itens}

    def _playlistItems(self, parametros: dict[str, Any]) -> dict[str, Any]:
        pagina = int(parametros.get("pageToken") or 0)
        resposta: dict[str, Any] = {
            "items": [{"contentDetails": {"videoId": id}} for id in self._ids_por_pagina[pagina]]
        }
        if pagina + 1 < len(self._ids_por_pagina):
            resposta["nextPageToken"] = str(pagina + 1)
        return resposta

    def _videos(self, parametros: dict[str, Any]) -> dict[str, Any]:
        ids = parametros["id"].split(",")
        return {
            "items": [
                _item_da_api(id, ao_vivo="live" if id in self._ids_ao_vivo else "none")
                for id in ids
            ]
        }


def _chamadas_de(transporte: TransporteFalso, recurso: str) -> list[dict[str, Any]]:
    return [parametros for nome, parametros in transporte.chamadas if nome == recurso]


def test_le_todos_os_videos_do_canal_seguindo_as_paginas() -> None:
    transporte = TransporteFalso([["v1", "v2"], ["v3"]])
    videos = FonteDataApi(transporte).videos_do_canal("UCcanal")
    assert [video.id for video in videos] == ["v1", "v2", "v3"]
    assert _chamadas_de(transporte, "playlistItems")[0]["playlistId"] == "UUcanal"


def test_busca_detalhes_em_lotes_de_50() -> None:
    ids = [f"v{i}" for i in range(120)]
    transporte = TransporteFalso([ids[:50], ids[50:100], ids[100:]])
    FonteDataApi(transporte).videos_do_canal("UCcanal")
    lotes = [parametros["id"].split(",") for parametros in _chamadas_de(transporte, "videos")]
    assert [len(lote) for lote in lotes] == [50, 50, 20]


def test_transmissoes_ao_vivo_ficam_de_fora() -> None:
    transporte = TransporteFalso([["v1", "live1", "v2"]], ids_ao_vivo=frozenset({"live1"}))
    videos = FonteDataApi(transporte).videos_do_canal("UCcanal")
    assert [video.id for video in videos] == ["v1", "v2"]


def test_canal_inexistente_explica_qual_e() -> None:
    class SemCanal(TransporteFalso):
        def _channels(self, parametros: dict[str, Any]) -> dict[str, Any]:
            return {"items": []}

    with pytest.raises(CanalNaoEncontrado, match="UCsumiu"):
        FonteDataApi(SemCanal([[]])).videos_do_canal("UCsumiu")


def test_busca_o_nome_do_canal() -> None:
    transporte = TransporteFalso([[]])
    assert FonteDataApi(transporte).canal("UCcanal") == Canal("UCcanal", "Arquivo Proibido")
    assert _chamadas_de(transporte, "channels") == [{"part": "snippet", "id": "UCcanal"}]


def test_buscar_canal_inexistente_explica_qual_e() -> None:
    class SemCanal(TransporteFalso):
        def _channels(self, parametros: dict[str, Any]) -> dict[str, Any]:
            return {"items": []}

    with pytest.raises(CanalNaoEncontrado, match="UCsumiu"):
        FonteDataApi(SemCanal([[]])).canal("UCsumiu")


def test_busca_videos_por_id_em_lotes_de_50_sem_as_transmissoes() -> None:
    ids = [f"v{i}" for i in range(120)]
    transporte = TransporteFalso([[]], ids_ao_vivo=frozenset({"v7"}))
    videos = FonteDataApi(transporte).videos_por_ids(ids)
    lotes = [parametros["id"].split(",") for parametros in _chamadas_de(transporte, "videos")]
    assert [len(lote) for lote in lotes] == [50, 50, 20]
    assert len(videos) == 119
    assert "v7" not in [video.id for video in videos]


def test_busca_inscritos_dos_canais_em_lotes_de_50() -> None:
    inscritos = {f"UC{i}": 100 + i for i in range(120)}
    transporte = TransporteFalso([[]], inscritos=inscritos)
    assert FonteDataApi(transporte).inscritos_dos_canais(list(inscritos)) == inscritos
    chamadas = _chamadas_de(transporte, "channels")
    assert [len(parametros["id"].split(",")) for parametros in chamadas] == [50, 50, 20]
    assert {parametros["part"] for parametros in chamadas} == {"statistics"}


def test_inscritos_ocultos_ou_canal_que_a_api_nao_devolve_viram_none() -> None:
    transporte = TransporteFalso([[]], inscritos={"UCa": 1500, "UCoculto": None})
    resultado = FonteDataApi(transporte).inscritos_dos_canais(["UCa", "UCoculto", "UCsumiu"])
    assert resultado == {"UCa": 1500, "UCoculto": None, "UCsumiu": None}
