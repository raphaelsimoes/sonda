from datetime import UTC, datetime, timedelta

import pytest

from sonda.dominio.modelos import Video
from sonda.dominio.outliers import Limiares, e_outlier, razao_no_canal
from sonda.dominio.tipo_video import TipoVideo

AGORA = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
LIMIARES = Limiares(razao_minima=3.0, idade_minima_dias=14, videos_minimos_canal=10)


def _video(
    id: str, views: int, dias_atras: int = 30, tipo: TipoVideo = TipoVideo.LONGO
) -> Video:
    return Video(
        id=id,
        canal_id="canal",
        views=views,
        publicado_em=AGORA - timedelta(days=dias_atras),
        tipo=tipo,
    )


def _canal_com(
    alvo: Video, views_dos_outros: list[int], tipo: TipoVideo = TipoVideo.LONGO
) -> list[Video]:
    outros = [
        _video(f"{tipo}{i}", views, tipo=tipo) for i, views in enumerate(views_dos_outros)
    ]
    return [alvo, *outros]


def test_razao_no_limiar_conta_como_outlier() -> None:
    alvo = _video("alvo", 3000)
    assert e_outlier(alvo, _canal_com(alvo, [1000] * 9), LIMIARES, AGORA)


def test_razao_abaixo_do_limiar_nao_e_outlier() -> None:
    alvo = _video("alvo", 2999)
    assert not e_outlier(alvo, _canal_com(alvo, [1000] * 9), LIMIARES, AGORA)


def test_video_mais_novo_que_a_idade_minima_nao_e_outlier() -> None:
    alvo = _video("alvo", 9000, dias_atras=13)
    assert not e_outlier(alvo, _canal_com(alvo, [1000] * 9), LIMIARES, AGORA)


def test_video_com_exatamente_a_idade_minima_conta() -> None:
    alvo = _video("alvo", 9000, dias_atras=14)
    assert e_outlier(alvo, _canal_com(alvo, [1000] * 9), LIMIARES, AGORA)


def test_canal_com_menos_videos_que_o_minimo_nao_entra() -> None:
    alvo = _video("alvo", 9000)
    assert not e_outlier(alvo, _canal_com(alvo, [1000] * 8), LIMIARES, AGORA)


def test_o_proprio_video_fica_fora_da_mediana() -> None:
    # Com o alvo, a mediana dos 10 seria 1500 (razão 2); sem ele, é 1000 (razão 3).
    alvo = _video("alvo", 3000)
    canal = _canal_com(alvo, [1000] * 5 + [2000] * 4)
    assert e_outlier(alvo, canal, LIMIARES, AGORA)


def test_canal_sem_base_de_comparacao_nao_tem_outlier() -> None:
    alvo = _video("alvo", 9000)
    assert not e_outlier(alvo, _canal_com(alvo, [0] * 9), LIMIARES, AGORA)


def test_short_e_comparado_so_com_shorts() -> None:
    # Misturando os 9 longos de 100 mil views, a mediana subiria e o Short não seria outlier.
    alvo = _video("alvo", 3000, tipo=TipoVideo.SHORT)
    shorts = _canal_com(alvo, [1000] * 9, tipo=TipoVideo.SHORT)
    longos = _canal_com(alvo, [100_000] * 9)[1:]
    assert e_outlier(alvo, shorts + longos, LIMIARES, AGORA)


def test_longo_nao_vira_outlier_por_causa_de_shorts_fracos() -> None:
    # Misturando os 20 Shorts de 100 views, a mediana cairia e o longo pareceria outlier.
    alvo = _video("alvo", 2000)
    longos = _canal_com(alvo, [1000] * 9)
    shorts = _canal_com(alvo, [100] * 20, tipo=TipoVideo.SHORT)[1:]
    assert not e_outlier(alvo, longos + shorts, LIMIARES, AGORA)


def test_minimo_de_videos_vale_por_tipo() -> None:
    # 16 vídeos no canal, mas só 6 longos (abaixo do mínimo de 10).
    alvo = _video("alvo", 9000)
    longos = _canal_com(alvo, [1000] * 5)
    shorts = _canal_com(alvo, [1000] * 10, tipo=TipoVideo.SHORT)[1:]
    assert not e_outlier(alvo, longos + shorts, LIMIARES, AGORA)


def test_razao_no_canal_exclui_o_proprio_video_e_outros_tipos() -> None:
    alvo = _video("alvo", 3000)
    longos = _canal_com(alvo, [1000] * 5 + [2000] * 4)
    shorts = _canal_com(alvo, [10] * 20, tipo=TipoVideo.SHORT)[1:]
    assert razao_no_canal(alvo, longos + shorts) == pytest.approx(3.0)


def test_razao_no_canal_sem_outros_do_mesmo_tipo_e_none() -> None:
    alvo = _video("alvo", 3000)
    shorts = _canal_com(alvo, [1000] * 9, tipo=TipoVideo.SHORT)
    assert razao_no_canal(alvo, shorts) is None
