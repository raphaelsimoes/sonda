from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sonda.aplicacao.triar_candidatos import triar_candidatos
from sonda.dominio.modelos import Video
from sonda.dominio.tipo_video import TipoVideo

AGORA = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def _video(id: str, canal_id: str, views: int) -> Video:
    return Video(
        id=id,
        canal_id=canal_id,
        views=views,
        publicado_em=AGORA - timedelta(days=30),
        tipo=TipoVideo.LONGO,
        titulo=f"Vídeo {id}",
        canal_nome=f"Canal {canal_id}",
    )


class FonteCandidatosFalsa:
    def __init__(self, videos: list[Video], inscritos: dict[str, int | None]) -> None:
        self._videos = videos
        self._inscritos = inscritos
        self.canais_consultados: list[Sequence[str]] = []

    def videos_por_ids(self, ids: Sequence[str]) -> list[Video]:
        return [video for video in self._videos if video.id in ids]

    def inscritos_dos_canais(self, canal_ids: Sequence[str]) -> dict[str, int | None]:
        self.canais_consultados.append(list(canal_ids))
        return {canal_id: self._inscritos.get(canal_id) for canal_id in canal_ids}


def test_rankeia_os_canais_dos_videos_achados_pela_razao() -> None:
    fonte = FonteCandidatosFalsa(
        [_video("v1", "A", 2000), _video("v2", "B", 9000)], {"A": 1000, "B": 1000}
    )
    triagem = triar_candidatos(fonte, ["v1", "v2"], idade_minima_dias=14, agora=AGORA)
    assert [item.video.id for item in triagem.longos] == ["v2", "v1"]


def test_consulta_cada_canal_uma_so_vez() -> None:
    fonte = FonteCandidatosFalsa(
        [_video("v1", "A", 2000), _video("v2", "A", 3000)], {"A": 1000}
    )
    triar_candidatos(fonte, ["v1", "v2"], idade_minima_dias=14, agora=AGORA)
    assert fonte.canais_consultados == [["A"]]


def test_sem_videos_nao_gasta_cota_com_canais() -> None:
    fonte = FonteCandidatosFalsa([], {})
    triagem = triar_candidatos(fonte, [], idade_minima_dias=14, agora=AGORA)
    assert triagem.longos == []
    assert fonte.canais_consultados == []


def test_canais_ignorados_nao_sao_consultados_nem_entram_no_ranking() -> None:
    fonte = FonteCandidatosFalsa(
        [_video("v1", "A", 2000), _video("v2", "B", 9000)], {"A": 1000, "B": 1000}
    )
    triagem = triar_candidatos(
        fonte, ["v1", "v2"], idade_minima_dias=14, agora=AGORA, canais_ignorados={"A"}
    )
    assert fonte.canais_consultados == [["B"]]
    assert [item.video.id for item in triagem.longos] == ["v2"]


def test_se_todos_os_canais_sao_ignorados_nao_gasta_cota_com_canais() -> None:
    fonte = FonteCandidatosFalsa([_video("v1", "A", 2000)], {"A": 1000})
    triagem = triar_candidatos(
        fonte, ["v1"], idade_minima_dias=14, agora=AGORA, canais_ignorados={"A"}
    )
    assert triagem.longos == []
    assert fonte.canais_consultados == []


def test_leva_os_termos_de_cada_canal_para_o_ranking() -> None:
    fonte = FonteCandidatosFalsa([_video("v1", "A", 2000)], {"A": 1000})
    triagem = triar_candidatos(
        fonte,
        ["v1"],
        idade_minima_dias=14,
        agora=AGORA,
        termos_por_canal={"A": ("lovecraft", "cthulhu")},
    )
    assert triagem.longos[0].termos == ("lovecraft", "cthulhu")


def test_minimo_de_termos_corta_o_ruido_antes_de_gastar_cota_com_inscritos() -> None:
    fonte = FonteCandidatosFalsa(
        [_video("v1", "A", 2000), _video("v2", "B", 9000)], {"A": 1000, "B": 1000}
    )
    triagem = triar_candidatos(
        fonte,
        ["v1", "v2"],
        idade_minima_dias=14,
        agora=AGORA,
        termos_por_canal={"A": ("x", "y"), "B": ("x",)},
        minimo_termos=2,
    )
    assert [item.video.id for item in triagem.longos] == ["v1"]
    assert fonte.canais_consultados == [["A"]]
