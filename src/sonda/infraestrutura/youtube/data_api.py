"""Fonte de vídeos pela YouTube Data API v3 (chave de API, sem login)."""

import re
from collections.abc import Iterator, Sequence
from datetime import datetime, timedelta
from typing import Any, Protocol

from sonda.dominio.erros import ErroSonda
from sonda.dominio.modelos import Canal, Video
from sonda.dominio.tipo_video import classificar_tipo

ITENS_POR_CHAMADA = 50  # máximo da API em playlistItems.list e videos.list

_DURACAO_ISO = re.compile(
    r"^P(?:(?P<dias>\d+)D)?"
    r"(?:T(?:(?P<horas>\d+)H)?(?:(?P<minutos>\d+)M)?(?:(?P<segundos>\d+)S)?)?$"
)


def converter_duracao(iso: str) -> timedelta:
    """Converte a duração ISO 8601 da API (ex.: PT12M3S) em timedelta."""
    encontrado = _DURACAO_ISO.match(iso)
    if encontrado is None:
        raise ValueError(f"Duração fora do formato ISO 8601: {iso!r}")
    partes = {nome: int(valor or 0) for nome, valor in encontrado.groupdict().items()}
    return timedelta(
        days=partes["dias"],
        hours=partes["horas"],
        minutes=partes["minutos"],
        seconds=partes["segundos"],
    )


def converter_video(item: dict[str, Any]) -> Video | None:
    """Converte um item de videos.list em Video; transmissões ao vivo ou agendadas ficam de fora."""
    snippet = item["snippet"]
    if snippet["liveBroadcastContent"] != "none":
        return None
    publicado_em = datetime.fromisoformat(snippet["publishedAt"])
    duracao = converter_duracao(item["contentDetails"]["duration"])
    return Video(
        id=item["id"],
        canal_id=snippet["channelId"],
        views=int(item["statistics"]["viewCount"]),
        publicado_em=publicado_em,
        tipo=classificar_tipo(duracao, publicado_em),
        titulo=snippet["title"],
        canal_nome=snippet["channelTitle"],
    )


def _em_lotes(ids: Sequence[str]) -> Iterator[Sequence[str]]:
    for inicio in range(0, len(ids), ITENS_POR_CHAMADA):
        yield ids[inicio : inicio + ITENS_POR_CHAMADA]


class CanalNaoEncontrado(ErroSonda):
    """O canal pedido não existe ou não é público."""


class TransporteDataApi(Protocol):
    """Faz uma chamada `<recurso>.list` na Data API e devolve o JSON da resposta."""

    def listar(self, recurso: str, **parametros: Any) -> dict[str, Any]: ...


class FonteDataApi:
    """Implementa as portas FonteVideos e FonteCanais lendo os uploads (sem search.list)."""

    def __init__(self, transporte: TransporteDataApi) -> None:
        self._transporte = transporte

    def videos_do_canal(self, canal_id: str) -> list[Video]:
        return self.videos_por_ids(list(self._ids_dos_uploads(self._playlist_de_uploads(canal_id))))

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        videos: list[Video] = []
        for lote in _em_lotes(ids):
            videos.extend(self._detalhes(lote))
        return videos

    def inscritos_dos_canais(self, canal_ids: Sequence[str]) -> dict[str, int | None]:
        """Inscritos por canal; None quando a contagem é oculta ou a API não devolve o canal."""
        inscritos: dict[str, int | None] = {canal_id: None for canal_id in canal_ids}
        for lote in _em_lotes(canal_ids):
            resposta = self._transporte.listar("channels", part="statistics", id=",".join(lote))
            for item in resposta.get("items", []):
                estatisticas = item["statistics"]
                if not estatisticas.get("hiddenSubscriberCount"):
                    inscritos[item["id"]] = int(estatisticas["subscriberCount"])
        return inscritos

    def canal(self, canal_id: str) -> Canal:
        item = self._buscar_canal(canal_id, part="snippet")
        return Canal(id=canal_id, nome=item["snippet"]["title"])

    def _playlist_de_uploads(self, canal_id: str) -> str:
        item = self._buscar_canal(canal_id, part="contentDetails")
        return item["contentDetails"]["relatedPlaylists"]["uploads"]

    def _buscar_canal(self, canal_id: str, part: str) -> dict[str, Any]:
        resposta = self._transporte.listar("channels", part=part, id=canal_id)
        if not resposta.get("items"):
            raise CanalNaoEncontrado(f"Canal não encontrado na Data API: {canal_id}")
        return resposta["items"][0]

    def _ids_dos_uploads(self, playlist_id: str) -> Iterator[str]:
        parametros: dict[str, Any] = {
            "part": "contentDetails",
            "playlistId": playlist_id,
            "maxResults": ITENS_POR_CHAMADA,
        }
        while True:
            resposta = self._transporte.listar("playlistItems", **parametros)
            for item in resposta["items"]:
                yield item["contentDetails"]["videoId"]
            if "nextPageToken" not in resposta:
                return
            parametros["pageToken"] = resposta["nextPageToken"]

    def _detalhes(self, ids: Sequence[str]) -> Iterator[Video]:
        resposta = self._transporte.listar(
            "videos", part="snippet,contentDetails,statistics", id=",".join(ids)
        )
        for item in resposta["items"]:
            video = converter_video(item)
            if video is not None:
                yield video
