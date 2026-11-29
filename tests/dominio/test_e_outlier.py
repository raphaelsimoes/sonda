from datetime import UTC, datetime, timedelta

from sonda.dominio.modelos import Video
from sonda.dominio.outliers import Limiares, e_outlier

AGORA = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
LIMIARES = Limiares(razao_minima=3.0, idade_minima_dias=14, videos_minimos_canal=10)


def _video(id: str, views: int, dias_atras: int = 30) -> Video:
    return Video(
        id=id,
        canal_id="canal",
        views=views,
        publicado_em=AGORA - timedelta(days=dias_atras),
    )


def _canal_com(alvo: Video, views_dos_outros: list[int]) -> list[Video]:
    outros = [_video(f"v{i}", views) for i, views in enumerate(views_dos_outros)]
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
