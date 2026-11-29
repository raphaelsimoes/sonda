from datetime import UTC, datetime, timedelta

import pytest

from sonda.dominio.modelos import Canal, Video
from sonda.dominio.tipo_video import TipoVideo
from sonda.dominio.triagem import triar

AGORA = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
IDADE_MINIMA = 14


def _video(
    id: str,
    canal_id: str,
    views: int,
    dias_atras: int = 30,
    tipo: TipoVideo = TipoVideo.LONGO,
) -> Video:
    return Video(
        id=id,
        canal_id=canal_id,
        views=views,
        publicado_em=AGORA - timedelta(days=dias_atras),
        tipo=tipo,
        titulo=f"Vídeo {id}",
        canal_nome=f"Canal {canal_id}",
    )


def _triar(videos: list[Video], inscritos: dict[str, int | None]):
    return triar(videos, inscritos, IDADE_MINIMA, AGORA)


def test_razao_e_views_dividido_por_inscritos() -> None:
    triagem = _triar([_video("v1", "A", 5000)], {"A": 1000})
    assert triagem.longos[0].razao == pytest.approx(5.0)
    assert triagem.longos[0].inscritos == 1000


def test_ranking_do_maior_para_o_menor_pela_razao() -> None:
    videos = [_video("a", "A", 2000), _video("b", "B", 9000), _video("c", "C", 5000)]
    triagem = _triar(videos, {"A": 1000, "B": 1000, "C": 1000})
    assert [item.video.id for item in triagem.longos] == ["b", "c", "a"]


def test_a_razao_e_por_inscritos_e_nao_por_views_absolutas() -> None:
    # O canal pequeno com menos views absolutas fica na frente.
    videos = [_video("grande", "G", 100_000), _video("pequeno", "P", 5000)]
    triagem = _triar(videos, {"G": 1_000_000, "P": 500})
    assert [item.video.id for item in triagem.longos] == ["pequeno", "grande"]


def test_canal_com_varios_videos_aparece_uma_vez_com_o_melhor() -> None:
    videos = [_video("fraco", "A", 1000), _video("forte", "A", 8000), _video("medio", "A", 3000)]
    triagem = _triar(videos, {"A": 1000})
    assert [item.video.id for item in triagem.longos] == ["forte"]


def test_video_mais_novo_que_a_idade_minima_e_ignorado() -> None:
    videos = [_video("novo", "A", 9000, dias_atras=13), _video("velho", "A", 2000, dias_atras=14)]
    triagem = _triar(videos, {"A": 1000})
    assert [item.video.id for item in triagem.longos] == ["velho"]


def test_canal_so_com_video_novo_nao_aparece_em_lugar_nenhum() -> None:
    triagem = _triar([_video("novo", "A", 9000, dias_atras=3)], {"A": None})
    assert triagem.longos == []
    assert triagem.shorts == []
    assert triagem.sem_inscritos == []


def test_short_e_longo_tem_rankings_separados() -> None:
    videos = [
        _video("longo", "A", 2000),
        _video("short", "A", 90_000, tipo=TipoVideo.SHORT),
    ]
    triagem = _triar(videos, {"A": 1000})
    assert [item.video.id for item in triagem.longos] == ["longo"]
    assert [item.video.id for item in triagem.shorts] == ["short"]


@pytest.mark.parametrize("inscritos", [None, 0])
def test_inscritos_ocultos_ou_zero_ficam_fora_do_ranking(inscritos: int | None) -> None:
    triagem = _triar([_video("v1", "A", 5000)], {"A": inscritos})
    assert triagem.longos == []
    assert triagem.sem_inscritos == [Canal(id="A", nome="Canal A")]


def test_canal_ausente_do_mapa_conta_como_sem_inscritos() -> None:
    triagem = _triar([_video("v1", "A", 5000)], {})
    assert triagem.sem_inscritos == [Canal(id="A", nome="Canal A")]


def test_canal_sem_inscritos_aparece_uma_vez_mesmo_com_varios_videos() -> None:
    videos = [_video("v1", "A", 5000), _video("v2", "A", 6000, tipo=TipoVideo.SHORT)]
    triagem = _triar(videos, {"A": None})
    assert triagem.sem_inscritos == [Canal(id="A", nome="Canal A")]
