from datetime import UTC, datetime, timedelta

import pytest

from sonda.dominio.modelos import Video
from sonda.dominio.outliers import Limiares, e_outlier, razao_no_canal, razao_se_outlier
from sonda.dominio.tipo_video import TipoVideo

AGORA = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
LIMIARES = Limiares(razao_minima=3.0, idade_minima_dias=14, videos_minimos_canal=10, vizinhos=20)


def _video(
    id: str, views: int, dias_atras: int = 30, tipo: TipoVideo = TipoVideo.LONGO
) -> Video:
    return Video(
        id=id,
        canal_id="canal",
        views=views,
        publicado_em=AGORA - timedelta(days=dias_atras),
        tipo=tipo,
        titulo=f"Vídeo {id}",
        canal_nome="Canal",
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
    assert razao_no_canal(alvo, longos + shorts, vizinhos=20) == pytest.approx(3.0)


def test_razao_no_canal_sem_outros_do_mesmo_tipo_e_none() -> None:
    alvo = _video("alvo", 3000)
    shorts = _canal_com(alvo, [1000] * 9, tipo=TipoVideo.SHORT)
    assert razao_no_canal(alvo, shorts, vizinhos=20) is None


def _epoca(prefixo: str, views: int, dias_atras: list[int]) -> list[Video]:
    return [_video(f"{prefixo}{dias}", views, dias_atras=dias) for dias in dias_atras]


def test_video_recente_e_comparado_com_os_vizinhos_recentes() -> None:
    # Com o canal inteiro, a mediana seria 550 (razão 5,5); com os 10 vizinhos, é 1000.
    alvo = _video("alvo", 3000, dias_atras=20)
    antigos = _epoca("antigo", 100, list(range(1000, 1010)))
    recentes = _epoca("recente", 1000, list(range(30, 40)))
    assert razao_no_canal(alvo, [alvo, *antigos, *recentes], vizinhos=10) == pytest.approx(3.0)


def test_video_antigo_e_comparado_com_a_sua_epoca() -> None:
    alvo = _video("alvo", 300, dias_atras=1010)
    antigos = _epoca("antigo", 100, list(range(1000, 1010)))
    recentes = _epoca("recente", 1000, list(range(30, 40)))
    assert razao_no_canal(alvo, [alvo, *antigos, *recentes], vizinhos=10) == pytest.approx(3.0)


def test_videos_mais_novos_que_a_idade_minima_ficam_fora_da_base() -> None:
    # Os 10 vídeos de poucos dias, com 10 views, derrubariam a mediana para 10 (razão 300).
    alvo = _video("alvo", 3000, dias_atras=30)
    maduros = _epoca("maduro", 1000, list(range(40, 49)))
    novos_demais = _epoca("novo", 10, list(range(2, 12)))
    canal = [alvo, *maduros, *novos_demais]
    assert razao_se_outlier(alvo, canal, LIMIARES, AGORA) == pytest.approx(3.0)
